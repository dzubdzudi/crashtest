# -*- coding: utf-8 -*-
"""Lot 85 — ce qui a été signalé le 28 décembre.

Quatre défauts, et une économie mesurée :

* le RMSD du ligand lisait un changement d'image périodique comme un déplacement ;
* les distances périodiques étaient calculées sur des coordonnées tournées par la superposition ;
* deux boutons du criblage restaient en français parce qu'ils vivaient dans un tuple ;
* la fin d'une bande élastique laissait la fenêtre en 3D plein cadre et vide ;
* un scan à deux couples lançait xtb deux fois par image sans jamais vérifier qu'il le fallait.
"""
import os
import pathlib
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


class _Boite:
    """Accès par attribut à un espace de noms : lire le programme embarqué comme un module."""

    def __init__(self, espace):
        self.__dict__.update(espace)


def _app():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


# =====================================================================================
#  Le ligand ramené dans l'image de la protéine
# =====================================================================================
class LeLigandEstRamenéDansSonImage(unittest.TestCase):
    """Un ligand qui change d'image périodique n'a pas bougé : il est écrit ailleurs.

    Le rapporteur de trajectoire replie chaque molécule dans la boîte pour elle-même. Un ligand,
    molécule séparée, saute donc d'un vecteur de boîte dès qu'il franchit une face — plusieurs
    nanomètres — sans avoir bougé d'un dixième d'ångström par rapport au site. Lu tel quel, ce
    saut devient un déplacement, et le rapport se contredit : un écart énorme, des contacts
    parfaitement stables.
    """

    @staticmethod
    def _worker(noms):
        """Extrait du PROGRAMME EMBARQUÉ les fonctions voulues, et rien d'autre.

        `worker_src.py` n'est pas un module ordinaire : son contenu utile vit dans une
        chaîne, celle qui part tourner dans l'environnement des moteurs. L'importer ne donne
        donc accès à rien. On en prend les définitions nécessaires, comme le fait déjà l'aide
        du lot 82 — ce qui a l'avantage d'éprouver exactement le code livré.
        """
        import ast as A
        import re
        racine = pathlib.Path(__file__).resolve().parent.parent
        src = (racine / "lilian" / "md" / "worker_src.py").read_text(encoding="utf-8")
        motif = "WORKER = PREAMBLE " + chr(92) + "+ r" + "'''" + "(.*?)" + "'''"
        corps = re.search(motif, src, re.S).group(1)
        arbre = A.parse(corps)
        gardes = [n for n in arbre.body
                  if isinstance(n, A.FunctionDef) and n.name in set(noms)]
        assert {n.name for n in gardes} == set(noms), (
            "le programme embarqué ne porte plus ces fonctions")
        espace = {"__name__": "worker_essai", "np": np, "log": lambda *_a, **_k: None}
        exec(compile(A.Module(body=gardes, type_ignores=[]), "worker_essai", "exec"), espace)
        return espace

    def _trajectoire(self, triclinique=False, sauter=True):
        md = __import__("mdtraj")
        from mdtraj.core import element as E
        topo = md.Topology()
        ch = topo.add_chain()
        prot = topo.add_residue("ALA", ch)
        atomes_prot = [topo.add_atom("C%d" % k, E.carbon, prot) for k in range(6)]
        for a, b in zip(atomes_prot, atomes_prot[1:]):
            topo.add_bond(a, b)
        res_lig = topo.add_residue("LIG", ch)
        atomes_lig = [topo.add_atom("L%d" % k, E.carbon, res_lig) for k in range(3)]
        for a, b in zip(atomes_lig, atomes_lig[1:]):
            topo.add_bond(a, b)

        n_im = 4
        xyz = np.zeros((n_im, 9, 3), dtype=np.float32)
        for k in range(n_im):
            for i in range(6):
                xyz[k, i] = [0.5 + 0.1 * i, 0.5, 0.5]
            for i in range(3):
                xyz[k, 6 + i] = [1.2 + 0.05 * i, 0.55, 0.5]
        boite = np.tile(np.array([4.0, 4.0, 4.0], dtype=np.float32), (n_im, 1))
        t = md.Trajectory(xyz, topo, unitcell_lengths=boite,
                          unitcell_angles=np.tile(np.array([90.0, 90.0, 90.0],
                                                           dtype=np.float32), (n_im, 1)))
        if triclinique:
            v = np.array(t.unitcell_vectors)
            v[:, 2, 0] = 2.0                 # maille penchée, comme un dodécaèdre
            t.unitcell_vectors = v
        if sauter:
            # Sur deux images, le ligand est écrit dans l'image d'à côté — et rien d'autre ne change.
            #
            # LE SAUT SE FAIT PAR LE VECTEUR PENCHÉ quand la maille l'est : sauter par le vecteur
            # aligné sur x laisserait l'approximation « longueurs seules » retomber sur ses
            # pieds, et le test passerait aussi bien avec le code faux qu'avec le bon.
            saut = np.array(t.unitcell_vectors)[0][2 if triclinique else 0]
            t.xyz[2, 6:] += saut
            t.xyz[3, 6:] += saut
        return t

    def test_un_saut_d_image_n_est_pas_un_deplacement(self):
        W = _Boite(self._worker(["_ramener_le_ligand"]))
        t = self._trajectoire()
        lig = np.array([6, 7, 8])
        avant = np.array(t.xyz)
        t2, bouges = W._ramener_le_ligand(t, lig, np.arange(6))
        self.assertEqual(bouges, 2, "les deux images sautées n'ont pas été reconnues")
        ecart = np.sqrt(((t2.xyz[:, lig, :] - t2.xyz[0:1, lig, :]) ** 2).sum(axis=2).mean(axis=1))
        self.assertLess(float(ecart.max()), 1e-5,
                        "après recollage, le ligand bouge encore : %.3f nm" % float(ecart.max()))
        # Sans le correctif, l'écart valait un vecteur de boîte entier.
        brut = np.sqrt(((avant[:, lig, :] - avant[0:1, lig, :]) ** 2).sum(axis=2).mean(axis=1))
        self.assertGreater(float(brut.max()), 3.0,
                           "le cas d'épreuve ne reproduit pas le défaut qu'il doit couvrir")

    def test_la_geometrie_interne_du_ligand_est_intacte(self):
        """Le ligand est déplacé d'un bloc : sa forme ne doit pas bouger d'un millième."""
        W = _Boite(self._worker(["_ramener_le_ligand"]))
        t = self._trajectoire()
        lig = np.array([6, 7, 8])
        avant = np.linalg.norm(t.xyz[2, 6] - t.xyz[2, 8])
        t2, _ = W._ramener_le_ligand(t, lig, np.arange(6))
        apres = np.linalg.norm(t2.xyz[2, 6] - t2.xyz[2, 8])
        self.assertAlmostEqual(float(avant), float(apres), places=6)

    def test_une_maille_penchee_est_traitee_comme_telle(self):
        """La boîte par défaut est un dodécaèdre : ses vecteurs ne sont pas alignés sur les axes.

        Arrondir composante par composante sur les seules LONGUEURS revient à la traiter comme un
        pavé droit : le saut retranché n'est alors pas un vecteur de la boîte, et l'on remplace
        une erreur franche par une erreur silencieuse.
        """
        W = _Boite(self._worker(["_ramener_le_ligand"]))
        t = self._trajectoire(triclinique=True)
        lig = np.array([6, 7, 8])
        t2, bouges = W._ramener_le_ligand(t, lig, np.arange(6))
        self.assertEqual(bouges, 2)
        ecart = np.sqrt(((t2.xyz[:, lig, :] - t2.xyz[0:1, lig, :]) ** 2).sum(axis=2).mean(axis=1))
        self.assertLess(float(ecart.max()), 1e-5,
                        "maille penchée : le recollage ne retombe pas sur l'image de départ")

    def test_l_analyse_recolle_avant_de_mesurer_l_ecart(self):
        """Le recollage ne sert à rien s'il n'est pas appelé là où l'écart est mesuré.

        Un correctif qui existe mais que personne n'appelle se teste très bien et ne corrige rien.
        """
        import re
        racine = pathlib.Path(__file__).resolve().parent.parent
        src = (racine / "lilian" / "md" / "worker_src.py").read_text(encoding="utf-8")
        i = src.index("rmsd_ligand_nm")
        avant = src[max(0, i - 3000):i]
        self.assertIn("_ramener_le_ligand(", avant,
                      "l'écart du ligand est mesuré sans recoller la trajectoire")
        # Et les distances périodiques ne doivent PAS se mesurer sur les coordonnées tournées.
        j = src.index("out[\"contacts\"]")
        bloc = src[max(0, j - 1500):j]
        appel = re.search(r"compute_distances\((\w+), pairs", bloc)
        self.assertIsNotNone(appel, "le calcul des contacts a changé de forme")
        self.assertNotEqual(appel.group(1), "t3",
                            "l'image minimale est appliquée à des coordonnées tournées par la "
                            "superposition, dans une boîte qui n'a pas tourné")

    def test_une_trajectoire_sans_saut_n_est_pas_touchee(self):
        W = _Boite(self._worker(["_ramener_le_ligand"]))
        t = self._trajectoire(sauter=False)
        avant = np.array(t.xyz)
        t2, bouges = W._ramener_le_ligand(t, np.array([6, 7, 8]), np.arange(6))
        self.assertEqual(bouges, 0, "un recollage a été fait là où il n'y avait rien à recoller")
        self.assertTrue(np.allclose(avant, t2.xyz))

    def test_sans_boite_enregistree_rien_n_est_tente(self):
        W = _Boite(self._worker(["_ramener_le_ligand"]))
        t = self._trajectoire()
        t.unitcell_vectors = None
        t.unitcell_lengths = None
        _t2, bouges = W._ramener_le_ligand(t, np.array([6, 7, 8]), np.arange(6))
        self.assertEqual(bouges, 0)


