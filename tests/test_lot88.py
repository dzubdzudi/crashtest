# -*- coding: utf-8 -*-
"""Lot 88 — un projet rouvert ailleurs, et le français qui restait dans les messages d'erreur.

Deux défauts de la même espèce : quelque chose qui a l'air complet et ne l'est pas. Un docking
rouvert affichait ses poses et ses scores sans une seule interaction, parce que les chemins
écrits dans le résultat désignaient la machine d'origine. Et cent cinq phrases d'interface
étaient traduites dans les tables sans que personne n'appelle jamais le traducteur.
"""
import json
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


def _en():
    import lilian.i18n as i18n
    import lilian.traduction as TR
    avant = i18n.lang()
    i18n.set_lang("en")
    TR.installer(_app())
    return avant


def _detecteur(test):
    import contextlib
    import importlib.util
    import io
    import lilian.i18n as i18n
    avant = i18n.lang()
    test.addCleanup(lambda: i18n.set_lang(avant))
    racine = pathlib.Path(__file__).resolve().parent.parent
    spec = importlib.util.spec_from_file_location(
        "detecteur_lot88", racine / "tools" / "francais_non_traduits.py")
    det = importlib.util.module_from_spec(spec)
    with contextlib.redirect_stdout(io.StringIO()):
        spec.loader.exec_module(det)
    return det


# =====================================================================================
#  Un projet qui change de machine
# =====================================================================================
class LesCheminsSuiventLeDossier(unittest.TestCase):
    """`result.json` garde des chemins ABSOLUS : « C:/Users/…/dock_17/receptor_fixed.pdb ».

    Ils sont justes là où le calcul a tourné et faux partout ailleurs — un `.lilian` envoyé à
    quelqu'un, des fichiers ré-extraits dans un dossier temporaire, un dossier déplacé. Le
    résultat se rouvrait quand même : les scores et les poses sont DANS le fichier. Mais tout ce
    qui demandait un fichier échouait sans rien dire — la protéine ne se chargeait pas, et
    l'analyse des interactions, qui relit le récepteur, ne rendait rien.
    """

    def setUp(self):
        self.d = pathlib.Path(tempfile.mkdtemp())
        (self.d / "receptor_fixed.pdb").write_text("ATOM\n", encoding="utf-8")
        (self.d / "poses.sdf").write_text("$$$$\n", encoding="utf-8")

    def _resultat(self):
        return {"ok": True, "dir": "C:/ailleurs/dock_17",
                "targets": [{"target": "1ABC",
                             "receptor": "C:/ailleurs/dock_17/receptor_fixed.pdb",
                             "poses_sdf": "/autre/machine/dock_17/poses.sdf",
                             "score": -8.4}]}

    def test_le_recepteur_est_retrouve(self):
        from lilian.ui.relire import recoller_les_chemins
        res = self._resultat()
        recoller_les_chemins(res, self.d)
        t = res["targets"][0]
        self.assertTrue(pathlib.Path(t["receptor"]).exists(), t["receptor"])
        self.assertTrue(pathlib.Path(t["poses_sdf"]).exists(), t["poses_sdf"])

    def test_les_valeurs_qui_ne_sont_pas_des_chemins_ne_bougent_pas(self):
        from lilian.ui.relire import recoller_les_chemins
        res = self._resultat()
        recoller_les_chemins(res, self.d)
        self.assertEqual(res["targets"][0]["score"], -8.4)
        self.assertEqual(res["targets"][0]["target"], "1ABC")

    def test_un_chemin_encore_valable_est_laisse_tel_quel(self):
        """Recoller un chemin qui marche serait au mieux inutile, au pire une façon de désigner
        le mauvais fichier quand deux dossiers portent le même nom."""
        from lilian.ui.relire import recoller_les_chemins
        vrai = str(self.d / "poses.sdf")
        res = {"f": vrai}
        self.assertEqual(recoller_les_chemins(res, self.d), 0)
        self.assertEqual(res["f"], vrai)

    def test_un_fichier_reellement_absent_le_reste(self):
        """Il ne s'agit pas de faire croire qu'on a retrouvé ce qui n'existe plus."""
        from lilian.ui.relire import recoller_les_chemins
        res = {"f": "/nulle/part/manquant.sdf"}
        recoller_les_chemins(res, self.d)
        self.assertEqual(res["f"], "/nulle/part/manquant.sdf")

    def test_le_recollage_descend_dans_les_listes_et_les_dictionnaires(self):
        from lilian.ui.relire import recoller_les_chemins
        res = {"a": [{"b": [{"c": "/ailleurs/poses.sdf"}]}]}
        self.assertEqual(recoller_les_chemins(res, self.d), 1)
        self.assertTrue(pathlib.Path(res["a"][0]["b"][0]["c"]).exists())

    def test_la_relecture_d_un_resultat_recolle_toute_seule(self):
        """Le bout à bout : un result.json écrit ailleurs, relu ici."""
        from lilian.ui.relire import lire_resultat
        (self.d / "result.json").write_text(json.dumps(self._resultat()), encoding="utf-8")
        res, pourquoi = lire_resultat({"folder": str(self.d)})
        self.assertIsNotNone(res, pourquoi)
        self.assertTrue(pathlib.Path(res["targets"][0]["receptor"]).exists(),
                        "la protéine reste introuvable après réouverture")

    def test_un_dossier_absent_ne_fait_pas_tomber_le_recollage(self):
        from lilian.ui.relire import recoller_les_chemins
        self.assertEqual(recoller_les_chemins({"f": "/x/y.pdb"}, self.d / "pas_la"), 0)


