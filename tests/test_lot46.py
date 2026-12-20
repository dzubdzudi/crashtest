# -*- coding: utf-8 -*-
"""Lot 46 — le pas de temps était la cause, et le dock plantait sur un attribut mal nommé.

Le diagnostic de divergence introduit au lot précédent a servi dès son premier emploi : il a rapporté
« pas de temps : 4.000 fs » avec 18 099 contraintes et des hydrogènes à 1,008 u. Ce n'est pas une
piste parmi d'autres, c'est la réponse — quatre femtosecondes sans répartition de masse dépassent la
période des vibrations qui subsistent, et la trajectoire diverge toujours.
"""
import inspect
import pathlib
import tempfile
import types
import unittest

RACINE = pathlib.Path(__file__).resolve().parents[1]


def _app():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


class LeRecepteurProtoneNePlantePlus(unittest.TestCase):
    """AttributeError: 'Campaign' object has no attribute 'receptor' — écrit de mémoire."""

    def test_l_attribut_porte_son_vrai_nom(self):
        from lilian.dock import qtaimmm_run as R
        src = inspect.getsource(R.Campaign._adopter_recepteur_protone)
        self.assertNotIn("self.receptor", src)
        self.assertIn("self.rec = atomes", src)

    def test_la_methode_fonctionne_sur_un_vrai_pdb(self):
        """Exercée pour de bon, et pas seulement lue : c'est la lecture seule qui avait laissé passer
        la faute."""
        from lilian.dock import qtaimmm_run as R
        d = pathlib.Path(tempfile.mkdtemp())
        (d / "sub").mkdir()
        (d / "sub" / "receptor_fixed.pdb").write_text(
            "ATOM      1  N   ALA A   1      11.104   6.134  -6.504  1.00  0.00           N\n"
            "ATOM      2  CA  ALA A   1      11.639   6.071  -5.147  1.00  0.00           C\n"
            "ATOM      3  H   ALA A   1      10.300   5.500  -6.600  1.00  0.00           H\n"
            "END\n", encoding="utf-8")

        class Faux(R.Campaign):
            def __init__(self):
                self.rec = [{"el": "C"}] * 5
                self._recepteur_protone = False
                self.msgs = []

            def log(self, m):
                self.msgs.append(m)

        c = Faux()
        c._adopter_recepteur_protone(d)
        self.assertEqual(len(c.rec), 3)
        self.assertTrue(c._recepteur_protone)
        self.assertIn("hydrogènes contre", c.msgs[0])
        # Une seconde fois ne doit rien changer : la cible ne change pas d'une molécule à l'autre.
        c.rec = [{"el": "C"}]
        c._adopter_recepteur_protone(d)
        self.assertEqual(len(c.rec), 1)

    def test_un_dossier_sans_recepteur_ne_casse_rien(self):
        from lilian.dock import qtaimmm_run as R

        class Faux(R.Campaign):
            def __init__(self):
                self.rec = [{"el": "C"}]
                self._recepteur_protone = False

            def log(self, m):
                pass

        c = Faux()
        c._adopter_recepteur_protone(pathlib.Path(tempfile.mkdtemp()))
        self.assertEqual(len(c.rec), 1)
        self.assertFalse(c._recepteur_protone, "rien trouvé : on pourra réessayer à la pose suivante")