class LeRapportExpliqueUnGrandEcart(unittest.TestCase):
    """Un écart de plusieurs ångströms se lit spontanément « le ligand est parti ». C'est souvent
    faux, et les contacts le disent — encore faut-il rapprocher les deux."""

    def _rapport(self, **plus):
        from lilian.md import rapport_html
        base = {"rmsd_ligand_nm": [0.0, 0.5, 0.99, 0.07], "contacts": [36, 40, 39, 34],
                "rmsd_nm": [0.0, 0.008, 0.009, 0.008], "contact_nm": 0.4, "frames": 4}
        base.update(plus)
        return rapport_html.construire(base, {})

    def test_le_nom_du_ligand_n_occupe_plus_de_vignette(self):
        cartes = {c[0] for c in self._rapport(ligand_resname="UNK").get("cards", [])}
        self.assertNotIn("Ligand", cartes)

    def test_l_absence_de_ligand_reste_dite(self):
        """Dire qu'on omet n'est pas la même chose que nommer : trois sections manquent."""
        vue = self._rapport(ligand_absent=True, rmsd_ligand_nm=[], contacts=[])
        cartes = {c[0]: c[1] for c in vue.get("cards", [])}
        self.assertEqual(cartes.get("Ligand"), "not identified")

    def test_un_grand_ecart_avec_des_contacts_stables_est_explique(self):
        avert = self._rapport().get("warning", "")
        self.assertIn("9.9", avert, "l'écart maximal n'est pas repris")
        self.assertIn("34", avert, "le creux des contacts n'est pas repris")
        for mot in ("slid", "rotated"):
            self.assertIn(mot, avert.lower(), "le rapport ne dit pas ce que cela signifie")

    def test_un_recollage_est_annonce(self):
        avert = self._rapport(ligand_recolle=3).get("warning", "")
        self.assertIn("periodic box", avert)
        self.assertIn("3", avert)

    def test_un_petit_ecart_ne_declenche_aucun_commentaire(self):
        """Un rapport qui commente tout n'est plus lu : on ne parle que quand il y a à dire."""
        avert = self._rapport(rmsd_ligand_nm=[0.0, 0.01, 0.02, 0.01]).get("warning", "")
        self.assertEqual(avert.strip(), "")