class UnRecepteurIntrouvableSeDit(unittest.TestCase):
    """Le tableau des poses s'affichait complet pendant que la vue en ruban restait vide."""

    def test_le_journal_nomme_le_fichier_manquant(self):
        from tests.aide_inspecteur import corps_de
        src = corps_de("lilian/ui/dock_panel.py", "_cartoon_pose")
        self.assertIn("protéine introuvable", src,
                      "une protéine manquante ne produit toujours aucun message")
        self.assertIn("_tr(", src)


# =====================================================================================
#  Les messages d'erreur
# =====================================================================================
class LeTexteDesExceptionsEstTraduit(unittest.TestCase):
    """« aucun ligand co-cristallisé trouvé pour le redocking » s'affichait tel quel.

    Le gabarit qui l'accueille était traduit, son contenu non : la phrase finissait à moitié dans
    chaque langue. La traduction du message EXISTAIT déjà dans les tables — personne ne l'appelait.
    """

    def test_le_message_du_redocking_passe_en_anglais(self):
        avant = _en()
        try:
            from lilian.traduction import tr_erreur
            self.assertEqual(
                tr_erreur(RuntimeError("aucun ligand co-cristallisé trouvé pour le redocking")),
                "no co-crystallised ligand found for the redocking")
        finally:
            import lilian.i18n as i18n
            i18n.set_lang(avant)

    def test_un_message_inconnu_traverse_intact(self):
        """Un chemin de fichier, un code de retour, un nom de molécule ne doivent rien risquer."""
        avant = _en()
        try:
            from lilian.traduction import tr_erreur
            self.assertEqual(tr_erreur(OSError("C:/tmp/zz_42.pdbqt")), "C:/tmp/zz_42.pdbqt")
        finally:
            import lilian.i18n as i18n
            i18n.set_lang(avant)

    def test_tous_les_messages_leves_ont_une_traduction(self):
        import ast
        import re
        avant = _en()
        try:
            from lilian.traduction import tr_riche
            accent = re.compile(r"[àâäéèêëîïôöùûüç]", re.I)
            mots = re.compile(r"\b(aucun|aucune|le|la|les|des|une|un|du|et|ou|sur|dans|avec|"
                              r"pour|sans|pas|trouvé|illisible|introuvable|non|doit|faut|"
                              r"manque|vide|déjà)\b", re.I)
            racine = pathlib.Path(__file__).resolve().parent.parent / "lilian"
            manquants = []
            for f in sorted(racine.rglob("*.py")):
                if "traduction" in f.name or f.name == "changelog.py":
                    continue
                try:
                    arbre = ast.parse(f.read_text(encoding="utf-8"))
                except SyntaxError:
                    continue
                for nd in ast.walk(arbre):
                    if not isinstance(nd, ast.Raise) or nd.exc is None:
                        continue
                    for sub in ast.walk(nd.exc):
                        if isinstance(sub, ast.Constant) and isinstance(sub.value, str):
                            s = sub.value.strip()
                            if len(s) >= 6 and (accent.search(s) or mots.search(s)) \
                                    and tr_riche(s) == s:
                                manquants.append("%s:%d %s" % (f.name, nd.lineno, s[:50]))
                            break
            self.assertEqual(manquants, [],
                             "messages levés sans traduction :\n  " + "\n  ".join(manquants))
        finally:
            import lilian.i18n as i18n
            i18n.set_lang(avant)


