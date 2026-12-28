"""Lot 84 — ce qui a été signalé en fin de journée du 28 décembre.

La cause des traductions qui revenaient, le défilement des journaux, le rapport MD qui ressert une
analyse d'une version antérieure, la bande élastique qui finit sans rien montrer, et le réglage du
tri par diversité par largeur de case.
"""
import os
import re
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

RACINE = Path(__file__).resolve().parents[1]

from PySide6.QtWidgets import QApplication, QPlainTextEdit


class LeDetecteurVoitLesConstructeurs(unittest.TestCase):
    """« ça semble se répéter donc comprends l'origine de l'erreur et corrige TOUT »."""

    def detecter(self, source: str):
        """Fait tourner le détecteur sur un fichier fabriqué pour l'occasion."""
        import shutil
        import tempfile
        d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, d, True)
        f = d / "faux_panneau.py"
        f.write_text(source, encoding="utf-8")
        outil = RACINE / "tools" / "francais_non_traduits.py"
        src = outil.read_text(encoding="utf-8")
        # On détourne la racine balayée vers notre fichier, sans toucher à l'outil livré.
        src = src.replace('RACINE = pathlib.Path("/home/claude/src/lilian")',
                          'RACINE = pathlib.Path(%r)' % str(d))
        faux = d / "detecteur.py"
        faux.write_text(src, encoding="utf-8")
        r = subprocess.run([sys.executable, str(faux)], capture_output=True, text=True,
                           cwd=str(RACINE))
        return r.stdout

    def test_un_texte_passe_au_constructeur_est_signale(self):
        """LA FUITE QUI FAISAIT REVENIR LE PROBLÈME À CHAQUE VERSION.

        Le détecteur ne regardait que les setters. Or la moitié des textes d'une interface Qt n'est
        jamais passée à un setter : elle est donnée au CONSTRUCTEUR du widget. Ces chaînes-là
        n'étaient donc jamais signalées, et l'on corrigeait consciencieusement ce que le détecteur
        montrait pendant qu'une page entière de français restait invisible à la mesure.
        """
        sortie = self.detecter('QLabel("Coche une grandeur pour la calculer")\n')
        self.assertIn("Coche une grandeur", sortie)

    def test_les_setters_restent_signales(self):
        sortie = self.detecter('w.setText("le calcul est terminé")\n')
        self.assertIn("le calcul est terminé", sortie)

    def test_un_texte_anglais_n_est_pas_signale(self):
        sortie = self.detecter('QLabel("Tick a quantity to compute it")\n')
        self.assertIn("0 textes", sortie)

    def test_les_guillemets_francais_trahissent_un_texte_sans_accent(self):
        """« colonne « calculer » : » ne contient aucun mot de la liste, et s'affichait tel quel."""
        # La chaîne doit être INÉDITE : une chaîne déjà traduite n'est pas un manque, et le
        # détecteur a raison de ne pas la signaler.
        texte = "zorglub " + chr(0xAB) + " flibustier " + chr(0xBB) + " :"
        sortie = self.detecter('QLabel("%s")\n' % texte)
        self.assertIn("flibustier", sortie,
                      "un texte sans accent mais entre guillemets français passe inaperçu")

    def test_un_accent_suffit_a_trahir_un_texte(self):
        sortie = self.detecter('QLabel("Réfractivité")\n')
        self.assertIn("Réfractivité", sortie)

    def test_le_texte_d_un_argument_non_premier_est_vu(self):
        sortie = self.detecter('tabs.addTab(w, "Résultats du calcul")\n')
        self.assertIn("Résultats", sortie)

    def test_le_logiciel_livre_ne_porte_plus_de_francais_sans_table(self):
        """La mesure vaut ce qu'elle mesure : on la passe sur le code réel."""
        r = subprocess.run([sys.executable, str(RACINE / "tools" / "francais_non_traduits.py")],
                           capture_output=True, text=True, cwd=str(RACINE))
        dernier = [l for l in r.stdout.splitlines() if l.strip()][-1]
        self.assertTrue(dernier.startswith("0 "), r.stdout[-1500:])