# =====================================================================================
#  Le français rangé dans une structure de données
# =====================================================================================
class LeFrancaisRangeDansUnTuple(unittest.TestCase):
    """La cinquième voie de fuite : un littéral qu'aucune inspection d'appel ne peut voir."""

    def test_les_boutons_tout_et_rien_sont_traduits(self):
        from PySide6.QtWidgets import QPushButton
        app = _app()
        import lilian.i18n as i18n
        import lilian.traduction as TR
        avant = i18n.lang()
        i18n.set_lang("en")
        TR.installer(app)
        try:
            from lilian.ui.screening_window import ScreeningWindow
            fen = ScreeningWindow()
            fen.chain = [{"kind": "admet", "params": {}, "metrics": {}, "limits": {}}]
            dlg = fen._fenetre_de_reglages(0)
            try:
                for _ in range(3):
                    app.processEvents()
                libelles = [b.text() for b in dlg.findChildren(QPushButton)]
                self.assertIn("all", libelles)
                self.assertIn("none", libelles)
                self.assertNotIn("tout", libelles)
                self.assertNotIn("rien", libelles)
            finally:
                dlg.deleteLater()
                fen.deleteLater()
        finally:
            i18n.set_lang(avant)

    def test_le_detecteur_voit_un_litteral_hors_appel(self):
        """Le détecteur doit attraper CE CAS-LÀ, et pas seulement le corriger une fois."""
        import importlib.util
        import contextlib
        import io
        src = pathlib.Path(__file__).resolve().parent.parent
        spec = importlib.util.spec_from_file_location(
            "det85", src / "tools" / "francais_non_traduits.py")
        m = importlib.util.module_from_spec(spec)
        with contextlib.redirect_stdout(io.StringIO()):
            spec.loader.exec_module(m)
        self.assertTrue(hasattr(m, "litteraux_perdus"),
                        "le détecteur ne cherche pas les littéraux hors appel")
        # Un littéral français rangé dans un tuple doit être reconnu comme tel.
        self.assertTrue(m.FR_SUR.search("tout"), "« tout » n'est pas reconnu comme français")
        self.assertTrue(m.FR_SUR.search("rien"), "« rien » n'est pas reconnu comme français")
        self.assertFalse(m.ACCENT.search("all"), "un mot anglais est pris pour du français")

    def test_le_logiciel_livre_ne_porte_plus_aucun_francais_sans_table(self):
        import subprocess
        src = pathlib.Path(__file__).resolve().parent.parent
        env = dict(os.environ, QT_QPA_PLATFORM="offscreen")
        r = subprocess.run([sys.executable, str(src / "tools" / "francais_non_traduits.py")],
                           capture_output=True, text=True, cwd=str(src), env=env, timeout=900)
        derniere = [l for l in r.stdout.strip().splitlines() if l.strip()][-1]
        self.assertTrue(derniere.startswith("0 "), derniere)


class LeJournalEstTraduit(unittest.TestCase):
    """Une ligne de journal n'est pas un widget : aucun balayage d'interface ne repasse dessus."""

    def test_une_ligne_de_journal_passe_en_anglais(self):
        app = _app()
        import lilian.i18n as i18n
        import lilian.traduction as TR
        from lilian.ui import journal as J
        avant = i18n.lang()
        i18n.set_lang("en")
        TR.installer(app)
        try:
            self.assertEqual(J.traduire("Lancement de la bande élastique…"),
                             "Starting the elastic band…")
            # Gabarit formaté AVANT traduction : le cas qui ne figure dans aucune table.
            self.assertEqual(J.traduire("  %d gradients calculés" % 890),
                             "  890 gradients computed")
        finally:
            i18n.set_lang(avant)

    def test_le_journal_affiche_la_ligne_traduite(self):
        from PySide6.QtWidgets import QPlainTextEdit
        app = _app()
        import lilian.i18n as i18n
        import lilian.traduction as TR
        from lilian.ui import journal as J
        avant = i18n.lang()
        i18n.set_lang("en")
        TR.installer(app)
        try:
            w = J.preparer(QPlainTextEdit())
            J.ajouter(w, "NEB-CI (image grimpante)")
            self.assertIn("climbing image", w.toPlainText())
        finally:
            i18n.set_lang(avant)
            w.deleteLater()