class UnGabaritEstTraduitAvantDEtreRempli(unittest.TestCase):
    """NEUVIÈME FAMILLE, et la plus étendue : 105 sites.

    `"La carte n'a pas pu être écrite :\\n%s" % e` file droit dans une boîte de dialogue. Le texte
    REMPLI est différent à chaque appel : il ne figure dans aucun dictionnaire et le traducteur
    qui parcourt les widgets ne le reconnaît pas. Le piège est que la traduction existe — le
    gabarit, lui, est bien dans une table — si bien que le contrôle se déclarait satisfait
    pendant que la phrase s'affichait en français.
    """

    def test_la_regle_voit_un_gabarit_non_enrobe(self):
        import ast
        det = _detecteur(self)
        mauvais = ast.parse('x = "La carte n\'a pas pu être écrite : %s" % e')
        self.assertEqual(len(det.gabarits_non_enrobes("lilian/ui/essai.py", mauvais)), 1)

    def test_un_gabarit_enrobe_passe(self):
        import ast
        det = _detecteur(self)
        bon = ast.parse('x = _tr("La carte n\'a pas pu être écrite : %s") % e')
        self.assertEqual(det.gabarits_non_enrobes("lilian/ui/essai.py", bon), [])

    def test_la_regle_ne_regarde_que_l_interface(self):
        """Un moteur qui compose une ligne de journal n'a pas à appeler `_tr` : ses lignes sont
        traduites à l'ARRIVÉE, par le panneau qui les affiche."""
        import ast
        det = _detecteur(self)
        moteur = ast.parse('x = "calcul terminé sur %d images" % n')
        self.assertEqual(det.gabarits_non_enrobes("lilian/qm/tasks.py", moteur), [])

    def test_le_paquet_entier_est_propre(self):
        import ast
        det = _detecteur(self)
        racine = pathlib.Path(__file__).resolve().parent.parent / "lilian" / "ui"
        reste = []
        for f in sorted(racine.rglob("*.py")):
            if "traduction" in f.name or det._jumeau_anglais(f):
                continue
            try:
                arbre = ast.parse(f.read_text(encoding="utf-8"))
            except SyntaxError:
                continue
            reste += det.gabarits_non_enrobes(f, arbre)
        self.assertEqual(reste, [], "gabarits non enrobés :\n  " +
                         "\n  ".join("%s:%d %s" % r for r in reste))


class AucunEnrobageEnDouble(unittest.TestCase):
    """`_tr(_tr("…") % x)` donne le bon résultat et ne veut rien dire : l'appel du dehors reçoit
    un texte déjà rempli, qu'aucune table ne peut contenir. Il brouille la lecture et laisse
    croire qu'il fait quelque chose."""

    def test_le_paquet_n_en_contient_aucun(self):
        racine = pathlib.Path(__file__).resolve().parent.parent / "lilian"
        fautifs = [str(f.relative_to(racine.parent)) for f in racine.rglob("*.py")
                   if "_tr(_tr(" in f.read_text(encoding="utf-8")]
        self.assertEqual(fautifs, [])


class LesLibellesDInteractionSontTraduits(unittest.TestCase):
    """Ils viennent d'un dictionnaire d'un AUTRE module : au point où ils sont dessinés, ce n'est
    pas un texte littéral mais `LABELS.get(kind)`. Aucune règle ne pouvait les voir, et
    « Contact hydrophobe » restait en français dans la légende d'un diagramme anglais."""

    def test_chaque_libelle_a_son_anglais(self):
        avant = _en()
        try:
            from lilian.dock.interactions import LABELS
            from lilian.traduction import tr_texte
            restes = [v for v in LABELS.values() if tr_texte(v) == v and v != LABELS["vdw"]]
            self.assertEqual(restes, [], "libellés sans traduction : %s" % restes)
        finally:
            import lilian.i18n as i18n
            i18n.set_lang(avant)

    def test_la_legende_traduit_a_l_emploi(self):
        from tests.aide_inspecteur import corps_de
        src = corps_de("lilian/ui/interactions_view.py", "draw")
        self.assertIn("_tr(LABELS.get(kind, kind))", src,
                      "la légende peint le libellé français tel qu'il sort du dictionnaire")


if __name__ == "__main__":
    unittest.main()