class LePasDeTempsEstVerifie(unittest.TestCase):
    """4 fs avec des hydrogènes à 1,008 u : ce n'est pas de la malchance, c'est de l'arithmétique."""

    def _fns(self):
        from lilian.md.worker_src import WORKER
        i = WORKER.index("def masse_des_hydrogenes")
        bloc = WORKER[i:WORKER.index("\ndef etat_du_systeme")]
        ns = {"unit": types.SimpleNamespace(amu="amu", femtosecond="fs")}
        exec(bloc, ns)
        return ns

    def _sim(self, dt, mh):
        class Q:
            def __init__(s, v):
                s.v = v

            def value_in_unit(s, _u):
                return s.v

        at = [types.SimpleNamespace(index=0, element=types.SimpleNamespace(symbol="H")),
              types.SimpleNamespace(index=1, element=types.SimpleNamespace(symbol="C"))]
        return types.SimpleNamespace(
            context=types.SimpleNamespace(
                getSystem=lambda: types.SimpleNamespace(getParticleMass=lambda _i: Q(mh))),
            topology=types.SimpleNamespace(atoms=lambda: at),
            integrator=types.SimpleNamespace(getStepSize=lambda: Q(dt)))

    def test_le_cas_exact_de_l_utilisateur(self):
        ns = self._fns()
        msg = ns["pas_trop_grand"](self._sim(4.0, 1.008))
        self.assertIsNotNone(msg, "4 fs sans répartition de masse doit être signalé")
        self.assertIn("4.0 fs", msg)
        self.assertIn("1.008 u", msg)
        self.assertIn("REFAIRE LA PRÉPARATION", msg,
                      "l'alourdissement se décide à la construction : le dire évite un second échec")

    def test_les_cas_sains_ne_sont_pas_signales(self):
        ns = self._fns()
        self.assertIsNone(ns["pas_trop_grand"](self._sim(2.0, 1.008)))
        self.assertIsNone(ns["pas_trop_grand"](self._sim(4.0, 4.0)))
        self.assertIsNone(ns["pas_trop_grand"](self._sim(1.0, 1.008)))

    def test_la_masse_des_hydrogenes_est_lue(self):
        ns = self._fns()
        self.assertEqual(ns["masse_des_hydrogenes"](self._sim(2.0, 3.024)), (3.024, 3.024))

    def test_la_cause_certaine_remplace_la_liste_de_pistes(self):
        from lilian.md.worker_src import WORKER
        i = WORKER.index("def expliquer_explosion")
        b = WORKER[i:WORKER.index("\ndef ", i + 10)]
        self.assertIn("certain = pas_trop_grand(sim)", b)
        self.assertIn('"\\n  CAUSE : "', b)
        # Quand la cause est connue, on ne propose plus trois pistes à égalité.
        self.assertIn("if certain:\n        return (", b)

    def test_l_avertissement_sort_avant_de_lancer(self):
        from lilian.md.worker_src import WORKER
        i = WORKER.index("def make_simulation")
        b = WORKER[i:WORKER.index("\ndef ", i + 10)]
        self.assertIn("souci = pas_trop_grand(sim)", b)
        self.assertIn('log("ATTENTION : %s" % souci)', b)

    def test_la_masse_figure_dans_l_etat_du_systeme(self):
        from lilian.md.worker_src import WORKER
        i = WORKER.index("def etat_du_systeme")
        b = WORKER[i:WORKER.index("\ndef ", i + 10)]
        self.assertIn("masse des hydrogènes", b)
        self.assertIn("répartition de masse NON appliquée", b)


class LInterfaceMdPrevientEtSeLit(unittest.TestCase):

    def test_l_avertissement_suit_le_reglage(self):
        _app()
        from lilian.ui.md_window import MdWindow
        w = MdWindow(None, lambda *a, **k: None)
        for dt, hmr, attendu in ((2.0, False, False), (2.0, True, False), (4.0, False, True),
                                 (4.0, True, False), (5.0, True, True)):
            w.dt.setValue(dt)
            w.hmr.setChecked(hmr)
            w._verifier_pas()
            self.assertEqual(w.avert_dt.isVisible(), attendu,
                             "%.1f fs, HMR=%s" % (dt, hmr))

    def test_le_journal_s_ouvre_en_grand_et_suit(self):
        _app()
        from PySide6.QtWidgets import QPlainTextEdit
        from lilian.ui.md_window import MdWindow
        w = MdWindow(None, lambda *a, **k: None)
        self.assertEqual(w.b_grand.text(), "Agrandir")
        w.on_log("avant")
        w._journal_grand = QPlainTextEdit()
        w._journal_grand.setPlainText(w.console.toPlainText())
        n = len(w._journal_grand.toPlainText())
        w.on_log("pendant")
        self.assertGreater(len(w._journal_grand.toPlainText()), n,
                           "la grande fenêtre doit suivre le journal tant qu'elle est ouverte")

    def test_la_preparation_rapporte_son_avancement(self):
        """Elle prend plusieurs minutes : une barre à zéro ne distingue pas un calcul qui avance d'un
        calcul bloqué."""
        from lilian.md.worker_src import WORKER
        i = WORKER.index("def prepare_structure")
        b = WORKER[i:i + 9000]
        for texte in ("lecture de la structure", "résidus et atomes manquants",
                      "ajout des hydrogènes à pH"):
            self.assertIn(texte, b)
        self.assertIn("c'est l'étape la plus longue de la préparation", WORKER)
        self.assertIn("construction du champ de forces", WORKER)


if __name__ == "__main__":
    unittest.main()