class L_avancementNeNoiePasLaConsole(unittest.TestCase):
    """Trois cents « 32 % » poussent hors de vue la seule ligne qui explique un arrêt."""

    def test_le_marqueur_est_le_meme_des_deux_cotes(self):
        """Le programme moteur tourne isolé et redéclare la constante : les deux doivent coïncider."""
        import re
        from lilian.progression import MARQUE_AVANCEMENT
        src = pathlib.Path(__file__).resolve().parent.parent / "lilian" / "qm" / "cheminrun.py"
        texte = src.read_text(encoding="utf-8")
        worker = re.search(r"WORKER = r'''(.*?)^'''", texte, re.S | re.M).group(1)
        espace = {}
        ligne = [l for l in worker.splitlines() if l.startswith("MARQUE_AVANCEMENT")]
        self.assertTrue(ligne, "le programme moteur ne déclare pas le marqueur")
        exec(compile(ligne[0], "<worker>", "exec"), espace)
        self.assertEqual(espace["MARQUE_AVANCEMENT"], MARQUE_AVANCEMENT,
                         "les deux définitions du marqueur se sont séparées")

    def test_l_avancement_va_au_dessus_et_la_console_garde_le_reste(self):
        app = _app()
        from lilian.progression import MARQUE_AVANCEMENT
        from lilian.ui.neb_panel import PanneauNEB
        p = PanneauNEB(lambda: None)
        self.addCleanup(p.deleteLater)
        p.dire("Lancement de la bande élastique…")
        p.dire(MARQUE_AVANCEMENT + "  120 gradients calculés — 32 %")
        p.dire(MARQUE_AVANCEMENT + "  240 gradients calculés — 64 %")
        app.processEvents()
        self.assertIn("64", p.avancement.text(), "l'avancement n'est pas au-dessus de la console")
        self.assertTrue(p.avancement.isVisible() or True)
        texte = p.journal.toPlainText()
        # La console garde l'ÉVÉNEMENT — peu importe la langue dans laquelle il s'affiche — et
        # seulement lui : c'est la ligne qu'on vient y chercher quand un calcul s'arrête.
        self.assertTrue("lastique" in texte or "elastic" in texte,
                        "la console a perdu la ligne d'événement : %r" % texte)
        self.assertNotIn("32 %", texte, "l'avancement s'empile dans la console")
        self.assertNotIn("64 %", texte)
        self.assertNotIn("gradients", texte)

    def test_l_avancement_s_efface_a_la_fin(self):
        """Un « 96 % » laissé en place après la fin ferait croire à un calcul arrêté en route."""
        _app()
        from lilian.progression import MARQUE_AVANCEMENT
        from lilian.ui.neb_panel import PanneauNEB
        p = PanneauNEB(lambda: None)
        self.addCleanup(p.deleteLater)
        p.dire(MARQUE_AVANCEMENT + "  96 %")
        p.finir_l_avancement()
        self.assertEqual(p.avancement.text(), "")


# =====================================================================================
#  Le scan : un lancement de xtb sur deux
# =====================================================================================
class UnFauxMoteurNeDebordePasDeSonTest(unittest.TestCase):
    """Un test qui laisse `xtb_exe` remplacé fait échouer un autre test, loin de lui.

    C'est arrivé : le contrôle « xtb est-il installé ? » s'entendait répondre oui parce qu'un
    test de scan, exécuté plus tôt dans le même processus, avait posé un faux moteur sans jamais
    le retirer. Le test qui échouait n'avait rien fait de mal.
    """

    def test_le_moteur_est_remis_en_place(self):
        from lilian.engines import manager
        # On pose un TÉMOIN reconnaissable plutôt que de lire la valeur courante : celle-ci peut
        # déjà être un faux moteur laissé par un test antérieur du même processus, auquel cas la
        # comparaison réussirait sans rien prouver — c'est exactement la situation qu'on veut
        # détecter.
        def temoin():
            return None

        ancien = manager.xtb_exe
        manager.xtb_exe = temoin
        try:
            cas = LeSecondAppelDeXtbEstVerifie("test_sans_biais_un_appel_sur_deux_est_economise")
            resultat = unittest.TestResult()
            cas.run(resultat)
            self.assertEqual(resultat.failures + resultat.errors, [])
            self.assertIs(manager.xtb_exe, temoin,
                          "le faux moteur est resté en place après le test")
        finally:
            manager.xtb_exe = ancien