# =====================================================================================
#  Le dessin qui contredit son étiquette
# =====================================================================================
class LeDessin2DDitLaMemeChoseQueLa3D(unittest.TestCase):
    """« la queue du CAT est dessinée Z en 3D et E en 2D ».

    `Compute2DCoords` efface le conformère et redessine la molécule. La configuration d'une
    double liaison n'était inscrite NULLE PART sur les liaisons — elle n'existait que dans les
    coordonnées qu'on venait d'effacer — alors le dessinateur plaçait les substituants comme il
    place tout le reste : en zigzag, c'est-à-dire TRANS. Une double liaison cis se retrouvait
    donc dessinée trans, à côté d'une étiquette « (Z) » calculée, elle, sur la 3D intacte.

    Le défaut n'est pas dans le calcul de la configuration — il était juste des deux côtés — mais
    dans le dessin, qui en perdait la mémoire en chemin.
    """

    @staticmethod
    def _butene(cis):
        from lilian.chem.molecule import Bond, Molecule
        m = Molecule()
        m.add_atom("C", -0.67, 0.00, 0.0)
        m.add_atom("C", 0.67, 0.00, 0.0)
        m.add_atom("C", -1.45, 1.20, 0.0)
        m.add_atom("C", 1.45, 1.20 if cis else -1.20, 0.0)
        m.add_atom("H", -1.20, -0.95, 0.0)
        m.add_atom("H", 1.20, -0.95 if cis else 0.95, 0.0)
        m.bonds = [Bond(0, 1, 2), Bond(0, 2, 1), Bond(1, 3, 1), Bond(0, 4, 1), Bond(1, 5, 1)]
        return m

    @staticmethod
    def _cote_du_dessin(m, i, j, a, b):
        """Les substituants `a` et `b` sont-ils du même côté de l'axe i=j, DANS LE DESSIN 2D ?"""
        import numpy as np
        P = np.array([[at.u, at.v] for at in m.atoms])
        axe = P[j] - P[i]
        axe = axe / (np.linalg.norm(axe) or 1.0)
        n = np.array([-axe[1], axe[0]])
        return "Z" if float(np.dot(P[a] - P[i], n)) * float(np.dot(P[b] - P[j], n)) > 0 else "E"

    def _accord(self, cis):
        from lilian.chem import rdkit_bridge as rb
        if not rb.HAS_RDKIT:
            self.skipTest("RDKit absent")
        m = self._butene(cis)
        etiquettes = list(rb.stereo_labels(m)[1].values())
        self.assertTrue(rb.layout_2d(m), "la mise à plat a échoué")
        return etiquettes, self._cote_du_dessin(m, 0, 1, 2, 3)

    def test_une_double_liaison_cis_est_dessinee_cis(self):
        etiquettes, dessin = self._accord(True)
        self.assertEqual(etiquettes, ["Z"])
        self.assertEqual(dessin, "Z", "le dessin montre trans ce que l'étiquette appelle Z")

    def test_une_double_liaison_trans_reste_trans(self):
        """Le correctif ne doit pas se contenter de tout dessiner cis."""
        etiquettes, dessin = self._accord(False)
        self.assertEqual(etiquettes, ["E"])
        self.assertEqual(dessin, "E")

    def test_le_cas_signale_une_double_liaison_en_bout_de_chaine(self):
        """Le signalement portait sur la queue d'une longue molécule, pas sur un butène."""
        import numpy as np
        from lilian.chem import rdkit_bridge as rb
        from lilian.chem.molecule import Bond, Molecule
        if not rb.HAS_RDKIT:
            self.skipTest("RDKit absent")
        m = Molecule()
        for k in range(10):
            m.add_atom("C", 1.26 * k, 0.4 * ((-1) ** k), 0.0)
        m.atoms[7].y = m.atoms[8].y = 0.0
        m.atoms[6].y = m.atoms[9].y = 1.1               # les deux voisins du même côté : cis
        m.bonds = [Bond(k, k + 1, 2 if k == 7 else 1) for k in range(9)]
        etiquettes = list(rb.stereo_labels(m)[1].values())
        self.assertEqual(etiquettes, ["Z"], "la 3D elle-même n'est pas cis dans ce cas d'épreuve")
        self.assertTrue(rb.layout_2d(m))
        self.assertEqual(self._cote_du_dessin(m, 7, 8, 6, 9), "Z")

    def test_une_molecule_sans_3d_se_dessine_quand_meme(self):
        """Une molécule dessinée à plat n'a aucune 3D : lire une configuration dans des
        coordonnées toutes nulles ne doit rien casser."""
        from lilian.chem import rdkit_bridge as rb
        from lilian.chem.molecule import Bond, Molecule
        if not rb.HAS_RDKIT:
            self.skipTest("RDKit absent")
        m = Molecule()
        for _ in range(6):
            m.add_atom("C", 0.0, 0.0, 0.0)
        m.bonds = [Bond(0, 1, 2), Bond(0, 2, 1), Bond(1, 3, 1), Bond(2, 4, 1), Bond(3, 5, 1)]
        self.assertTrue(rb.layout_2d(m), "la mise à plat échoue sur une molécule sans 3D")
        places = {(round(a.u, 3), round(a.v, 3)) for a in m.atoms}
        self.assertGreater(len(places), 3, "les atomes se superposent tous")