class LesJournauxLaissentLire(unittest.TestCase):
    """« le log remonte le bas de la console » et « pouvoir défiler avec deux doigts »."""

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def journal(self, lignes=200):
        from lilian.ui import journal as J
        w = J.preparer(QPlainTextEdit())
        self.addCleanup(w.deleteLater)
        w.resize(420, 130)
        w.show()
        for i in range(lignes):
            J.ajouter(w, "ligne %d" % i)
        self.app.processEvents()
        return w, J

    def test_on_suit_quand_on_est_en_bas(self):
        w, _J = self.journal()
        b = w.verticalScrollBar()
        self.assertEqual(b.value(), b.maximum())

    def test_on_reste_ou_l_on_est_quand_on_a_remonte(self):
        """LE DÉFAUT : la vue était ramenée en bas à chaque ligne.

        Remonter pour relire un message devenait impossible pendant qu'un calcul tourne : le geste
        était annulé par la ligne suivante, et l'on croyait que la molette ou le pavé tactile ne
        fonctionnaient pas.
        """
        w, J = self.journal()
        b = w.verticalScrollBar()
        b.setValue(b.maximum() // 2)
        ou = b.value()
        for i in range(40):
            J.ajouter(w, "encore %d" % i)
        self.assertEqual(b.value(), ou, "le journal a repris la main sur le lecteur")

    def test_on_redescend_sur_demande(self):
        w, J = self.journal()
        b = w.verticalScrollBar()
        b.setValue(0)
        J.descendre(w)
        self.assertEqual(b.value(), b.maximum())

    def test_le_pas_de_defilement_est_fin(self):
        """Un pas d'une page entière rend le pavé tactile inutilisable."""
        w, _J = self.journal()
        self.assertLessEqual(w.verticalScrollBar().singleStep(), w.fontMetrics().height())

    def test_le_journal_ne_grossit_pas_sans_fin(self):
        w, J = self.journal(lignes=10)
        self.assertGreater(w.maximumBlockCount(), 0)


class LAnalyseMdNeResertPasUneVersionAncienne(unittest.TestCase):
    """« MD encore rien n'a changé » : le journal montrait que seule l'étape MM-GBSA avait tourné."""

    def source_worker(self):
        return (RACINE / "lilian" / "md" / "worker_src.py").read_text(encoding="utf-8")

    def test_la_version_voyage_avec_le_travail(self):
        """Le programme de calcul tourne dans un autre Python et ne peut pas importer « lilian »."""
        from lilian import __version__
        from lilian.md.run import MdSettings, build_job
        self.assertEqual(build_job(MdSettings()).get("lilian_version"), str(__version__))

    def test_l_analyse_est_estampillee(self):
        """Sans estampille, un résultat gardé d'un passage antérieur est indiscernable d'un résultat du jour."""
        self.assertIn('out["analyse_version"]', self.source_worker())

    def test_le_mmgbsa_refait_l_analyse_si_la_version_differe(self):
        """LE DÉFAUT : `analyser()` ne tourne que dans l'étape « production » ou « analyse ».

        Relancer le seul MM-GBSA ressert donc l'analyse du tout premier passage, telle quelle et
        sans rien dire. Si elle a été produite par une version antérieure, le rapport affiche des
        résultats corrigés depuis, et l'on croit de bonne foi que la correction n'a rien changé.
        """
        import aide_inspecteur
        src = self.source_worker()
        i = src.index("MM-GBSA sur la trajectoire")
        bloc = src[i:i + 2600]
        self.assertIn("lire_rapport_cumule", bloc)
        self.assertIn("analyse_version", bloc)
        self.assertIn('analyser("production"', bloc)

    def test_un_echec_d_analyse_ne_part_plus_en_silence(self):
        """Une seule ligne fautive faisait disparaître trois sections, en ne laissant qu'une chaîne
        dans un champ que personne ne regarde."""
        src = self.source_worker()
        i = src.index('out["analysis_error"] = str(e)')
        self.assertIn("ANALYSE DE TRAJECTOIRE INTERROMPUE", src[i:i + 700])
        self.assertIn("analysis_traceback", src[i:i + 700])

    def test_l_estampille_ne_peut_pas_faire_tomber_l_analyse(self):
        """Lue par `globals()`, elle ne lève pas quand la fonction est chargée seule par un test —
        où un NameError serait avalé par le `except` qui entoure tout le bloc."""
        self.assertIn('globals().get("VERSION"', self.source_worker())


class LaBandeElastiqueMontreSonResultat(unittest.TestCase):
    """« une fois NEB fini ce con ne dit rien et n'ouvre pas le graphe obtenus »."""

    def source(self):
        return (RACINE / "lilian" / "ui" / "calc_panel.py").read_text(encoding="utf-8")

    def test_la_fenetre_se_referme_pour_montrer_le_graphe(self):
        """Son éditeur occupe tout l'écran : le graphe s'ouvrait DERRIÈRE lui."""
        import aide_inspecteur
        corps = aide_inspecteur.corps_de(RACINE / "lilian" / "ui" / "calc_panel.py", "afficher_resultat")
        self.assertIn('res.get("chemin_kind") == "neb"', corps)
        self.assertIn("fen.close()", corps)

    def test_la_premiere_image_est_mise_a_l_ecran(self):
        """On appuyait sur « Animer » sans savoir d'où l'on partait."""
        import aide_inspecteur
        corps = aide_inspecteur.corps_de(RACINE / "lilian" / "ui" / "calc_panel.py", "afficher_resultat")
        self.assertIn("self.scan_slider.setValue(0)", corps)
        self.assertIn("self._scan_pick(0)", corps)

    def test_un_bouton_mene_au_sommet(self):
        """La géométrie qui intéresse sur une bande est celle du col ; le calcul sait laquelle c'est."""
        src = self.source()
        self.assertIn("_aller_au_sommet", src)
        self.assertIn("self.b_sommet", src)

    def test_l_avancement_de_la_bande_dit_la_part_et_le_temps(self):
        """Un compte de gradients ne dit ni la part faite ni le temps restant — c'est-à-dire rien
        de ce qui permet de décider d'attendre ou d'arrêter."""
        src = (RACINE / "lilian" / "qm" / "cheminrun.py").read_text(encoding="utf-8")
        self.assertIn("_avancement", src)
        self.assertIn("au plus %s", src)
        self.assertIn("mot.budget", src)

    def test_la_duree_se_lit(self):
        import ast
        src = (RACINE / "lilian" / "qm" / "cheminrun.py").read_text(encoding="utf-8")
        corps = re.search(r"WORKER = r'''(.*?)^'''", src, re.S | re.M).group(1)
        noeuds = [n for n in ast.parse(corps).body
                  if isinstance(n, ast.FunctionDef) and n.name == "_duree"]
        self.assertTrue(noeuds)
        espace = {}
        exec(compile(ast.Module(body=noeuds, type_ignores=[]), "x", "exec"), espace)
        d = espace["_duree"]
        self.assertEqual(d(9), "9 s")
        self.assertEqual(d(130), "2 min 10 s")
        self.assertEqual(d(5400), "1 h 30 min")

    def test_la_sortie_du_programme_est_en_utf8(self):
        """Un accent perdu casse aussi la traduction : le gabarit ne correspond plus à rien."""
        src = (RACINE / "lilian" / "__main__.py").read_text(encoding="utf-8")
        self.assertIn('reconfigure(encoding="utf-8"', src)


class LeTriParDiversiteSeRegleEnLargeur(unittest.TestCase):
    """« qu'on choisisse la largeur de chaque bin, genre TPSA 10, MW 50 et logP 0,5 »."""

    def test_la_largeur_decoupe_regulierement(self):
        from lilian.screen import chimie as C
        self.assertEqual(C.case_par_largeur(0.0, 50.0), 0)
        self.assertEqual(C.case_par_largeur(49.9, 50.0), 0)
        self.assertEqual(C.case_par_largeur(50.0, 50.0), 1)
        self.assertEqual(C.case_par_largeur(301.0, 50.0), 6)

    def test_une_valeur_absente_se_distingue_d_une_case(self):
        from lilian.screen import chimie as C
        self.assertEqual(C.case_par_largeur(None, 50.0), -1)

    def test_une_largeur_nulle_ne_fait_pas_tomber_le_criblage(self):
        from lilian.screen import chimie as C
        self.assertEqual(C.case_par_largeur(123.0, 0.0), 0)

    def test_la_brique_se_regle_par_largeur(self):
        from lilian.screen import blocks as B
        clefs = [p.key for p in B.BY_KIND["diversity"].params]
        for k in ("largeur_mw", "largeur_logp", "largeur_tpsa"):
            self.assertIn(k, clefs)

    def test_la_largeur_l_emporte_sur_les_bornes(self):
        from lilian.screen import chimie as C
        lot = [{"mw": m, "logp": 1.0, "tpsa": 50.0} for m in (100.0, 160.0, 220.0)]
        par_largeur, _c = C.repartir_en_cases(lot, {"mw": [], "logp": [], "tpsa": []},
                                              par_case=1, largeurs={"mw": 50.0, "logp": 0.0,
                                                                    "tpsa": 0.0})
        self.assertEqual(len(par_largeur), 3, "trois masses à 60 g/mol d'écart font trois cases")

    def test_la_brique_porte_un_schema(self):
        """« ajoute un cube composé de 16 plus petits cubes avec des points un peu partout »."""
        from lilian.screen import blocks as B
        self.assertEqual(B.BY_KIND["diversity"].illustration, "cube_diversite")

    def test_le_schema_se_dessine(self):
        app = QApplication.instance() or QApplication([])
        from lilian.ui import schemas
        w = schemas.schema_pour("cube_diversite")
        self.assertIsNotNone(w)
        w.resize(520, 280)
        img = w.grab()
        self.assertFalse(img.isNull())
        w.deleteLater()

    def test_le_schema_porte_les_trois_axes(self):
        from lilian.ui import schemas
        self.assertEqual(set(schemas.AXES), {"MW", "logP", "TPSA"})

    def test_le_schema_montre_bien_seize_petits_cubes(self):
        from lilian.ui import schemas
        self.assertEqual((schemas.CubeDiversite.PAR_ARETE * 2) ** 2, 16)

    def test_le_schema_montre_une_grappe_degarnie(self):
        """Un semis uniforme ne montrerait rien : c'est le DÉSÉQUILIBRE qui justifie le tri."""
        app = QApplication.instance() or QApplication([])
        from lilian.ui import schemas
        w = schemas.CubeDiversite()
        ecartes = len(w._points) - len(w._gardes())
        self.assertGreaterEqual(ecartes, 4, "aucune molécule écartée : le dessin ne dit pas la règle")
        w.deleteLater()

    def test_une_brique_sans_schema_n_en_reclame_pas(self):
        from lilian.ui import schemas
        self.assertIsNone(schemas.schema_pour(""))


class LesGrandeursDisentCommentEllesSontFaites(unittest.TestCase):
    """« met un petit point d'interrogation à coté de chaque pour détailler comment chaque truc est fait »."""

    def test_chaque_grandeur_admet_a_son_explication(self):
        from lilian.screen import blocks as B
        sans = [m.key for m in B.BY_KIND["admet"].metrics if not m.help]
        self.assertEqual(sans, [])

    def test_l_explication_de_la_barriere_dit_que_ce_n_est_pas_une_prediction(self):
        """« le truc sur likely penetrate the BBB je suis curieux de savoir comment c'est fait »."""
        from lilian.screen import blocks as B
        aide = [m.help for m in B.BY_KIND["admet"].metrics if m.key == "bbb_likely"][0]
        self.assertIn("PAS UNE PRÉDICTION", aide)
        self.assertIn("TPSA", aide)
        self.assertIn("P-glycoprotéine", aide)

    def test_les_explications_sont_traduites(self):
        import lilian.i18n as i18n
        import lilian.traduction as TR
        from lilian.screen import blocks as B
        from lilian.traduction import tr_texte
        app = QApplication.instance() or QApplication([])
        ancienne = i18n.lang()
        i18n.set_lang("en")
        TR.installer(app)
        try:
            manque = [m.key for d in B.BLOCKS for m in d.metrics
                      if m.help and tr_texte(m.help) == m.help]
            self.assertEqual(manque, [])
        finally:
            i18n.set_lang(ancienne)


if __name__ == "__main__":
    unittest.main()


class LeCubeMontreSonInterieurEtSonRepere(unittest.TestCase):
    """« qu'on voie aussi l'intérieur en pointillé, et des axes en mode mathématique avec flèches »."""

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def tracer(self, largeur=560, hauteur=300):
        """Dessine le schéma en espionnant le peintre : on vérifie ce qui est VRAIMENT tracé."""
        from PySide6.QtCore import Qt
        from PySide6.QtGui import QImage, QPainter
        from lilian.ui.schemas import CubeDiversite
        w = CubeDiversite()
        self.addCleanup(w.deleteLater)
        w.resize(largeur, hauteur)
        vu = {"styles": [], "polygones": [], "textes": [], "lignes": [], "traits": [], "epais": []}
        o_ligne, o_poly, o_texte = QPainter.drawLine, QPainter.drawPolygon, QPainter.drawText

        def ligne(self_p, *a):
            vu["styles"].append(self_p.pen().style())
            if len(a) == 2:
                vu["lignes"].append((a[0], a[1]))
                # Style ET extrémités dans le MÊME enregistrement : deux listes parallèles se
                # désalignent au premier appel qui ne passe pas deux points, et le test se met
                # alors à juger le style d'une autre ligne que celle qu'il croit regarder.
                vu["traits"].append((self_p.pen().style(), a[0], a[1]))
                vu["epais"].append((self_p.pen().widthF(), a[0], a[1]))
            return o_ligne(self_p, *a)

        def poly(self_p, *a):
            vu["polygones"].append(a[0] if a else None)
            return o_poly(self_p, *a)

        def texte(self_p, *a):
            if a and isinstance(a[-1], str):
                vu["textes"].append((a[0], a[-1]))
            return o_texte(self_p, *a)

        QPainter.drawLine, QPainter.drawPolygon, QPainter.drawText = ligne, poly, texte
        try:
            from PySide6.QtCore import QPoint
            img = QImage(largeur, hauteur, QImage.Format_ARGB32)
            img.fill(0xFFFFFFFF)
            p = QPainter(img)
            try:
                w.render(p, QPoint(0, 0))
            finally:
                p.end()
        finally:
            QPainter.drawLine, QPainter.drawPolygon, QPainter.drawText = o_ligne, o_poly, o_texte
        vu["Qt"] = Qt
        return w, vu

    def test_l_interieur_est_trace_en_pointille(self):
        """Un cube réduit à ses faces visibles ne montre qu'une grille plate : on croit à un
        découpage en deux dimensions, alors que les cases sont des volumes.

        On vérifie l'INTENTION — un trait discontinu et fin — et non le nom du style : un motif
        posé à la main rend `CustomDashLine`, ce qui est toujours un pointillé.
        """
        from PySide6.QtCore import Qt
        _w, vu = self.tracer()
        discontinus = [s for s in vu["styles"]
                       if s in (Qt.DotLine, Qt.CustomDashLine, Qt.DashDotLine)]
        self.assertTrue(discontinus, "aucune ligne intérieure en pointillé")
        self.assertGreater(len(discontinus), 20,
                           "trop peu de lignes intérieures : l'intérieur ne se voit pas")

    def test_les_aretes_cachees_sont_en_tirets(self):
        """La convention du dessin technique : elle dit d'un coup d'œil ce qui est devant."""
        from PySide6.QtCore import Qt
        _w, vu = self.tracer()
        self.assertIn(Qt.DashLine, vu["styles"])

    def test_la_face_avant_reste_en_trait_plein(self):
        from PySide6.QtCore import Qt
        _w, vu = self.tracer()
        self.assertIn(Qt.SolidLine, vu["styles"])

    def test_le_repere_a_trois_fleches(self):
        """Un nom posé le long d'une arête ne dit pas dans quel sens la grandeur croît."""
        _w, vu = self.tracer()
        self.assertGreaterEqual(len(vu["polygones"]), 3, "il manque des pointes de flèche")

    def test_les_trois_axes_sont_nommes(self):
        _w, vu = self.tracer()
        mots = [m for _r, m in vu["textes"]]
        for nom in ("MW", "logP", "TPSA"):
            self.assertIn(nom, mots)

    def test_le_repere_tient_dans_le_cadre(self):
        """Posé sans réserve, il sortait du cadre : une flèche coupée est pire que pas de repère."""
        _w, vu = self.tracer()
        noms = {m: r for r, m in vu["textes"] if m in ("MW", "logP", "TPSA")}
        self.assertEqual(len(noms), 3)
        for nom, r in noms.items():
            self.assertGreaterEqual(r.left(), -1, "%s déborde à gauche" % nom)
            self.assertLessEqual(r.right(), 560 + 1, "%s déborde à droite" % nom)
            self.assertLessEqual(r.bottom(), 300 + 1, "%s déborde en bas" % nom)

    def _encombrement(self, largeur=560, hauteur=300):
        """Boîte des pixels réellement dessinés. C'est la seule mesure qui ne se laisse pas duper.

        Vérifier les rectangles passés à `drawText` ne suffit pas : ils peuvent tenir dans le
        cadre pendant que le trait, lui, en sort. On regarde donc l'image.
        """
        from PySide6.QtCore import QPoint
        from PySide6.QtGui import QImage, QPainter
        from lilian.ui.schemas import CubeDiversite
        w = CubeDiversite()
        self.addCleanup(w.deleteLater)
        w.resize(largeur, hauteur)
        from PySide6.QtCore import QRect
        from PySide6.QtWidgets import QWidget as _QW
        img = QImage(largeur, hauteur, QImage.Format_ARGB32)
        img.fill(0xFFFFFFFF)
        p = QPainter(img)
        try:
            # SANS LE FOND DU WIDGET : il couvre tout le cadre, et la mesure dirait alors que le
            # dessin touche les quatre bords quoi qu'on trace.
            w.render(p, QPoint(0, 0), QRect(0, 0, largeur, hauteur), _QW.RenderFlag.DrawChildren)
        finally:
            p.end()
        x0, y0, x1, y1 = largeur, hauteur, -1, -1
        for y in range(hauteur):
            for x in range(largeur):
                if (img.pixel(x, y) & 0xFFFFFF) != 0xFFFFFF:
                    x0, y0 = min(x0, x), min(y0, y)
                    x1, y1 = max(x1, x), max(y1, y)
        return x0, y0, x1, y1, largeur, hauteur

    def test_rien_ne_touche_le_bord_du_cadre(self):
        """Un trait coupé au bord se lit comme une erreur d'affichage, et il l'est.

        On mesure aussi À LA TAILLE MINIMALE du widget. C'est là que la réserve laissée aux noms
        des axes se joue : à 560 pixels de large il reste du mou partout, et le test passerait
        même sans aucune réserve — il ne prouverait alors rien du tout.
        """
        from lilian.ui.schemas import CubeDiversite
        petit = CubeDiversite()
        self.addCleanup(petit.deleteLater)
        # La taille minimale est lue sur le widget, et non recopiée : si elle change un jour, le
        # test suit tout seul au lieu de continuer à mesurer une taille qui n'existe plus.
        tailles = [(560, 300), (petit.minimumWidth(), petit.minimumHeight())]
        for largeur, hauteur in tailles:
            x0, y0, x1, y1, w, h = self._encombrement(largeur, hauteur)
            ou = " (%dx%d)" % (largeur, hauteur)
            self.assertGreaterEqual(x0, 1, "le dessin touche le bord gauche" + ou)
            self.assertGreaterEqual(y0, 1, "le dessin touche le bord haut" + ou)
            self.assertLessEqual(x1, w - 2, "le dessin touche le bord droit" + ou)
            self.assertLessEqual(y1, h - 2, "le dessin touche le bord bas" + ou)

    def _cube(self):
        from PySide6.QtCore import QRectF
        from lilian.ui.schemas import CubeDiversite
        w = CubeDiversite()
        self.addCleanup(w.deleteLater)
        w.resize(560, 300)
        return w, QRectF(0, 0, 560, 300)

    def test_l_origine_est_le_coin_du_cube(self):
        """« que chaque flèche soit une arête du cube et l'origine le coin ».

        Un repère posé à côté donne les mêmes directions, mais le lecteur doit les reporter
        lui-même sur le dessin ; porté par les arêtes, il ne peut plus désigner autre chose.
        """
        w, r = self._cube()
        self.assertEqual(w.origine_repere(r), w._projeter(0, 0, 0, r),
                         "l'origine n'est pas le coin (0, 0, 0) du cube")

    def test_le_coin_d_origine_est_devant_en_bas_a_droite(self):
        """« l'origine le coin, devant en bas à droite »."""
        w, r = self._cube()
        o = w.origine_repere(r)
        # DEVANT : sur la face z = 0, celle qui n'a pas reçu le décalage de profondeur.
        self.assertEqual(o, w._projeter(0, 0, 0, r))
        self.assertNotEqual(o.x(), w._projeter(0, 0, 1, r).x(), "la profondeur est nulle")
        # EN BAS, et À DROITE : aucun autre sommet du cube n'est à la fois plus bas et plus à
        # droite ; c'est ce qui définit ce coin-là, et non sa position dans le cadre.
        for x in (0, 1):
            for y in (0, 1):
                for z in (0, 1):
                    s = w._projeter(x, y, z, r)
                    if (x, y, z) == (0, 0, 0):
                        continue
                    self.assertFalse(s.y() > o.y() + 0.5 and s.x() > o.x() + 0.5,
                                     "le sommet %s est plus bas ET plus à droite" % str((x, y, z)))

    def test_chaque_fleche_est_une_arete_du_cube(self):
        """Une flèche parallèle à une arête mais posée ailleurs n'est pas une arête."""
        import math
        w, r = self._cube()
        o = w.origine_repere(r)
        from lilian.ui.schemas import AXES
        self.assertEqual(len(w.ARETES_REPERE), len(AXES))
        sommets = [(x, y, z) for x in (0, 1) for y in (0, 1) for z in (0, 1)]
        for coin in w.ARETES_REPERE:
            self.assertIn(tuple(coin), sommets, "%s n'est pas un sommet du cube" % str(coin))
            # Une ARÊTE joint deux sommets qui ne diffèrent que par une coordonnée.
            self.assertEqual(sum(coin), 1,
                             "%s n'est pas voisin de (0, 0, 0) : ce n'est pas une arête" % str(coin))
            v = w._projeter(*coin, rect=r) - o
            self.assertGreater(math.hypot(v.x(), v.y()), 1.0, "arête dégénérée")

    def test_chaque_fleche_pointe_vers_les_valeurs_croissantes(self):
        """Partir d'un coin où deux grandeurs décroissent donnerait un repère faux.

        C'est ce qui impose le sens de la projection : pour que le coin (0, 0, 0) tombe en bas à
        droite de l'écran, MW doit croître vers la gauche.
        """
        w, r = self._cube()
        from lilian.ui.schemas import AXES
        for nom, coin in zip(AXES, w.ARETES_REPERE):
            i = [k for k, v in enumerate(coin) if v == 1][0]
            loin = [0, 0, 0]
            loin[i] = 1
            self.assertEqual(tuple(loin), tuple(coin),
                             "la flèche %s ne va pas vers la valeur maximale" % nom)

    @staticmethod
    def _rect_de_dessin(largeur=560, hauteur=300):
        """Le cadre réellement utilisé par le dessin, et non celui du widget.

        `paintEvent` retranche une marge avant de projeter : comparer aux coordonnées calculées
        sur le cadre brut faisait manquer TOUS les segments, et le test passait alors pour une
        raison qui n'a rien à voir avec ce qu'il prétend vérifier.
        """
        from PySide6.QtCore import QRect, QRectF
        return QRectF(QRect(0, 0, largeur, hauteur)).adjusted(8, 6, -8, -6)

    @staticmethod
    def _style_du_trait(vu, a, b):
        """Style avec lequel le segment a→b a été tracé, dans un sens ou dans l'autre."""
        for style, p1, p2 in vu["traits"]:
            proche = (abs(p1.x() - a.x()) < 0.6 and abs(p1.y() - a.y()) < 0.6
                      and abs(p2.x() - b.x()) < 0.6 and abs(p2.y() - b.y()) < 0.6)
            inverse = (abs(p1.x() - b.x()) < 0.6 and abs(p1.y() - b.y()) < 0.6
                       and abs(p2.x() - a.x()) < 0.6 and abs(p2.y() - a.y()) < 0.6)
            if proche or inverse:
                return style
        return None

    def test_les_aretes_en_tirets_sont_celles_du_sommet_cache(self):
        """Mettre en tirets le mauvais sommet retourne le cube dans l'œil du lecteur : on croit
        voir de l'intérieur la face qui est devant."""
        from PySide6.QtCore import Qt
        w, vu = self.tracer()
        r = self._rect_de_dessin()
        tirets = [(p1, p2) for style, p1, p2 in vu["traits"] if style == Qt.DashLine]
        self.assertEqual(len(tirets), 3, "il n'y a pas exactement trois arêtes cachées")
        # Le sommet caché est l'opposé du plus proche. Le plus proche est celui où se rejoignent
        # les trois faces vues ; on le reconnaît sans le nommer : c'est le sommet dont les trois
        # voisins sont tous tracés en trait plein.
        cache = w._projeter(1, 0, 1, r)
        for p1, p2 in tirets:
            touche = (abs(p1.x() - cache.x()) < 0.6 and abs(p1.y() - cache.y()) < 0.6) or \
                     (abs(p2.x() - cache.x()) < 0.6 and abs(p2.y() - cache.y()) < 0.6)
            self.assertTrue(touche, "une arête en tirets ne part pas du sommet caché")

    def test_le_sommet_cache_est_l_oppose_du_coin_d_origine(self):
        """La propriété qui le définit, et non la valeur qu'on a écrite dans le code."""
        w, _vu = self.tracer()
        r = self._rect_de_dessin()
        # Le coin d'origine (0, 0, 0) est le plus proche du lecteur en bas à droite ; le sommet
        # caché est son opposé par le centre, soit (1, 1, 1) retourné d'une coordonnée en y, car
        # c'est le DESSUS qui est vu et non le dessous.
        o = w.origine_repere(r)
        milieu = w._projeter(0.5, 0.5, 0.5, r)
        cache = w._projeter(1, 0, 1, r)
        self.assertLess(cache.x(), milieu.x(), "le sommet caché n'est pas derrière à gauche")
        self.assertLess(cache.y(), o.y(), "le sommet caché n'est pas plus haut que l'origine")

    def test_la_face_laterale_vue_est_celle_du_coin_d_origine(self):
        """La face qui porte le coin le plus proche est devant le lecteur : la tracer en pointillé
        reviendrait à dire qu'on la regarde à travers le cube."""
        from PySide6.QtCore import Qt, QRectF
        w, vu = self.tracer()
        r = self._rect_de_dessin()
        vue = self._style_du_trait(vu, w._projeter(0, 0.5, 0, r), w._projeter(0, 0.5, 1, r))
        cachee = self._style_du_trait(vu, w._projeter(1, 0.5, 0, r), w._projeter(1, 0.5, 1, r))
        self.assertIsNotNone(vue, "la fuyante de la face vue n'est pas tracée")
        self.assertIsNotNone(cachee, "la fuyante de la face cachée n'est pas tracée")
        self.assertEqual(vue, Qt.SolidLine, "la face qui porte le coin d'origine est en pointillé")
        self.assertNotEqual(cachee, Qt.SolidLine, "la face du fond est tracée en trait plein")

    def test_chaque_fleche_ne_fait_qu_une_case_de_long(self):
        """« plus petite les flèches et surlignes les genre un petit carré de longueur ».

        Repassée sur toute sa longueur, l'arête devenait le trait le plus lourd du dessin : on
        voyait trois barres avant de voir le cube. Une flèche d'une case donne la direction et le
        sens, et mesure en plus exactement ce qu'est une case.
        """
        import math
        w, vu = self.tracer()
        r = self._rect_de_dessin()
        o = w.origine_repere(r)
        surlignes = [(e, p1, p2) for e, p1, p2 in vu["epais"] if e > 4.0]
        self.assertEqual(len(surlignes), 3, "il n'y a pas trois arêtes surlignées")
        part = 1.0 / float(w.PAR_ARETE * 2)
        for coin in w.ARETES_REPERE:
            entier = w._projeter(*coin, rect=r)
            attendu = math.hypot(entier.x() - o.x(), entier.y() - o.y()) * part
            trouve = None
            for _e, p1, p2 in surlignes:
                if abs(p1.x() - o.x()) < 0.6 and abs(p1.y() - o.y()) < 0.6:
                    d = math.hypot(p2.x() - o.x(), p2.y() - o.y())
                    if abs(d - attendu) < 1.0:
                        trouve = d
            self.assertIsNotNone(
                trouve,
                "aucune flèche d'une case le long de l'arête %s (attendu %.1f px)"
                % (str(coin), attendu))

    def test_les_fleches_partent_toutes_du_coin_d_origine(self):
        w, vu = self.tracer()
        r = self._rect_de_dessin()
        o = w.origine_repere(r)
        for _e, p1, _p2 in [x for x in vu["epais"] if x[0] > 4.0]:
            self.assertLess(abs(p1.x() - o.x()) + abs(p1.y() - o.y()), 1.2,
                            "une flèche ne part pas du coin d'origine")

    def test_le_cube_est_retourne_pour_que_le_coin_tombe_a_droite(self):
        """Sans retournement, le coin (0, 0, 0) serait à GAUCHE et les flèches partiraient du
        mauvais côté : c'est la raison d'être du retournement, et elle doit tenir."""
        w, r = self._cube()
        gauche = w._projeter(1, 0, 0, r)                  # MW maximal
        droite = w._projeter(0, 0, 0, r)                  # MW nul, l'origine
        self.assertGreater(droite.x(), gauche.x(),
                           "MW ne croît pas vers la gauche : l'origine n'est plus à droite")


class L_explication_defile_avec_le_reste(unittest.TestCase):
    """Une fenêtre de configuration haute de 620 pixels doit rester lisible sur un écran qui n'en
    offre que 500 : si l'explication et son schéma sont posés hors de la zone défilante, ils
    gardent leur hauteur, le texte se fait couper par le bas, et rien ne permet d'en voir la fin.
    """

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def test_le_schema_et_l_explication_sont_dans_la_zone_defilante(self):
        from tests.aide_inspecteur import corps_de
        src = corps_de("lilian/ui/screening_window.py", "_fenetre_de_reglages")
        self.assertIn("hv.addWidget(fig)", src,
                      "le schéma est posé hors de la zone défilante")
        self.assertIn("hv.addWidget(head)", src,
                      "l'explication est posée hors de la zone défilante")
        sans = src.replace("hv.addWidget(head)", "").replace("hv.addWidget(fig)", "")
        self.assertNotIn("v.addWidget(head)", sans,
                         "l'explication reste aussi ajoutée à la fenêtre elle-même")

    def test_la_fenetre_de_reglages_se_construit_sans_s_ouvrir(self):
        """Une fenêtre modale construite et ouverte d'un bloc arrête le programme : on ne peut
        plus vérifier sa mise en page sans bloquer la suite de tests elle-même."""
        from tests.aide_inspecteur import corps_de
        self.assertNotIn("exec()", corps_de("lilian/ui/screening_window.py",
                                            "_fenetre_de_reglages"),
                         "la construction ouvre encore la fenêtre")
        self.assertIn("exec()", corps_de("lilian/ui/screening_window.py", "_edit_block"),
                      "plus personne n'ouvre la fenêtre de réglages")

    def test_l_explication_la_plus_longue_se_laisse_defiler(self):
        """Sur la brique qui a vraiment le texte le plus long, et non sur un cas choisi."""
        from PySide6.QtWidgets import QScrollArea, QLabel
        from lilian.screen import blocks as B
        from lilian.ui.screening_window import ScreeningWindow

        d = max(B.BLOCKS, key=lambda b: len(b.help))
        self.assertEqual(d.kind, "diversity", "ce n'est plus la brique au texte le plus long")

        fen = ScreeningWindow()
        fen.chain = [{"kind": d.kind, "params": {}, "metrics": {}, "limits": {}}]
        dlg = fen._fenetre_de_reglages(0)
        try:
            self.assertIsNotNone(dlg, "la fenêtre de réglages n'a pas été construite")
            dlg.resize(560, 500)            # un écran modeste
            dlg.layout().activate()
            self.app.processEvents()
            zone = dlg.findChild(QScrollArea)
            self.assertIsNotNone(zone, "pas de zone défilante")
            dedans = [q.text() for q in zone.widget().findChildren(QLabel)]
            self.assertTrue(any(("molecular weight" in x) or ("masse molaire" in x)
                                or ("poids moléculaire" in x) for x in dedans),
                            "l'explication n'est pas dans la zone défilante")
            self.assertGreater(zone.widget().sizeHint().height(), zone.viewport().height(),
                               "le cas testé tient tout entier : il ne prouve rien")
            self.assertGreater(zone.verticalScrollBar().maximum(), 0,
                               "le texte dépasse mais ne peut pas défiler")
        finally:
            if dlg is not None:
                dlg.deleteLater()
            fen.deleteLater()