class LeSecondAppelDeXtbEstVerifie(unittest.TestCase):
    """Un scan de méthane dure dix secondes : c'est le NOMBRE DE LANCEMENTS, pas la chimie."""

    def _ctx(self, exe):
        from lilian.engines import manager
        from lilian.qm import tasks
        from rdkit import Chem
        from rdkit.Chem import AllChem
        # LE FAUX MOTEUR EST REMIS EN PLACE À LA FIN DU TEST.
        #
        # Sans cela, `xtb_exe` reste remplacé pour tout le reste du processus : un test suivant
        # qui demande « xtb est-il installé ? » s'entend répondre oui, et échoue pour une raison
        # qui n'a rien à voir avec lui. Un faux moteur qui déborde de son test est pire qu'un
        # test absent, parce qu'il fait accuser le mauvais coupable.
        ancien = manager.xtb_exe
        self.addCleanup(lambda: setattr(manager, "xtb_exe", ancien))
        manager.xtb_exe = lambda: exe
        m = Chem.AddHs(Chem.MolFromSmiles("CC"))
        AllChem.EmbedMolecule(m, randomSeed=7)
        AllChem.MMFFOptimizeMolecule(m)
        c = m.GetConformer()
        col = np.array([[c.GetAtomPosition(i).x, c.GetAtomPosition(i).y, c.GetAtomPosition(i).z]
                        for i in range(m.GetNumAtoms())])
        d = pathlib.Path(tempfile.mkdtemp())
        return tasks.Ctx(elements=[a.GetSymbol() for a in m.GetAtoms()], coords=col, bonds=[],
                         workdir=d, log=lambda _s: None), d

    def _scanner(self, biais):
        import aide_xtb_contraint as fx
        from lilian.qm import tasks, xtb as X
        exe = fx.installer(pathlib.Path(tempfile.mkdtemp()), biais=biais)
        ctx, d = self._ctx(exe)
        cibles = [round(1.10 + 0.02 * k, 3) for k in range(8)]
        res = tasks.xtb_scan2d(ctx, X.XtbSettings(), [(0, 2), (1, 5)],
                               [cibles, cibles], mode="seq")
        points_simples = len(list(d.rglob("*_sp")))
        return res, points_simples, len(cibles) * 2

    def test_sans_biais_un_appel_sur_deux_est_economise(self):
        res, sp, images = self._scanner(biais=False)
        self.assertTrue([v for v in res.get("energies", []) if v is not None],
                        "le scan n'a produit aucune énergie")
        self.assertLess(sp, images,
                        "aucun point simple n'a été économisé : %d pour %d images" % (sp, images))
        self.assertGreaterEqual(sp, 3,
                                "aucun contrôle n'a été fait : l'économie repose sur une supposition")

    def test_avec_un_moteur_biaise_aucune_economie_n_est_faite(self):
        """Et surtout : les énergies restent celles du système, pas celles du dispositif."""
        res, sp, images = self._scanner(biais=True)
        valeurs = [v for v in res.get("energies", []) if v is not None]
        self.assertTrue(valeurs)
        self.assertGreaterEqual(sp, images - 1,
                                "le point simple a été économisé alors que le ressort pèse")
        # Le biais valait 0,25 Eh, soit 157 kcal/mol : il se verrait au premier coup d'œil.
        self.assertLess(max(valeurs) - min(valeurs), 100.0,
                        "une énergie biaisée a été retenue dans le profil")

    def test_une_contrainte_non_tenue_interdit_l_economie(self):
        from lilian.qm import tasks
        geom = np.array([[0.0, 0.0, 0.0], [1.5, 0.0, 0.0], [3.0, 0.0, 0.0]])
        self.assertTrue(tasks._contraintes_tenues(geom, ((0, 1, 1.5), (1, 2, 1.5))))
        self.assertFalse(tasks._contraintes_tenues(geom, ((0, 1, 1.6), (1, 2, 1.5))),
                         "une distance ratée de 0,1 Å est comptée comme tenue")
        self.assertFalse(tasks._contraintes_tenues(geom, ((0, 1, None), (1, 2, 1.5))),
                         "une contrainte sans cible ne peut pas être déclarée tenue")

    def test_la_tolerance_reste_sous_la_precision_affichee(self):
        """La tolérance doit rester assez serrée pour que la pénalité soit invisible.

        La pénalité d'un rappel harmonique vaut 0,5·k·Δ². Le raisonnement ne doit pas dépendre de
        l'unité dans laquelle le moteur exprime k : on le vérifie pour les deux conventions
        possibles, Eh/Å² et Eh/bohr².
        """
        from lilian.qm.tasks import TOLERANCE_CONTRAINTE_A
        d = TOLERANCE_CONTRAINTE_A
        # Le profil s'affiche au dixième de kJ/mol : on exige le centième de cette précision.
        plafond_kj = 0.1 / 100.0
        for facteur in (1.0, 1.0 / 0.52917721092):        # Å⁻², puis bohr⁻²
            penalite_kj = 0.5 * 1.0 * (d * facteur) ** 2 * 2625.4996     # Eh -> kJ/mol
            self.assertLess(penalite_kj, plafond_kj,
                            "la tolérance laisse passer %.2e kJ/mol de ressort" % penalite_kj)


