"""Lot 94 — la table oubliée, l'ordre de liaison, la stéréo, la RMN, le chat.

Le test le plus important de ce fichier est le premier, et il ne porte sur aucune
fonctionnalité : il vérifie qu'aucune table de traduction n'est ORPHELINE. Deux l'étaient —
112 traductions écrites, relues, justes, et jamais chargées. C'est la pire espèce de bogue :
on cherche la chaîne, on la trouve au dictionnaire, on conclut que le problème est ailleurs,
et on recommence la fois suivante. « CAT ajouté au dessin. » a resurgi trois fois pour cette
raison.
"""
import os
import sys
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE))


def _appli():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


class AucuneTableDeTraductionN_estOrpheline(unittest.TestCase):
    """Une traduction écrite mais non chargée est pire qu'une traduction absente."""

    def test_chaque_dictionnaire_est_joignable_par_le_traducteur(self):
        import ast

        import lilian.i18n as i18n
        from lilian.traduction import tr_riche, tr_texte
        depart = i18n.lang()
        try:
            i18n.set_lang("en")
            perdues = []
            for f in sorted((RACINE / "lilian").glob("traduction*.py")):
                arbre = ast.parse(f.read_text(encoding="utf-8"))
                for n in arbre.body:
                    cibles = (n.targets if isinstance(n, ast.Assign)
                              else [n.target] if isinstance(n, ast.AnnAssign) else [])
                    for c in cibles:
                        if not (isinstance(c, ast.Name) and isinstance(n.value, ast.Dict)):
                            continue
                        # Les tables de traduction portent un nom en CAPITALES sans tiret bas
                        # initial. Les dictionnaires privés du module (`_CAPTURE`, qui sert au
                        # repérage des gabarits) n'en sont pas et n'ont rien à faire ici.
                        if c.id.startswith("_") or not c.id.isupper():
                            continue
                        # On interroge le TRADUCTEUR avec une entrée dont la traduction DIFFÈRE
                        # de l'original. Prendre la première venue ne marche pas : beaucoup de
                        # libellés s'écrivent pareil dans les deux langues (« Docking — options »),
                        # et le traducteur rend alors la même chaîne qu'une table morte — on
                        # accuserait une table parfaitement branchée.
                        temoin = None
                        for k, v in zip(n.value.keys, n.value.values):
                            if (isinstance(k, ast.Constant) and isinstance(k.value, str)
                                    and isinstance(v, ast.Constant) and isinstance(v.value, str)
                                    and v.value != k.value):
                                temoin = k.value
                                break
                        # LES DEUX TRADUCTEURS COMPTENT. `tr_texte` fait une correspondance
                        # EXACTE sur les tables de `TOUS` ; `tr_riche` remplace des FRAGMENTS
                        # à partir du dictionnaire `MORCEAUX`. Une table peut légitimement
                        # n'être joignable que par le second — c'est le cas des tables
                        # `MORCEAUX_*`. Ce qui serait fautif, c'est qu'elle ne soit joignable
                        # par AUCUN des deux : là, elle est écrite pour rien.
                        if (temoin is not None and tr_texte(temoin) == temoin
                                and tr_riche(temoin) == temoin):
                            perdues.append("%s.%s (« %s »)" % (f.name, c.id, temoin[:48]))
            self.assertEqual(perdues, [], "tables non chargées :\n  " + "\n  ".join(perdues))
        finally:
            i18n.set_lang(depart)

    def test_le_message_du_chat_2D_est_traduit(self):
        """Le symptôme qui a révélé les tables orphelines."""
        import lilian.i18n as i18n
        from lilian.traduction import tr_texte
        depart = i18n.lang()
        try:
            i18n.set_lang("en")
            self.assertEqual(tr_texte("CAT ajouté au dessin."), "CAT added to the drawing.")
        finally:
            i18n.set_lang(depart)


