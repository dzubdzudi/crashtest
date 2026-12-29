"""Lot 82 — ce qui a été signalé le 28 décembre.

Bouton NEB inerte, mémoire promise à PySCF, fils de calcul, textes restés en français,
largeur du panneau de scan, partage de l'écran en fin de scan, douceur du zoom.
"""
import os
import re
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from PySide6.QtWidgets import QApplication, QMessageBox


class BasePanneau(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def panneau(self):
        from lilian.ui.neb_panel import PanneauNEB
        p = PanneauNEB(lambda: None)
        self.addCleanup(p.deleteLater)
        return p

    def molecule(self, els, xyz):
        from lilian.chem.molecule import Molecule
        m = Molecule()
        for e, (x, y, z) in zip(els, xyz):
            m.add_atom(e, x, y, z)
        return m

    def deux_methanes(self):
        return self.molecule(["C", "H", "H", "H", "H"],
                             [(0, 0, 0), (.63, .63, .63), (-.63, -.63, .63),
                              (-.63, .63, -.63), (.63, -.63, -.63)])


class LeBoutonNebRepondToujours(BasePanneau):
    """« le bouton run ne run pas, il fait rien il semble même pas cliquable »."""

    def _messages(self):
        """Capte ce qu'un QMessageBox aurait montré, sans ouvrir de fenêtre."""
        vus = []
        original = QMessageBox.exec

        def faux(self_b):
            vus.append((self_b.text(), self_b.informativeText()))
            return QMessageBox.Ok

        QMessageBox.exec = faux
        self.addCleanup(lambda: setattr(QMessageBox, "exec", original))
        return vus

    def test_le_bouton_reste_cliquable_meme_sans_structures(self):
        """LE DÉFAUT : grisé, il n'apprenait rien — ni refus, ni oubli, ni panne."""
        p = self.panneau()
        self.assertTrue(p._probleme(), "ce cas doit bien poser problème")
        self.assertTrue(p.b_run.isEnabled(), "le bouton est grisé : un clic ne dira rien")

    def test_cliquer_sans_structures_explique_au_lieu_de_se_taire(self):
        p = self.panneau()
        vus = self._messages()
        p.b_run.click()
        self.assertEqual(len(vus), 1, "le clic n'a produit aucune réponse")
        self.assertTrue(vus[0][1].strip(), "le motif du refus est vide")

    def test_le_motif_du_refus_est_celui_du_panneau(self):
        p = self.panneau()
        vus = self._messages()
        attendu = p._probleme()
        p.b_run.click()
        self.assertEqual(vus[0][1], attendu)

    def test_un_refus_ne_lance_rien(self):
        p = self.panneau()
        self._messages()
        recus = []
        p.demande.connect(recus.append)
        p.b_run.click()
        self.assertEqual(recus, [])

    def test_deux_structures_valides_lancent_vraiment(self):
        p = self.panneau()
        a = self.deux_methanes()
        b = self.deux_methanes()
        b.atoms[1].x += 0.6
        p.depart.poser(a)
        p.arrivee.poser(b)
        p._verifier()
        vus = self._messages()
        recus = []
        p.demande.connect(recus.append)
        p.b_run.click()
        self.assertEqual(vus, [], "un lancement valide ne doit pas ouvrir de message")
        self.assertEqual(len(recus), 1)

    def test_le_motif_du_refus_se_lit_a_taille_normale(self):
        """Onze pixels en bas de page, c'est une note ; le motif d'un refus n'en est pas une."""
        p = self.panneau()
        p._verifier()
        taille = re.search(r"font-size:(\d+)px", p.note.styleSheet())
        self.assertIsNotNone(taille)
        self.assertGreaterEqual(int(taille.group(1)), 13)


if __name__ == "__main__":
    unittest.main()


class LeLigandEstLaMoleculeSeparee(unittest.TestCase):
    """« exactement le même rapport sans RMSD ligand et distance 1,6 Å », signalé trois fois."""

    def systeme(self, dossier, lier_proteine=True, resname_prot="XYZ", avec_ligand=True):
        import mdtraj as md
        import numpy as np
        top = md.Topology()
        ch = top.add_chain()
        prot = []
        for i in range(6):
            r = top.add_residue(resname_prot, ch, resSeq=i + 1)
            prot += [top.add_atom(n, md.element.carbon, r) for n in ("C1", "C2", "C3")]
        if lier_proteine:
            for a, b in zip(prot, prot[1:]):
                top.add_bond(a, b)
        n_lig = 0
        if avec_ligand:
            ch2 = top.add_chain()
            rl = top.add_residue("STI", ch2, resSeq=99)
            lig = [top.add_atom(n, md.element.carbon, rl) for n in ("C1", "C2", "C3", "C4")]
            for a, b in zip(lig, lig[1:]):
                top.add_bond(a, b)
            n_lig = len(lig)
        rng = np.random.default_rng(0)
        corps = rng.normal(0, 0.6, (18, 3))
        if n_lig:
            corps = np.vstack([corps, np.array([[.2, .2, .2], [.33, .25, .2],
                                                [.25, .33, .25], [.2, .25, .33]])])
        xyz = np.array([corps + np.array([0.02 * k, 0, 0]) for k in range(8)], dtype=np.float32)
        for k in range(8):
            if n_lig:
                xyz[k, 18:, 1] += 0.25 * k / 7.0
        t = md.Trajectory(xyz, top)
        t.time = np.arange(8) * 10.0
        t[0].save_pdb(os.path.join(dossier, "system.pdb"))
        t.save_dcd(os.path.join(dossier, "production.dcd"))

    def analyse(self, **kw):
        import shutil
        import tempfile
        import aide_md
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        self.systeme(d, **kw)
        journal = []
        fns = aide_md.charger(["analyse_trajectory"], journal)
        ancien = os.getcwd()
        os.chdir(d)
        try:
            return fns["analyse_trajectory"]("production", "system.pdb", duree_ns=0.08), journal
        finally:
            os.chdir(ancien)

    def test_le_ligand_n_est_pas_le_recepteur(self):
        """LE DÉFAUT : « le plus gros résidu non protéique » EST la protéine quand elle n'est pas reconnue.

        Le rapport mesurait alors l'écart de la protéine par rapport à elle-même, et annonçait une
        distance de contact de 1,6 Å — la longueur d'une liaison covalente, parce que les deux
        groupes comparés étaient le même objet.
        """
        out, _j = self.analyse()
        self.assertEqual(out.get("ligand_resname"), "STI")

    def test_le_rmsd_du_ligand_existe_sans_squelette_reconnu(self):
        out, _j = self.analyse()
        self.assertTrue(out.get("rmsd_ligand_nm"), "l'écart du ligand manque encore")
        self.assertEqual(len(out["rmsd_ligand_nm"]), 8)

    def test_les_contacts_ne_dependent_pas_de_la_superposition(self):
        """Ce sont des distances image par image : rien ne justifie qu'elles tombent avec le repère."""
        out, _j = self.analyse()
        self.assertTrue(out.get("contacts"), "les contacts manquent")

    def test_le_repere_de_superposition_est_dit(self):
        out, j = self.analyse()
        self.assertTrue(out.get("rmsd_repere"))
        self.assertTrue([l for l in j if "Superposition sur" in l])

    def test_un_systeme_sans_ligand_le_dit_au_lieu_d_omettre(self):
        out, _j = self.analyse(avec_ligand=False)
        self.assertTrue(out.get("ligand_absent"), "l'absence de ligand doit être déclarée")
        self.assertFalse(out.get("rmsd_ligand_nm"))

    def test_l_analyse_retient_le_bon_ligand(self):
        """Ce qui compte est l'IDENTIFICATION, pas son affichage.

        Ce test exigeait auparavant une vignette « Ligand : STI » en tête du rapport. Elle a été
        retirée : le nom d'un ligand est connu de qui a préparé le système, il ne s'y lit aucun
        résultat, et il occupait la première place devant les chiffres qu'on vient chercher. Le
        choix du ligand, lui, décide de TOUT le reste du rapport — écart, contacts, liaisons
        hydrogène, MM-GBSA — et doit donc rester vérifié ici.
        """
        out, _j = self.analyse()
        self.assertEqual(out.get("ligand_resname"), "STI")

    def test_le_rapport_ne_met_plus_le_nom_du_ligand_en_vignette(self):
        from lilian.md import rapport_html
        out, _j = self.analyse()
        cartes = {c[0]: c[1] for c in rapport_html.construire(out, {}).get("cards", [])}
        self.assertIsNone(cartes.get("Ligand"),
                          "le nom du ligand occupe de nouveau une vignette")
        self.assertTrue(any("RMSD" in c for c in cartes),
                        "le rapport ne montre plus rien du ligand")

    def test_le_rapport_dit_quand_il_n_a_pas_trouve_de_ligand(self):
        """Sans cela la page paraît seulement incomplète, sans qu'on sache pourquoi."""
        from lilian.md import rapport_html
        out, _j = self.analyse(avec_ligand=False)
        cartes = {c[0]: c[1] for c in rapport_html.construire(out, {}).get("cards", [])}
        self.assertEqual(cartes.get("Ligand"), "not identified")

    def test_une_proteine_reconnue_reste_traitee_comme_avant(self):
        """La règle par taille reste juste dès que la protéine est reconnue : on ne casse pas ce cas."""
        out, _j = self.analyse(resname_prot="ALA")
        self.assertEqual(out.get("ligand_resname"), "STI")


class LeScan2DParleAnglais(BasePanneau):
    """« résultat scan 2D ya marqué couple bleu/rouge et énergie, EN FRANCAIS »."""

    def setUp(self):
        import lilian.i18n as i18n
        import lilian.traduction as TR
        self.ancienne = i18n.lang()
        i18n.set_lang("en")
        TR.installer(self.app)
        self.addCleanup(lambda: i18n.set_lang(self.ancienne))

    def vues(self):
        import numpy as np
        from lilian.ui.pes_views import Pes2D, Pes3D
        a1 = [1.0 + 0.08 * i for i in range(6)]
        a2 = [1.0 + 0.10 * j for j in range(5)]
        E = np.array([[(x - 1.2) ** 2 + (y - 1.3) ** 2 for y in a2] for x in a1])
        for cls in (Pes2D, Pes3D):
            w = cls()
            w.resize(600, 420)
            w.set_data(a1, a2, E.tolist())
            self.addCleanup(w.deleteLater)
            yield w

    def test_les_noms_des_couples_sont_traduits(self):
        """Des chaînes PEINTES, rangées dans une donnée : le parcours des widgets ne les voit pas."""
        for w in self.vues():
            self.assertEqual(w.names, ["Blue pair (\u00c5)", "Red pair (\u00c5)"])

    def test_l_axe_des_energies_est_traduit(self):
        from PySide6.QtGui import QImage, QPainter
        w = list(self.vues())[1]
        vus = []
        original = QPainter.drawText

        def espion(self_p, *a):
            if a and isinstance(a[-1], str):
                vus.append(a[-1])
            return original(self_p, *a)

        img = QImage(600, 420, QImage.Format_ARGB32)
        img.fill(0xFFFFFFFF)
        p = QPainter(img)
        QPainter.drawText = espion
        try:
            w.paintEvent(None)
        except Exception:
            pass
        finally:
            QPainter.drawText = original
            p.end()
        self.assertTrue([x for x in vus if "Energy" in x], "l'axe des énergies reste en français")
        self.assertFalse([x for x in vus if "nergie" in x])

    def test_aucun_texte_francais_ne_reste_sans_traduction(self):
        """Le détecteur est la garantie que le mécanisme n'a pas de nouvelle fuite."""
        import subprocess
        racine = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        r = subprocess.run([sys.executable, os.path.join(racine, "tools", "francais_non_traduits.py")],
                           capture_output=True, text=True, cwd=racine)
        dernier = [l for l in r.stdout.splitlines() if l.strip()][-1]
        self.assertTrue(dernier.startswith("0 "), "textes français sans table :\n" + r.stdout)


class LesBoutonsDuScanAcceptentD_etreEtroits(BasePanneau):
    """« le problème c'est pas le mot surface c'est la largeur des boutons »."""

    def rangee(self, largeur, libelles=("Pick the atoms…", "Clear selection", "Save as CSV…")):
        from PySide6.QtWidgets import QHBoxLayout, QWidget
        from lilian.ui.calc_panel import BoutonEtroit
        w = QWidget()
        self.addCleanup(w.deleteLater)
        h = QHBoxLayout(w)
        h.setContentsMargins(4, 4, 4, 4)
        boutons = [BoutonEtroit(t) for t in libelles]
        for b in boutons:
            h.addWidget(b)
        w.resize(largeur, 44)
        w.show()
        for _ in range(3):
            self.app.processEvents()
        return w, boutons

    def test_un_bouton_ne_reclame_plus_la_largeur_de_son_libelle(self):
        """LE DÉFAUT : trois boutons imposaient au panneau une largeur supérieure à son volet."""
        _w, boutons = self.rangee(640)
        for b in boutons:
            self.assertLessEqual(b.minimumSizeHint().width(), 60,
                                 "%r impose encore sa largeur" % b._plein)

    def test_le_libelle_entier_s_affiche_quand_il_y_a_la_place(self):
        _w, boutons = self.rangee(640)
        self.assertEqual([b.text() for b in boutons],
                         ["Pick the atoms…", "Clear selection", "Save as CSV…"])

    def test_le_libelle_se_raccourcit_quand_la_place_manque(self):
        _w, boutons = self.rangee(240)
        for b in boutons:
            self.assertNotEqual(b.text(), b._plein, "le libellé n'a pas été raccourci")
            self.assertTrue(b.text(), "le libellé a entièrement disparu")

    def test_un_libelle_raccourci_reste_lisible_dans_l_infobulle(self):
        """Raccourci à l'écran, jamais perdu."""
        _w, boutons = self.rangee(240)
        for b in boutons:
            self.assertIn(b._plein, b.toolTip())

    def test_le_libelle_entier_revient_quand_la_place_revient(self):
        w, boutons = self.rangee(240)
        w.resize(640, 44)
        for _ in range(3):
            self.app.processEvents()
        self.assertEqual([b.text() for b in boutons], [b._plein for b in boutons])

    def test_la_rangee_entiere_tient_dans_un_volet_etroit(self):
        w, _b = self.rangee(640)
        self.assertLess(w.minimumSizeHint().width(), 220,
                        "la rangée impose encore une largeur que le volet n'a pas")


class LaMemoirePromiseAPyscf(unittest.TestCase):
    """« ERREUR : PySCF n'a rien produit… 1.6 Go demandés d'un coup », sur du méthane."""

    def worker(self, noms=("_usable_memory_mb", "_memoire_libre_mb")):
        """Extrait du programme embarqué les deux fonctions voulues, et rien d'autre.

        Le programme s'exécute d'un bout à l'autre dès qu'on le charge : il lit `job.json` et
        calcule. On n'en prend donc que les définitions nécessaires, comme le fait déjà l'aide
        de la dynamique — ce qui éprouve bien le code qui part chez l'utilisateur.
        """
        import ast as A
        import pathlib
        import re
        racine = pathlib.Path(__file__).resolve().parent.parent
        src = (racine / "lilian" / "qm" / "pyscfrun.py").read_text(encoding="utf-8")
        corps = re.search(r"WORKER = PREAMBLE \+ r'''(.*?)'''", src, re.S).group(1)
        arbre = A.parse(corps)
        voulues = set(noms)
        gardes = [n for n in arbre.body
                  if isinstance(n, A.FunctionDef) and n.name in voulues]
        self.assertEqual({n.name for n in gardes}, voulues,
                         "le programme embarqué ne porte plus ces fonctions")
        espace = {"__name__": "worker_essai"}
        exec(compile(A.Module(body=gardes, type_ignores=[]), "worker_essai", "exec"), espace)
        return espace

    def test_sans_mesure_la_promesse_reste_modeste(self):
        """LE DÉFAUT : sous Windows, `psutil` absent et `os.sysconf` inexistant → aucune limite.

        Le garde-fou rendait alors la totalité demandée, sur la plateforme même où il devait
        servir : PySCF se croyait autorisé à quatre gigaoctets et tentait l'allocation d'un seul
        bloc qui échoue, après des minutes de calcul.
        """
        espace = self.worker()
        um, libre = espace["_usable_memory_mb"], espace["_memoire_libre_mb"]
        espace["_memoire_libre_mb"] = lambda: 0.0
        try:
            self.assertLessEqual(um(4000.0), 1500.0)
            self.assertGreaterEqual(um(4000.0), 400.0)
        finally:
            espace["_memoire_libre_mb"] = libre

    def test_une_mesure_connue_est_respectee(self):
        espace = self.worker()
        espace["_memoire_libre_mb"] = lambda: 1000.0
        self.assertAlmostEqual(espace["_usable_memory_mb"](4000.0), 600.0, places=3)

    def test_la_voie_windows_est_employee_quand_les_autres_se_taisent(self):
        """Sans elle, ni psutil ni sysconf ne répondent sur la plateforme visée."""
        import builtins
        import os as _os
        espace = self.worker(("_memoire_libre_mb", "_memoire_windows_mb"))
        espace["_memoire_windows_mb"] = lambda: 2222.0
        vrai = builtins.__import__

        def sans_psutil(nom, *a, **k):
            if nom == "psutil":
                raise ImportError("absent")
            return vrai(nom, *a, **k)

        sysconf = getattr(_os, "sysconf", None)
        builtins.__import__ = sans_psutil
        if sysconf is not None:
            del _os.sysconf
        try:
            self.assertEqual(espace["_memoire_libre_mb"](), 2222.0)
        finally:
            builtins.__import__ = vrai
            if sysconf is not None:
                _os.sysconf = sysconf

    def test_la_voie_windows_rend_zero_ailleurs(self):
        """Sur une machine qui n'est pas Windows, elle doit se taire, pas lever."""
        espace = self.worker(("_memoire_windows_mb",))
        self.assertEqual(espace["_memoire_windows_mb"](), 0.0)

    def test_psutil_est_embarque_dans_la_build(self):
        """Déclaré dans requirements mais absent du .spec, il ne part pas avec l'exécutable."""
        import pathlib
        racine = pathlib.Path(__file__).resolve().parent.parent
        self.assertIn("psutil", (racine / "requirements.txt").read_text(encoding="utf-8"))
        self.assertIn("'psutil'", (racine / "lilian.spec").read_text(encoding="utf-8"))
        self.assertIn("psutil", (racine / "THIRD-PARTY-LICENSES.md").read_text(encoding="utf-8"))

    def test_un_manque_de_memoire_est_reconnu(self):
        from lilian.qm import pyscfrun
        self.assertTrue(pyscfrun._manque_de_memoire(
            ["malloc(1600136696) failed in CVHFallocate_JKArray"]))
        self.assertTrue(pyscfrun._manque_de_memoire(["std::bad_alloc"]))
        self.assertFalse(pyscfrun._manque_de_memoire(["SCF did not converge"]))

    def test_le_message_ne_promet_plus_une_correction_absente(self):
        from lilian.qm import pyscfrun
        txt = pyscfrun.explain_failure(
            ["malloc(1600136696) failed in CVHFallocate_JKArray"], 1, {"memory_gb": 4})
        self.assertIn("1.6", txt)
        self.assertNotIn("intégrales sur grille", txt,
                         "ce ne sont pas des intégrales sur grille")
        self.assertNotIn("supprime la cause", txt,
                         "la version annonçait une correction qui n'opérait pas sous Windows")


class LesCoeursParDefaut(unittest.TestCase):
    """« l'utilisation des cœurs est réglée sur auto par défaut ? » — non, et c'était la lenteur."""

    def test_on_vise_les_coeurs_physiques_et_non_leur_moitie(self):
        """LE DÉFAUT : la moitié des cœurs LOGIQUES laissait la moitié du processeur inutilisée
        sur une machine sans hyperthreading — et un scan y paraissait deux fois trop lent."""
        from lilian.ui.calc_panel import _coeurs_depuis
        self.assertEqual(_coeurs_depuis(8, 16), 8, "on n'utilise pas les huit cœurs physiques")
        self.assertEqual(_coeurs_depuis(8, 8), 8, "sans hyperthreading, on en laissait la moitié")
        self.assertEqual(_coeurs_depuis(1, 2), 1)

    def test_sans_mesure_on_retombe_sur_l_ancienne_regle(self):
        from lilian.ui.calc_panel import _coeurs_depuis
        self.assertEqual(_coeurs_depuis(None, 16), 8)
        self.assertEqual(_coeurs_depuis(None, None), 1)

    def test_le_compte_reste_sensé_sur_cette_machine(self):
        import os
        from lilian.ui.calc_panel import coeurs_par_defaut
        n = coeurs_par_defaut()
        self.assertGreaterEqual(n, 1)
        self.assertLessEqual(n, os.cpu_count() or 2)


class LeZoomDuGrapheEstDoux(BasePanneau):
    """« pour le zoom en scan : fais avec le système de pincement plutôt, et plus doux »."""

    def graphe(self):
        from lilian.ui.calc_panel import ScanWidget
        w = ScanWidget()
        self.addCleanup(w.deleteLater)
        w.resize(1200, 400)
        w.set_data([1.0 + 0.02 * i for i in range(50)], [float(i) for i in range(50)],
                   None, [0] * 30 + [1] * 20, ["a", "b"])
        w.fusionner = True
        return w

    def test_un_cran_de_molette_ne_bondit_plus(self):
        """LE DÉFAUT : facteur fixe de 1,25 par cran, et le pavé tactile en envoie des dizaines
        par seconde — la figure atteignait le grossissement maximal avant qu'on lève les doigts."""
        w = self.graphe()
        w._appliquer_zoom(120.0)
        self.assertLess(w.zoom, 1.15, "un seul cran grossit encore trop")
        self.assertGreater(w.zoom, 1.03, "un cran ne fait plus rien")

    def test_le_zoom_suit_l_amplitude_du_geste(self):
        """Un facteur fixe ignore la force du geste : on ne peut pas s'arrêter où l'on veut."""
        w = self.graphe()
        w._appliquer_zoom(120.0)
        petit = w.zoom
        w.zoom = 1.0
        w._appliquer_zoom(600.0)
        self.assertGreater(w.zoom, petit * 1.2, "un grand geste ne zoome pas plus qu'un petit")

    def test_le_zoom_reste_borne(self):
        w = self.graphe()
        for _ in range(200):
            w._appliquer_zoom(500.0)
        self.assertLessEqual(w.zoom, 20.0)
        for _ in range(400):
            w._appliquer_zoom(-500.0)
        self.assertGreaterEqual(w.zoom, 1.0)
        self.assertEqual(w.centre, 0.5, "revenu à la vue entière, le centre doit se remettre")

    def test_le_pincement_est_capte(self):
        """Sans `grabGesture`, Qt ne compose jamais les deux doigts et le widget ne reçoit rien."""
        from PySide6.QtCore import QEvent, Qt
        w = self.graphe()

        class FauxGeste(QEvent):
            def __init__(self, valeur):
                super().__init__(QEvent.NativeGesture)
                self._v = valeur

            def gestureType(self):
                return Qt.ZoomNativeGesture

            def value(self):
                return self._v

        avant = w.zoom
        self.assertTrue(w.event(FauxGeste(0.10)), "le geste natif n'est pas traité")
        self.assertGreater(w.zoom, avant, "le pincement n'a pas grossi la figure")

    def test_le_pincement_ne_fait_rien_hors_du_mode_fusionne(self):
        """En panneaux séparés, chaque série a déjà son axe : il n'y a rien à rapprocher."""
        from PySide6.QtCore import QEvent, Qt
        w = self.graphe()
        w.fusionner = False

        class FauxGeste(QEvent):
            def __init__(self):
                super().__init__(QEvent.NativeGesture)

            def gestureType(self):
                return Qt.ZoomNativeGesture

            def value(self):
                return 0.2

        w.event(FauxGeste())
        self.assertEqual(w.zoom, 1.0)


class LEcranDeFinDeScan(unittest.TestCase):
    """« à la fin d'un scan, met l'écran en 3D seul et fais une séparation 50/50 »."""

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def fenetre(self):
        from lilian.ui.main_window import MainWindow
        w = MainWindow()
        self.addCleanup(w.close)
        w.resize(1400, 800)
        w.show()
        for _ in range(4):
            self.app.processEvents()
        return w

    def test_la_2d_s_efface_au_profit_de_la_3d(self):
        """Un scan se lit en regardant le profil et la géométrie ensemble ; la 2D n'a plus rien à montrer."""
        w = self.fenetre()
        w.set_view_mode(1)
        self.app.processEvents()
        self.assertTrue(w.view2d.isVisibleTo(w))
        w.ecran_fin_de_scan()
        self.app.processEvents()
        self.assertFalse(w.view2d.isVisibleTo(w), "l'éditeur 2D occupe encore la moitié gauche")
        self.assertTrue(w.view3d.isVisibleTo(w))

    def test_le_bouton_de_mode_suit_ce_qui_est_affiche(self):
        """Sinon l'écran dit une chose et la barre en dit une autre."""
        w = self.fenetre()
        w.set_view_mode(1)
        w.ecran_fin_de_scan()
        self.app.processEvents()
        self.assertTrue(w.modes.button(0).isChecked())

    def test_le_volet_de_resultat_prend_la_moitie(self):
        w = self.fenetre()
        w.calc_dock.show()
        for _ in range(4):
            self.app.processEvents()
        w.ecran_fin_de_scan()
        for _ in range(6):
            self.app.processEvents()
        part = w.calc_dock.width() / float(max(1, w.width()))
        self.assertGreater(part, 0.33, "le volet garde sa largeur de volet (%.2f)" % part)
        self.assertLess(part, 0.67, "le volet a tout pris (%.2f)" % part)

    def test_rien_n_est_verrouille(self):
        """Celui qui préfère son propre partage doit pouvoir le reprendre."""
        w = self.fenetre()
        w.ecran_fin_de_scan()
        self.app.processEvents()
        w.set_view_mode(1)
        self.app.processEvents()
        self.assertTrue(w.view2d.isVisibleTo(w))

    def test_le_panneau_de_calcul_demande_sans_connaitre_la_fenetre(self):
        """Dans un test ou un hôte sans cette disposition, il ne doit rien se passer de fâcheux."""
        from PySide6.QtWidgets import QWidget
        from lilian.ui.calc_panel import CalcPanel
        hote = QWidget()
        self.addCleanup(hote.deleteLater)
        p = CalcPanel(lambda: None, lambda: None, lambda: None)
        p.setParent(hote)
        p._ecran_de_lecture_du_scan()      # l'hôte n'a pas `ecran_fin_de_scan` : rien ne doit casser


class UnLancementRefuseSeDit(unittest.TestCase):
    """« le bouton ne semble rien faire on dirait juste un rectangle vert sans rien »."""

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def panneau(self):
        from lilian.ui.calc_panel import CalcPanel
        p = CalcPanel(lambda: None, lambda: None, lambda: None)
        self.addCleanup(p.deleteLater)
        return p

    def _messages(self):
        vus = []
        original = QMessageBox.exec

        def faux(self_b):
            vus.append((self_b.text(), self_b.informativeText()))
            return QMessageBox.Ok

        QMessageBox.exec = faux
        self.addCleanup(lambda: setattr(QMessageBox, "exec", original))
        return vus

    class FilFactice:
        def isRunning(self):
            return True

    def test_un_calcul_deja_en_cours_ne_se_tait_plus(self):
        """LE DÉFAUT : `if self.thread and self.thread.isRunning(): return`.

        Tous les lancements du logiciel passent par là. Dès qu'un fil tournait encore — y compris
        un fil resté debout après l'échec du calcul précédent — TOUT bouton « Lancer » devenait
        inerte, sans message et sans trace.
        """
        p = self.panneau()
        p.thread = self.FilFactice()
        p._last = {"label": "PySCF scan"}
        vus = self._messages()
        p._start(lambda c: None, "NEB", {}, ["C"], [[0.0, 0.0, 0.0]], [], "")
        self.assertEqual(len(vus), 1, "le refus est resté muet")

    def test_le_message_nomme_les_deux_calculs(self):
        p = self.panneau()
        p.thread = self.FilFactice()
        p._last = {"label": "PySCF scan"}
        vus = self._messages()
        p._start(lambda c: None, "NEB", {}, ["C"], [[0.0, 0.0, 0.0]], [], "")
        self.assertIn("NEB", vus[0][0], "on ne dit pas ce qui n'a pas été lancé")
        self.assertIn("PySCF scan", vus[0][0], "on ne dit pas ce qui occupe la place")

    def test_rien_n_est_lance_malgre_tout(self):
        p = self.panneau()
        p.thread = self.FilFactice()
        p._last = {}
        self._messages()
        lances = []
        p._start(lambda c: lances.append(1), "NEB", {}, ["C"], [[0.0, 0.0, 0.0]], [], "")
        self.assertEqual(lances, [])


class LaFenetreNebMontreCeQuiSePasse(BasePanneau):
    """« déjà faire que la fenêtre prenne tout l'écran et ajouter un petit endroit où mettre les log »."""

    def test_la_fenetre_prend_l_ecran_utile(self):
        from PySide6.QtGui import QGuiApplication
        from lilian.ui.neb_window import FenetreNEB
        f = FenetreNEB(lambda: None)
        self.addCleanup(f.deleteLater)
        dispo = QGuiApplication.primaryScreen().availableGeometry()
        self.assertGreaterEqual(f.width(), int(dispo.width() * 0.95),
                                "la fenêtre laisse de la place perdue en largeur")
        self.assertGreaterEqual(f.height(), int(dispo.height() * 0.95))

    def test_la_fenetre_a_un_journal(self):
        """Un calcul qui dure sans donner signe de vie ne se distingue pas d'un calcul mort."""
        p = self.panneau()
        self.assertTrue(hasattr(p, "journal"))
        p.dire("première ligne")
        p.dire("deuxième ligne")
        self.assertIn("deuxième ligne", p.journal.toPlainText())

    def test_le_journal_se_vide_a_chaque_lancement(self):
        p = self.panneau()
        p.dire("vieux message")
        p.vider_journal()
        self.assertEqual(p.journal.toPlainText().strip(), "")

    def test_le_panneau_de_calcul_alimente_ce_journal(self):
        from lilian.ui.calc_panel import CalcPanel
        from lilian.ui.neb_window import FenetreNEB
        p = CalcPanel(lambda: None, lambda: None, lambda: None)
        self.addCleanup(p.deleteLater)
        f = FenetreNEB(lambda: None)
        self.addCleanup(f.deleteLater)
        p._neb_fen = f
        f.show()
        for _ in range(3):
            self.app.processEvents()
        p._append_log("image 3/12")
        self.assertIn("image 3/12", f.panneau.journal.toPlainText(),
                      "la fenêtre masque la principale : sans relais, on ne voit rien")


class LesCalculsDuMatMethSontNumerotes(unittest.TestCase):
    """« quand y'en a plusieurs ça mettre pour calcul 1, calcul 2 etc »."""

    def resultat(self, kind="dft", **params):
        return {"kind": kind, "params": params, "summary": {},
                "engine": "pyscf", "level": "B3LYP/def2-SVP"}

    def titres(self, resultats):
        from lilian import methods
        return [l for l in methods.generate(resultats).splitlines()
                if l[:1].isupper() and "." in l[:60] and not l.startswith(("[", "MATERIALS", "REFER"))]

    def test_un_calcul_seul_garde_son_titre_nu(self):
        """Le numéro n'apparaît que là où il sert."""
        t = self.titres([self.resultat(task="opt")])
        self.assertTrue([x for x in t if x.startswith("Quantum-chemical calculations.")])
        self.assertFalse([x for x in t if "calculation 1" in x])

    def test_plusieurs_calculs_du_meme_type_sont_numerotes(self):
        """LE DÉFAUT : trois paragraphes ouvraient tous sur le même titre, sans rien pour les distinguer."""
        t = self.titres([self.resultat(task="opt"), self.resultat(task="freq"),
                         self.resultat(task="sp")])
        for n in (1, 2, 3):
            self.assertTrue([x for x in t if "calculation %d of 3" % n in x],
                            "le calcul %d n'est pas numéroté" % n)

    def test_chaque_type_a_sa_propre_numerotation(self):
        t = self.titres([self.resultat(task="opt"), self.resultat(task="freq"),
                         self.resultat(kind="md", production_ns=1.0)])
        self.assertTrue([x for x in t if x.startswith("Molecular dynamics.")],
                        "une dynamique seule ne doit pas être numérotée")
        self.assertTrue([x for x in t if "calculation 2 of 2" in x])