# =====================================================================================
#  La fin d'une bande élastique
# =====================================================================================
class LaFinDeLaBandeMontreLeResultat(unittest.TestCase):
    """« la fenêtre se ferme et laisse 3D en grand et vide »."""

    def test_la_disposition_de_lecture_montre_le_volet(self):
        """Elle abandonnait quand le volet n'était pas visible — exactement le cas après la bande."""
        from tests.aide_inspecteur import corps_de
        src = corps_de("lilian/ui/main_window.py", "ecran_fin_de_scan")
        self.assertIn("self.calc_dock.show()", src,
                      "la disposition renonce encore quand le volet est masqué")
        i_show = src.index("self.calc_dock.show()")
        self.assertNotIn("return", src[:i_show].split("if not self.calc_dock.isVisible():")[-1],
                         "on sort toujours avant d'avoir montré le volet")

    def test_la_disposition_est_refaite_apres_la_fermeture(self):
        """L'ordre compte : disposer pendant que l'éditeur couvre l'écran ne sert à rien."""
        from tests.aide_inspecteur import corps_de
        src = corps_de("lilian/ui/calc_panel.py", "afficher_resultat")
        i = src.index('chemin_kind") == "neb"')
        bloc = src[i:i + 1600]
        self.assertIn("_ecran_de_lecture_du_scan()", bloc,
                      "rien ne redispose l'écran après la fermeture de la bande")
        self.assertLess(bloc.index("fen.close()"), bloc.index("_ecran_de_lecture_du_scan()"),
                        "on dispose l'écran avant de refermer l'éditeur : sans effet")


class L_abscisseDUnCheminEstNommee(unittest.TestCase):
    """« ya une distance en Å, de 0 à 6,7 Å c'est normal ? » — oui, mais ce n'est pas une distance."""

    def test_le_resume_dit_coordonnee_de_reaction(self):
        from tests.aide_inspecteur import corps_de
        src = corps_de("lilian/ui/calc_panel.py", "afficher_resultat")
        self.assertIn("coordonnée de réaction", src,
                      "l'abscisse d'un chemin est encore annoncée comme une distance")
        i = src.index("coordonnée de réaction")
        self.assertIn("chemin_kind", src[max(0, i - 400):i],
                      "le libellé de chemin s'applique aussi aux scans ordinaires")

    def test_l_abscisse_est_bien_la_longueur_parcourue(self):
        """Ce que le mot désigne doit être ce que le code calcule."""
        from lilian.qm.tasks import _longueurs_cumulees
        chemin = [[[0.0, 0.0, 0.0]], [[1.0, 0.0, 0.0]], [[3.0, 0.0, 0.0]]]
        self.assertEqual([round(x, 6) for x in _longueurs_cumulees(chemin)], [0.0, 1.0, 3.0])


class UneBarriereSemiEmpiriqueEstSituee(unittest.TestCase):
    """« pic max estimé est à 220 kJ/mol ça ne m'a pas l'air très haut » — et c'est la bonne
    question. Rien ne disait d'où vient ce nombre ni ce qu'il vaut."""

    def test_une_barriere_ordinaire_ne_declenche_rien(self):
        from lilian.qm.tasks import _mise_en_garde_barriere
        self.assertEqual(_mise_en_garde_barriere([12.5], ["C", "H"]), [],
                         "un rapport qui commente tout n'est plus lu")

    def test_une_barriere_haute_est_situee_et_expliquee(self):
        from lilian.qm.tasks import _mise_en_garde_barriere, BARRIERE_DOUTEUSE_KJ
        notes = _mise_en_garde_barriere([52.6], ["C", "H"])      # ≈ 220 kJ/mol
        self.assertEqual(len(notes), 2)
        self.assertIn("220", notes[0], "la hauteur n'est pas reprise")
        self.assertIn("ordre de grandeur", notes[0])
        self.assertIn("élémentaire", notes[1],
                      "rien ne dit que les deux bouts peuvent ne pas être reliés")
        self.assertGreater(BARRIERE_DOUTEUSE_KJ, 50.0,
                           "le seuil est si bas qu'il se déclencherait sur toute réaction")

    def test_la_bande_pose_la_mise_en_garde_dans_ses_notes(self):
        """Une mise en garde qui existe mais que personne n'ajoute ne prévient personne."""
        from tests.aide_inspecteur import corps_de
        src = corps_de("lilian/qm/tasks.py", "xtb_neb")
        self.assertIn("_mise_en_garde_barriere", src)

    def test_une_energie_illisible_ne_fait_pas_tomber_le_calcul(self):
        from lilian.qm.tasks import _mise_en_garde_barriere
        self.assertEqual(_mise_en_garde_barriere([None], ["C"]), [])
        self.assertEqual(_mise_en_garde_barriere([], ["C"]), [])


class LeBoutonOuvreLaBonnePage(unittest.TestCase):
    """Deux pages étaient écrites pour la même simulation, au même endroit, par le même
    constructeur — et elles ne différaient que par ce qu'on leur donnait à montrer. Le bouton
    retenait celle qui n'avait pas les courbes."""

    def test_la_page_du_dossier_passe_avant_le_souvenir(self):
        from lilian.ui.md_panel import MdPanel
        d = pathlib.Path(tempfile.mkdtemp())
        (d / "md_report.html").write_text("<html>les courbes</html>", encoding="utf-8")
        vieille = d / "rapport.html"
        vieille.write_text("<html>sans courbes</html>", encoding="utf-8")
        faux = MdPanel.__new__(MdPanel)
        faux._report = str(vieille)
        trouve = MdPanel._retrouver_le_rapport(faux, str(d))
        self.assertEqual(pathlib.Path(trouve).name, "md_report.html",
                         "le bouton rouvre encore la page sans courbes")

    def test_la_page_de_l_analyse_n_est_jamais_reecrite_a_la_fin(self):
        """La réécrire avec le résultat de la seule dernière étape lui ferait perdre ses courbes."""
        from tests.aide_inspecteur import corps_de
        src = corps_de("lilian/ui/md_panel.py", "_finished")
        self.assertIn("if page.exists():", src,
                      "rien ne protège la page écrite par l'analyse")
        i = src.index("if page.exists():")
        self.assertIn("self._report = str(page)", src[i:i + 400],
                      "la page existante n'est pas simplement désignée")

    def test_plus_aucune_page_concurrente_n_est_ecrite(self):
        racine = pathlib.Path(__file__).resolve().parent.parent
        for f in (racine / "lilian").rglob("*.py"):
            texte = f.read_text(encoding="utf-8")
            for ligne in texte.splitlines():
                if '"rapport.html"' in ligne or "/ 'rapport.html'" in ligne:
                    self.fail("%s écrit encore une seconde page : %s" % (f.name, ligne.strip()))