class L_ordreDeLiaisonSuitLaLongueur(unittest.TestCase):
    """« pourquoi pas 1,25 et 1,43 Å ? entre c'est alcène, en dessous alcyne, au-dessus alcane »"""

    @classmethod
    def setUpClass(cls):
        cls.app = _appli()
        from lilian.ui.view3d import View3D
        cls.V = View3D

    def test_les_seuils_sont_ceux_demandes(self):
        for d, attendu in ((1.16, 3), (1.20, 3), (1.24, 3),
                           (1.26, 2), (1.34, 2), (1.39, 2), (1.42, 2),
                           (1.44, 1), (1.45, 1), (1.54, 1)):
            self.assertEqual(self.V._ordre_par_longueur(d, 1.52), attendu,
                             "C–C à %.2f Å" % d)

    def test_les_deux_cas_signales(self):
        """« j'ai des 1,45 affichés comme des doubles alors que c'est simple, et un 1,34 affiché
        comme simple alors qu'elle devrait être double »."""
        self.assertEqual(self.V._ordre_par_longueur(1.45, 1.52), 1)
        self.assertEqual(self.V._ordre_par_longueur(1.34, 1.52), 2)

    def test_une_liaison_immobile_est_relue_quand_meme(self):
        """Le verrou « on ne change que ce qui a bougé » est retiré : c'est lui qui affichait un
        ordre démentant la longueur inscrite juste à côté."""
        import numpy as np
        from lilian.chem.molecule import Bond
        V = self.V
        b = Bond(0, 1, 2)                                   # déclarée DOUBLE au départ
        ref = np.array([[0.0, 0, 0], [1.45, 0, 0]])         # et elle n'a pas bougé
        xyz = ref.copy()
        vu = V._ordre_vu(V, b, 1.45, [0.76, 0.76], ref, xyz)
        self.assertEqual(vu, 1, "à 1,45 Å on doit lire une simple, immobile ou non")

    def test_un_cycle_aromatique_reste_aromatique(self):
        """La seule exemption qui demeure, et elle tient à la chimie, pas à la prudence."""
        import numpy as np
        from lilian.chem.molecule import Bond
        V = self.V
        b = Bond(0, 1, V.AROMATIQUE)
        ref = np.array([[0.0, 0, 0], [1.39, 0, 0]])
        self.assertEqual(V._ordre_vu(V, b, 1.39, [0.76, 0.76], ref, ref.copy()), V.AROMATIQUE)


class LaStereoDesDoublesLiaisonsSurvitAuPlongement3D(unittest.TestCase):
    """« l'insaturation finale de la queue c'est toujours marqué Z alors que c'est E en 3D »"""

    @classmethod
    def setUpClass(cls):
        cls.app = _appli()

    def test_la_queue_du_chat_est_trans_partout(self):
        """Le SMILES l'écrit trans, le dessin 2D la trace trans — la 3D la retournait.

        Le plongement ne lisait que la chiralité tétraédrique des coins et hachures, jamais la
        géométrie des doubles liaisons : ETKDG était donc libre de choisir, et il se trompait sur
        la dernière des trois. L'étiquette, qui se lit sur la 3D, annonçait « Z » à côté d'un
        dessin tracé trans.
        """
        from lilian.chem import rdkit_bridge as rb
        from lilian.ui.view2d import View2D
        if not getattr(rb, "HAS_RDKIT", False):
            self.skipTest("RDKit absent")
        for essai in range(3):                   # le plongement est aléatoire : on insiste
            m = rb.from_smiles(View2D.CAT_SMILES)
            _atomes, liaisons, _indef = rb.stereo_labels(m)
            self.assertTrue(liaisons, "aucune double liaison étiquetée")
            self.assertEqual(set(liaisons.values()), {"E"},
                             "essai %d : %s" % (essai + 1, liaisons))


class LaRMNMontreTousLesAtomes(unittest.TestCase):
    """« il manquait sur un carbone (équivalent magnétique à un autre) »"""

    def test_un_signal_s_ecrit_sur_tous_ses_equivalents(self):
        from lilian.chem.molecule import Molecule
        from lilian.nmr.display import apply_notes
        m = Molecule()
        for _ in range(3):
            m.add_atom("C", 0.0, 0.0, 0.0)
        preds = [{"nucleus": "13C", "atom": 0, "atoms": [0, 2], "hs": [], "shift": 15.6,
                  "conf": "qm"},
                 {"nucleus": "13C", "atom": 1, "atoms": [1], "hs": [], "shift": 16.1,
                  "conf": "qm"}]
        apply_notes(m, preds)
        self.assertEqual([a.note for a in m.atoms], ["15.6", "16.1", "15.6"],
                         "les deux méthyles du propane portent le même signal")

    def test_la_selection_restreint_l_affichage(self):
        from lilian.chem.molecule import Molecule
        from lilian.nmr.display import apply_notes
        m = Molecule()
        for _ in range(3):
            m.add_atom("C", 0.0, 0.0, 0.0)
        preds = [{"nucleus": "13C", "atom": 0, "atoms": [0, 1, 2], "hs": [], "shift": 20.0,
                  "conf": "qm"}]
        apply_notes(m, preds, selection={1})
        self.assertEqual([a.note for a in m.atoms], ["", "20.0", ""])