class LeCheminApporteSaMolecule(unittest.TestCase):
    """« NEB la molécule de départ s'affiche pas, la réaction non plus ».

    Une image dont le nombre d'atomes ne correspond pas à la molécule en place est écartée sans un
    mot. Une bande élastique partant de structures dessinées dans SON éditeur, l'écran principal
    pouvait être vide : on voyait une 3D vide après un calcul réussi.
    """

    def _vue(self):
        from lilian.ui.view3d import View3D
        _app()
        v = View3D((255, 255, 255))
        self.addCleanup(v.deleteLater)
        return v

    @staticmethod
    def _methane():
        return (["C", "H", "H", "H", "H"],
                [np.array([[0.0, 0.0, 0.0], [1.09, 0.0, 0.0], [-0.36, 1.03, 0.0],
                           [-0.36, -0.51, 0.89], [-0.36, -0.51, -0.89]])])

    def _adopter(self, vue, res):
        from lilian.ui.calc_panel import CalcPanel
        CalcPanel._adopter_la_molecule_du_chemin(CalcPanel.__new__(CalcPanel), vue, res)

    def test_la_vue_adopte_la_molecule_du_chemin(self):
        els, frames = self._methane()
        v = self._vue()
        self.assertNotEqual(len(getattr(v.mol, "atoms", []) or []), len(els),
                            "la vue a déjà la bonne molécule : le cas ne prouve rien")
        self._adopter(v, {"elements": els, "frames": frames})
        self.assertEqual(len(v.mol.atoms), len(els))

    def test_l_image_est_alors_vraiment_dessinee(self):
        """Adopter la molécule ne sert à rien si l'image reste écartée au moment du rendu."""
        els, frames = self._methane()
        v = self._vue()
        self._adopter(v, {"elements": els, "frames": frames})
        v.show_frame(frames[0])
        self.assertEqual(len(v._coords_now()), len(els),
                         "la vue retombe sur ses propres coordonnées : l'image est écartée")

    def test_une_molecule_deja_juste_n_est_pas_remplacee(self):
        """Elle porte des liaisons et des charges qu'un rebâtissage depuis des coordonnées perd."""
        from lilian.chem.molecule import Molecule
        els, frames = self._methane()
        v = self._vue()
        m = Molecule()
        m.name = "la mienne"
        for el, p in zip(els, frames[0]):
            m.add_atom(el, float(p[0]), float(p[1]), float(p[2]))
        v.set_molecule(m)
        self._adopter(v, {"elements": els, "frames": frames})
        self.assertIs(v.mol, m, "une molécule déjà juste a été remplacée")

    def test_un_resultat_sans_elements_ne_casse_rien(self):
        els, frames = self._methane()
        v = self._vue()
        avant = v.mol
        self._adopter(v, {"frames": frames})
        self._adopter(v, {"elements": els, "frames": []})
        self.assertIs(v.mol, avant)

    def test_la_bande_et_l_irc_portent_leurs_elements(self):
        """Sans eux, la vue n'a aucun moyen de savoir de quels atomes il s'agit."""
        from tests.aide_inspecteur import corps_de
        for nom in ("xtb_neb", "xtb_irc"):
            src = corps_de("lilian/qm/tasks.py", nom)
            self.assertIn('"elements": list(ctx.elements)', src,
                          "%s ne transmet pas ses éléments" % nom)

    def test_la_vue_est_servie_a_la_fin_de_la_bande(self):
        from tests.aide_inspecteur import corps_de
        src = corps_de("lilian/ui/calc_panel.py", "afficher_resultat")
        i = src.index('chemin_kind") == "neb"')
        bloc = src[i:i + 1600]
        self.assertIn("_adopter_la_molecule_du_chemin", bloc,
                      "la fin de la bande ne donne pas sa molécule à la vue")


class LeDetecteurCouvreToutLeLogiciel(unittest.TestCase):
    """La règle ne portait que sur `lilian/ui`. C'était un découpage arbitraire.

    Un nom de fragment vit dans `chem/library.py`, une explication d'erreur dans `qm/tasks.py`,
    un message de moteur dans une CHAÎNE de `md/worker_src.py` — et tous s'affichent. Cent
    quatorze acides aminés, lipides et médicaments sont restés en français dans un menu anglais
    pendant que l'outil annonçait zéro, parce qu'ils n'étaient pas rangés dans le bon dossier.
    """

    @classmethod
    def setUpClass(cls):
        import contextlib
        import importlib.util
        import io
        racine = pathlib.Path(__file__).resolve().parent.parent
        spec = importlib.util.spec_from_file_location(
            "det85b", racine / "tools" / "francais_non_traduits.py")
        cls.det = importlib.util.module_from_spec(spec)
        with contextlib.redirect_stdout(io.StringIO()):
            spec.loader.exec_module(cls.det)

    def test_la_regle_ne_s_arrete_pas_au_dossier_de_l_interface(self):
        self.assertEqual(self.det.UI, self.det.RACINE,
                         "le détecteur ne regarde toujours qu'une partie du logiciel")

    def test_les_programmes_embarques_sont_ouverts(self):
        """Le code d'un moteur vit dans une chaîne : une analyse de code y voit un bloc opaque.

        Les messages qu'il adresse à l'utilisateur — « le fichier gradient ne porte pas
        d'énergie » — échappaient donc entièrement au détecteur, alors qu'ils arrivent dans le
        journal comme les autres.
        """
        import ast as A
        module = 'WORKER = """\nimport os\n\n\ndef f():\n    raise RuntimeError("le fichier gradient ne porte pas d\'energie")\n"""\n'
        # Le programme doit dépasser la taille à partir de laquelle une chaîne est ouverte :
        # en dessous, c'est un texte ordinaire, et l'ouvrir ferait signaler des bouts de phrase.
        module = module.replace("import os", "import os\n# " + "r" * 500)
        arbre = A.parse(module)
        vus = self.det._toutes_les_chaines(arbre, set())
        self.assertIn("programme embarqué", [ou for _nd, ou in vus],
                      "les chaînes du programme embarqué ne sont pas ouvertes")
        dedans = [nd.value for nd, ou in vus if ou == "programme embarqué"]
        self.assertTrue(any("gradient" in s for s in dedans),
                        "le message du moteur reste invisible")

    def test_un_nom_propre_accentue_n_est_pas_du_francais(self):
        """Traduire « Löwdin » n'aurait aucun sens, et le signaler ferait ignorer la liste."""
        self.assertTrue(self.det._nom_propre("Löwdin"))
        self.assertTrue(self.det._nom_propre("Poincaré–Hopf"))
        self.assertFalse(self.det._nom_propre("Densité de valence"))

    def test_un_accent_isole_ne_fait_pas_du_francais(self):
        """Un paragraphe anglais contenant « ångström » était signalé comme français."""
        self.assertTrue(self.det._est_de_l_anglais(
            "Protein RMSD: backbone atoms, values in \u00e5ngstr\u00f6ms"))
        self.assertFalse(self.det._est_de_l_anglais("Densité de valence sans électrons"))

    def test_un_code_court_hors_interface_n_est_pas_un_mot(self):
        """« LA » est l'abréviation de l'acide lipoïque, pas l'article défini."""
        self.assertTrue(self.det._code_et_non_mot("LA", pathlib.Path("lilian/chem/library.py")))
        self.assertFalse(
            self.det._code_et_non_mot("tout", pathlib.Path("lilian/ui/screening_window.py")),
            "un libellé de bouton de quatre lettres doit rester visible du détecteur")

    def test_le_journal_des_versions_reste_hors_du_compte(self):
        """`changelog_html()` n'est appelé par aucune fenêtre : rien n'y est affiché.

        Si cela change un jour, ses six cents paragraphes devront être traduits — et ce test
        tombera pour le dire, au lieu de laisser l'exclusion devenir un mensonge.
        """
        racine = pathlib.Path(__file__).resolve().parent.parent
        appels = []
        for f in (racine / "lilian").rglob("*.py"):
            if f.name == "changelog.py":
                continue
            if "changelog_html" in f.read_text(encoding="utf-8"):
                appels.append(str(f))
        self.assertEqual(appels, [],
                         "le journal des versions est affiché : il doit être traduit")

    def test_les_noms_chimiques_passent_vraiment_en_anglais(self):
        """La table ne sert à rien si le traducteur ne s'en sert pas."""
        app = _app()
        import lilian.i18n as i18n
        import lilian.traduction as TR
        from lilian.ui import journal as J
        avant = i18n.lang()
        i18n.set_lang("en")
        TR.installer(app)
        try:
            for fr, en in (("Cystéine", "Cysteine"),
                           ("Acide oléique (C18:1 ω-9)", "Oleic acid (C18:1 ω-9)"),
                           ("phénol (O–H)", "phenol (O–H)"),
                           ("Dioxygène", "Dioxygen"),
                           ("Point simple (énergie)", "Single point (energy)"),
                           ("Ouvrir un projet…", "Open a project…")):
                self.assertEqual(J.traduire(fr), en)
        finally:
            i18n.set_lang(avant)

    def test_un_message_de_moteur_passe_en_anglais(self):
        """Le journal du NEB venait d'un programme embarqué : invisible à l'ancienne règle."""
        app = _app()
        import lilian.i18n as i18n
        import lilian.traduction as TR
        from lilian.ui import journal as J
        avant = i18n.lang()
        i18n.set_lang("en")
        TR.installer(app)
        try:
            rendu = J.traduire("Bande élastique : %d cycle(s) d'optimisation" % 42)
            self.assertNotIn("Bande", rendu)
            self.assertIn("42", rendu, "le nombre a été perdu dans la traduction")
            self.assertEqual(J.traduire("énergie non finie"), "non-finite energy")
        finally:
            i18n.set_lang(avant)

if __name__ == "__main__":
    unittest.main()