class LeSpectreSeZoome(unittest.TestCase):
    """« j'ai deux pics à 0,86 et 0,98, afficher jusqu'à 12 ppm c'est inutile »"""

    @classmethod
    def setUpClass(cls):
        cls.app = _appli()
        from lilian.ui.nmr_dialog import StickPlot
        cls.S = StickPlot

    def _propane(self):
        return self.S([{"nucleus": "1H", "shift": 0.86, "atom": 0, "hs": [0], "conf": "qm"},
                       {"nucleus": "1H", "shift": 0.98, "atom": 1, "hs": [1], "conf": "qm"}],
                      0.0, 12.0)

    def test_l_ajustement_cadre_sur_les_pics(self):
        sp = self._propane()
        self.assertEqual((sp.lo, sp.hi), (0.0, 12.0))
        self.assertTrue(sp.ajuster_aux_pics())
        self.assertLess(sp.hi - sp.lo, 1.5, "l'axe doit se resserrer autour des deux pics")
        self.assertLess(sp.lo, 0.86)
        self.assertGreater(sp.hi, 0.98)

    def test_l_echelle_entiere_revient(self):
        sp = self._propane()
        sp.ajuster_aux_pics()
        sp.echelle_entiere()
        self.assertEqual((sp.lo, sp.hi), (0.0, 12.0))

    def test_une_fenetre_absurde_est_refusee(self):
        """Sous un centième de ppm, l'écartement des raies d'un massif — qui est en PIXELS —
        deviendrait plus large que la fenêtre, et le dessin mentirait sur leur position."""
        sp = self._propane()
        sp.poser_echelle(0.5, 0.5001)
        self.assertGreaterEqual(sp.hi - sp.lo, 0.0099)


class LesResidusDuDiagrammeSeDeplacent(unittest.TestCase):
    """« met possibilité de bouger les cercles des AA, c'est utile quand la vue est compactée »"""

    @classmethod
    def setUpClass(cls):
        cls.app = _appli()

    def _vue(self):
        import types

        from PySide6.QtCore import QPointF
        from lilian.dock.interactions import Interaction
        from lilian.ui.interactions_view import DiagramWidget
        A = lambda el, x, y, z: types.SimpleNamespace(el=el, xyz=(x, y, z), name=el)
        w = DiagramWidget()
        w.resize(900, 700)
        w.res = {"interactions": [Interaction("hbond", "ASP189", "OD1", "N1", 2.9),
                                  Interaction("hydrophobe", "VAL213", "CG1", "C4", 3.8)],
                 "ligand": [A("N", 0, 0, 0), A("C", 1.4, 0, 0), A("C", 2.1, 1.2, 0)],
                 "residue_xyz": {"ASP189": (4.0, 2.0, 0.0), "VAL213": (-3.0, 1.0, 1.0)}}
        w.show()
        for _ in range(4):
            self.app.processEvents()
        return w, QPointF

    def _souris(self, w, ty, x, y, bouton):
        from PySide6.QtCore import QPointF, Qt
        from PySide6.QtGui import QMouseEvent
        return QMouseEvent(ty, QPointF(x, y), Qt.LeftButton, bouton, Qt.NoModifier)

    def test_une_pastille_tiree_bouge_et_les_autres_non(self):
        from PySide6.QtCore import Qt
        from PySide6.QtGui import QMouseEvent
        w, _ = self._vue()
        places = dict(w._last_pos)
        nom, c = next(iter(places.items()))
        w.mousePressEvent(self._souris(w, QMouseEvent.Type.MouseButtonPress, c.x(), c.y(), Qt.LeftButton))
        w.mouseMoveEvent(self._souris(w, QMouseEvent.Type.MouseMove, c.x() + 60, c.y() - 35, Qt.LeftButton))
        w.mouseReleaseEvent(self._souris(w, QMouseEvent.Type.MouseButtonRelease, c.x() + 60, c.y() - 35, Qt.NoButton))
        for _ in range(3):
            self.app.processEvents()
        self.assertAlmostEqual(w._last_pos[nom].x(), c.x() + 60, delta=1.5)
        self.assertAlmostEqual(w._last_pos[nom].y(), c.y() - 35, delta=1.5)
        for autre in places:
            if autre != nom:
                self.assertEqual(w._last_pos[autre], places[autre], "les autres ne bougent pas")

    def test_le_decalage_est_relatif_et_non_absolu(self):
        """Mémoriser une position absolue clouerait les résidus déplacés au premier
        redimensionnement pendant que les autres s'écartent : le dessin se déchirerait."""
        from PySide6.QtCore import QPointF
        w, _ = self._vue()
        nom = next(iter(w._last_pos))
        w._decalages[nom] = QPointF(40.0, 0.0)
        w.resize(1100, 700)
        for _ in range(4):
            self.app.processEvents()
        avant = dict(w._last_pos)
        w._decalages.clear()
        w.update()
        for _ in range(4):
            self.app.processEvents()
        self.assertAlmostEqual(avant[nom].x() - w._last_pos[nom].x(), 40.0, delta=1.5)

    def test_on_peut_tout_remettre_en_place(self):
        from PySide6.QtCore import QPointF
        w, _ = self._vue()
        nom = next(iter(w._last_pos))
        place = QPointF(w._last_pos[nom])
        w._decalages[nom] = QPointF(55.0, -20.0)
        w.update()
        for _ in range(3):
            self.app.processEvents()
        w.remettre_en_place()
        for _ in range(3):
            self.app.processEvents()
        self.assertEqual(w._last_pos[nom], place)


class LeChatBougeEtPasseDevant(unittest.TestCase):
    """« des animations même sans qu'il bouge » et « rien ne doit le cacher »."""

    @classmethod
    def setUpClass(cls):
        cls.app = _appli()
        from lilian.ui import chat_sprite
        cls.C = chat_sprite

    def test_un_chat_immobile_n_est_pas_une_image_fixe(self):
        from PySide6.QtGui import QImage, QPainter
        rb = self.C.robe("roux-tigre")

        def image(t):
            im = QImage(80, 80, QImage.Format_ARGB32)
            im.fill(0)
            p = QPainter(im)
            try:
                self.C.dessiner(p, rb, "C", "assis", 80, anim=self.C.Anim(t=t))
            finally:
                p.end()
            return im

        a, b = image(0.0), image(1.8)
        change = sum(1 for y in range(80) for x in range(80)
                     if a.pixelColor(x, y).rgba() != b.pixelColor(x, y).rgba())
        self.assertGreater(change, 150, "la queue, les oreilles et le souffle doivent bouger")

    def test_deux_chats_ne_battent_pas_de_la_queue_a_l_unisson(self):
        """Des phases identiques se remarquent tout de suite et détruisent l'illusion."""
        A = self.C.Anim
        self.assertNotAlmostEqual(A(t=1.0, graine=0).queue(), A(t=1.0, graine=31).queue(),
                                  places=3)

    def test_il_cligne_et_fremit_de_l_oreille(self):
        A = self.C.Anim
        self.assertTrue(any(A(t=k / 40.0).clin() for k in range(400)))
        self.assertTrue(any(A(t=k / 40.0).oreille() > 1.0 for k in range(600)))

    def test_la_nuque_est_le_point_d_accroche_de_la_pose_portee(self):
        """C'est la nuque qu'on tient, donc c'est elle qui suit la souris — pas le centre."""
        ax, ay = self.C.ancrage("porte", 80)
        self.assertAlmostEqual(ax, 40.0, delta=1.0)
        self.assertLess(ay, 20.0, "la nuque est en HAUT du sprite")
        cx, cy = self.C.ancrage("assis", 80)
        self.assertAlmostEqual(cy, 40.0, delta=1.0)

    def test_le_chat_porte_balance(self):
        A = self.C.Anim
        valeurs = [A(t=k / 10.0).balance() for k in range(60)]
        self.assertGreater(max(valeurs) - min(valeurs), 4.0, "il doit osciller")

    def test_la_fenetre_est_de_premier_niveau_et_devant(self):
        from PySide6.QtCore import Qt
        from lilian.ui import chat_fenetre as CF
        f = CF.FenetreChat()
        try:
            self.assertIsNone(f.parent(), "une fenêtre enfant ne passe pas devant")
            self.assertTrue(f.isWindow())
            self.assertTrue(bool(f.windowFlags() & Qt.WindowStaysOnTopHint))
            self.assertTrue(f.testAttribute(Qt.WA_TranslucentBackground))
        finally:
            f.deleteLater()

    def test_il_est_eteint_par_defaut(self):
        """Comme la musique : un logiciel de chimie ne lâche pas un animal sur l'écran au
        premier lancement."""
        from PySide6.QtCore import QSettings
        from lilian.ui import chat_fenetre as CF
        r = QSettings("Lilian", "Lilian")
        avant = r.value(CF.CLE_ACTIF, None)
        try:
            r.remove(CF.CLE_ACTIF)
            self.assertFalse(CF.actif())
            self.assertTrue(CF.devant(), "mais s'il est allumé, il passe devant")
        finally:
            if avant is not None:
                r.setValue(CF.CLE_ACTIF, avant)


if __name__ == "__main__":
    unittest.main()
