"""Lot 53 : codes de reproductibilité pour la MD et le dock QTAIM/MM, réglages de figures compris.

Un code incomplet est PIRE qu'une absence de code : il donne l'assurance d'une reproductibilité
qu'il ne garantit pas. Les tests de ce lot ne vérifient donc pas que le code existe, mais qu'il est
COMPLET — et ils le vérifient en dérivant la liste des réglages depuis les classes elles-mêmes, de
sorte qu'un réglage ajouté plus tard et oublié dans le code fasse échouer la suite.

Deux défauts trouvés en l'écrivant :

* `MD_KEYS` ignorait douze réglages qui changent pourtant le résultat (forme de la boîte,
  répartition de la masse des hydrogènes, départ en douceur, eau et cofacteurs conservés,
  contraintes supplémentaires, réglages d'analyse) ;
* le dock QTAIM/MM n'avait AUCUN code, et surtout ne passait aucune graine à Vina, qui est
  stochastique : deux campagnes aux mêmes réglages ne donnaient pas les mêmes poses, et l'analyse
  QTAIM portait sur une pose impossible à retrouver.
"""
from __future__ import annotations

import dataclasses
import os
import sys
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication                                  # noqa: E402

_app = QApplication.instance() or QApplication([])

from lilian.repro import code as repro                                      # noqa: E402
from lilian.repro import explain                                            # noqa: E402


class LeCodeMdEstComplet(unittest.TestCase):
    """« générer des codes de calculs avec tout, chaque détail préparation les seed les co tout »."""

    def test_aucun_reglage_de_md_ne_manque(self):
        """Dérivé de la classe, pas écrit à la main : c'est ce qui empêche la dérive.

        Un réglage ajouté à `MdSettings` plus tard, et oublié dans `MD_KEYS`, fait échouer ce test
        au lieu de produire en silence des codes incomplets.
        """
        from lilian.md.run import MdSettings, SANS_EFFET
        champs = {f.name for f in dataclasses.fields(MdSettings)}
        qui_compte = champs - set(SANS_EFFET)
        encodes = {k for k, _t, _ty in repro.MD_KEYS}
        manque = sorted(qui_compte - encodes)
        self.assertEqual([], manque,
                         f"réglages de MD absents du code de reproductibilité : {manque}")

    def test_le_code_nencode_rien_qui_nexiste_pas(self):
        from lilian.md.run import MdSettings
        champs = {f.name for f in dataclasses.fields(MdSettings)}
        inconnus = sorted({k for k, _t, _ty in repro.MD_KEYS} - champs)
        self.assertEqual([], inconnus, f"clés encodées qui ne sont pas des réglages : {inconnus}")

    def test_les_tags_sont_uniques(self):
        """Deux réglages sous le même tag : l'un écraserait l'autre à la relecture."""
        tags = [t for _k, t, _ty in repro.MD_KEYS]
        doubles = sorted({t for t in tags if tags.count(t) > 1})
        self.assertEqual([], doubles, f"tags en double : {doubles}")

    def test_aller_retour_complet(self):
        from lilian.md.run import MdSettings, SANS_EFFET
        s = MdSettings(task="umbrella", keep_water=True, keep_cofactors=True,
                       hydrogen_mass_repartition=True, soft_start=False, box_shape="cube",
                       ligand_from_editor=False, us_from_smd=False, wham_tolerance=1e-6,
                       contact_nm=0.45, hbond_occupancy=0.2, skip_ns=2.5,
                       extra_restraints=[(3, 17, 500.0, 0.35), (4, 20, 250.0, 0.5)],
                       # Retirer un cofacteur change le système simulé : le code doit le porter.
                       residus_retires=["A:HEM:401", "B:GOL:502"])
        relu = repro.decode(repro.encode_md(s.__dict__))["md_options"]
        for champ in {f.name for f in dataclasses.fields(MdSettings)} - set(SANS_EFFET):
            attendu = getattr(s, champ)
            # Un chemin vide n'est pas écrit dans le code, et c'est juste : « pas de ligand » et
            # « champ absent » veulent dire la même chose pour un chemin, contrairement à un booléen
            # où « faux » et « absent » diffèrent.
            if attendu == "" and champ not in relu:
                continue
            if champ in ("pdb", "ligand_sdf") and attendu:
                self.assertEqual(Path(attendu).name, relu[champ], champ)
                continue
            self.assertIn(champ, relu, f"« {champ} » n'a pas survécu à l'aller-retour")
            obtenu = relu[champ]
            if isinstance(attendu, float):
                self.assertAlmostEqual(attendu, obtenu, places=6, msg=champ)
            elif isinstance(attendu, list):
                self.assertEqual([tuple(x) for x in attendu], [tuple(x) for x in obtenu], champ)
            else:
                self.assertEqual(attendu, obtenu, champ)

    def test_les_booleens_faux_sont_ecrits(self):
        """Sauter un booléen faux rend « eau non conservée » et « réglage absent » indistinguables :
        le code ne dit alors plus ce qui a été fait."""
        from lilian.md.run import MdSettings
        c = repro.encode_md(MdSettings(keep_water=False, soft_start=False).__dict__)
        self.assertIn("KWAT:0", c)
        self.assertIn("SOFT:0", c)

    def test_les_contraintes_supplementaires_voyagent(self):
        """Sans elles, deux calculs portant le même code tiraient sur des atomes différents."""
        from lilian.md.run import MdSettings
        res = [(3, 17, 500.0, 0.35), (12, 40, 1000.0, 1.2)]
        c = repro.encode_md(MdSettings(extra_restraints=res).__dict__)
        self.assertIn("RES:", c)
        relu = repro.decode(c)["md_options"]["extra_restraints"]
        self.assertEqual(res, [tuple(x) for x in relu])

    def test_un_chemin_de_fichier_ne_garde_que_son_nom(self):
        """Le chemin complet ne regarde personne et changerait d'une machine à l'autre."""
        from lilian.md.run import MdSettings
        c = repro.encode_md(MdSettings(pdb="/home/quelquun/prive/1IEP.pdb").__dict__)
        self.assertIn("PDB:1IEP.pdb", c)
        self.assertNotIn("quelquun", c)

    def test_une_liste_vide_nencombre_pas_le_code(self):
        from lilian.md.run import MdSettings
        self.assertNotIn("RES:", repro.encode_md(MdSettings().__dict__))

    def test_un_code_abime_ne_plante_pas(self):
        """Un code recopié à la main peut perdre un morceau ; mieux vaut un réglage par défaut
        qu'une exception."""
        relu = repro.decode("LIL1,MD,MD,MD,T:abc,RES:n-importe-quoi,DT:2")["md_options"]
        self.assertEqual(2.0, relu["timestep_fs"])
        self.assertEqual([], relu.get("extra_restraints", []))


class LeDockQtaimMmAUnCode(unittest.TestCase):
    """La campagne la plus coûteuse de Lilian était la seule qu'on ne pouvait pas refaire."""

    def test_aucun_reglage_de_campagne_ne_manque(self):
        from lilian.dock.qtaimmm import Settings
        champs = {f.name for f in dataclasses.fields(Settings)}
        qui_compte = champs - set(repro.QTAIMMM_SANS_EFFET)
        encodes = {k for k, _t, _ty in repro.QTAIMMM_KEYS}
        manque = sorted(qui_compte - encodes)
        self.assertEqual([], manque,
                         f"réglages de campagne absents du code : {manque}")

    def test_le_code_nencode_rien_qui_nexiste_pas(self):
        from lilian.dock.qtaimmm import Settings
        champs = {f.name for f in dataclasses.fields(Settings)}
        inconnus = sorted({k for k, _t, _ty in repro.QTAIMMM_KEYS} - champs)
        self.assertEqual([], inconnus)

    def test_les_tags_sont_uniques(self):
        tags = [t for _k, t, _ty in repro.QTAIMMM_KEYS]
        doubles = sorted({t for t in tags if tags.count(t) > 1})
        self.assertEqual([], doubles, f"tags en double : {doubles}")

    def test_la_campagne_a_desormais_une_graine(self):
        """C'EST LE DÉFAUT CENTRAL. Vina est stochastique ; sans graine, deux campagnes aux mêmes
        réglages ne donnent ni les mêmes poses ni les mêmes scores, et toute l'analyse QTAIM qui
        suit porte sur une pose qu'on ne sait pas retrouver."""
        from lilian.dock.qtaimmm import Settings
        champs = {f.name for f in dataclasses.fields(Settings)}
        self.assertIn("seed", champs)
        self.assertIn("conf_seed", champs)
        self.assertIn("SEED:", repro.encode_qtaimmm(Settings(seed=42)))
        self.assertIn("CSEED:", repro.encode_qtaimmm(Settings()))

    def test_la_graine_arrive_jusqua_vina(self):
        """Elle doit être PASSÉE au moteur, pas seulement écrite dans le code."""
        src = (RACINE / "lilian" / "ui" / "qtaimmm_window.py").read_text(encoding="utf-8")
        i = src.index("def _dock_one")
        bout = src[i:i + 2600]
        self.assertIn('"seed"', bout, "aucune graine n'est passée au moteur de docking")

    def test_la_graine_des_conformeres_arrive_jusquau_plongement(self):
        src = (RACINE / "lilian" / "ui" / "qtaimmm_window.py").read_text(encoding="utf-8")
        self.assertIn("conformers_of(d[\"mol\"], n, rms,", src)
        self.assertIn("conf_seed", src)

    def test_aller_retour_complet(self):
        from lilian.dock.qtaimmm import Settings
        s = Settings(source="csv", csv_path="/un/chemin/molecules.csv", smiles_column="smi",
                     gen_conformers=False, n_conf=25, conf_rms=0.3, conf_seed=99, boltzmann=False,
                     temperature=310.0, engine="smina", pdb="/un/chemin/1IEP.pdb",
                     keep=["HOH|A|301", "ZN|A|401"], center=(12.5, -3.25, 8.0), box=18.0,
                     exhaustiveness=32, n_poses=12, ph=6.5, seed=1234567890, dedup_rmsd=2.0,
                     qm_level="gfn1", mm_forcefield="charmm36.xml", qm_radius=5.5,
                     whole_sidechains=False, qm_components=["ZN|A|401"], qm_mode="comparative",
                     charge=-1, multiplicity=2, fig_dpi=300,
                     graph_options={"bcp": True, "residus": False},
                     fig_opts={"nci": {"s_max": 1.2, "bandes": False, "n_points": 5000},
                               "barres": {"n_max": 8, "tri": "ligand", "valeurs": False}})
        relu = repro.decode(repro.encode_qtaimmm(s))["qtaimmm"]
        for champ in {f.name for f in dataclasses.fields(Settings)} - set(repro.QTAIMMM_SANS_EFFET):
            attendu = getattr(s, champ)
            if champ in ("pdb", "csv_path"):
                # Le chemin complet n'est pas écrit dans le code : il ne regarde personne et
                # changerait d'une machine à l'autre. Seul le nom du fichier voyage.
                self.assertEqual(Path(attendu).name, relu[champ], champ)
                continue
            if champ == "graph_plane":
                continue                        # None reste None, vérifié plus bas
            self.assertIn(champ, relu, f"« {champ} » n'a pas survécu à l'aller-retour")
            obtenu = relu[champ]
            if isinstance(attendu, float):
                self.assertAlmostEqual(attendu, obtenu, places=6, msg=champ)
            elif isinstance(attendu, tuple):
                self.assertEqual(list(attendu), list(obtenu), champ)
            else:
                self.assertEqual(attendu, obtenu, champ)

    def test_les_valeurs_par_defaut_font_un_aller_retour_exact(self):
        from lilian.dock.qtaimmm import Settings
        s = Settings()
        relu = repro.decode(repro.encode_qtaimmm(s))["qtaimmm"]
        for champ in ("n_conf", "conf_rms", "conf_seed", "box", "exhaustiveness", "n_poses", "ph",
                      "qm_radius", "qm_mode", "charge", "multiplicity", "fig_dpi", "dedup_rmsd"):
            self.assertEqual(getattr(s, champ), relu[champ], champ)

    def test_le_code_est_reconnu_par_decode(self):
        from lilian.dock.qtaimmm import Settings
        d = repro.decode(repro.encode_qtaimmm(Settings()))
        self.assertEqual("QTAIMMM", d["engine"])
        self.assertIn("qtaimmm", d)

    def test_un_separateur_dans_une_valeur_survit(self):
        """Les composants s'écrivent « RESN|chaîne|numéro » : le « | » sert aussi à découper les
        réglages de figures, il doit donc être échappé."""
        from lilian.dock.qtaimmm import Settings
        s = Settings(keep=["HOH|A|301", "ZN|A|401"], qm_components=["FE|B|500"])
        relu = repro.decode(repro.encode_qtaimmm(s))["qtaimmm"]
        self.assertEqual(["HOH|A|301", "ZN|A|401"], relu["keep"])
        self.assertEqual(["FE|B|500"], relu["qm_components"])


class LesReglagesDeFiguresSontDansLeCode(unittest.TestCase):
    """« réglage des figures qtaim/MM » — ils changent ce que la figure MONTRE, donc ce qu'on en
    conclut : deux figures produites avec des bornes différentes sous la même référence diraient
    deux choses."""

    def test_les_reglages_voyagent_dans_le_code(self):
        from lilian.dock.qtaimmm import Settings
        avant = {"nci": {"s_max": 1.2, "bandes": False, "n_points": 5000,
                         "couleur_lambda": True},
                 "barres": {"n_max": 8, "seuil": 0.5, "tri": "ligand", "valeurs": False},
                 "densite": {"rho_lo": 0.0001, "rho_hi": 0.05, "contours": True},
                 "surface": {"iso": 0.015, "step": 0.14, "residus": False}}
        relu = repro.decode(repro.encode_qtaimmm(Settings(fig_opts=avant)))["qtaimmm"]["fig_opts"]
        self.assertEqual(avant, relu)

    def test_les_types_sont_restitues(self):
        """Le code ne porte que des caractères : « 0 » peut être le nombre zéro ou le booléen faux,
        et seule la table des réglages sait lequel."""
        from lilian.dock.qtaimmm import Settings
        relu = repro.decode(repro.encode_qtaimmm(
            Settings(fig_opts={"nci": {"bandes": False, "n_points": 7000, "s_max": 0.8}})
        ))["qtaimmm"]["fig_opts"]["nci"]
        self.assertIs(False, relu["bandes"])
        self.assertIsInstance(relu["n_points"], int)
        self.assertIsInstance(relu["s_max"], float)

    def test_toutes_les_figures_peuvent_etre_encodees(self):
        from lilian.dock.qtaimmm import Settings
        from lilian.dock.qtaimmm_figs import OPTIONS_FIGURES, options_figure
        tout = {cle: options_figure(cle) for cle in OPTIONS_FIGURES}
        relu = repro.decode(repro.encode_qtaimmm(Settings(fig_opts=tout)))["qtaimmm"]["fig_opts"]
        self.assertEqual(sorted(tout), sorted(relu))
        for cle in tout:
            self.assertEqual(tout[cle], relu[cle], f"les réglages de « {cle} » ont changé")

    def test_les_reglages_arrivent_au_processus_de_figures(self):
        src = (RACINE / "lilian" / "dock" / "qtaimmm_run.py").read_text(encoding="utf-8")
        self.assertIn('"fig_opts"', src,
                      "les réglages de figures ne voyagent pas avec le travail de la campagne")

    def test_personnaliser_une_figure_met_le_code_a_jour(self):
        """Régler une figure puis copier le code donnait un code décrivant les figures d'ORIGINE."""
        src = (RACINE / "lilian" / "ui" / "qtaimmm_window.py").read_text(encoding="utf-8")
        i = src.index("def _personnaliser")
        bout = src[i:i + 3000]
        self.assertIn("_fig_opts", bout,
                      "les réglages choisis ne remontent pas jusqu'au code de la campagne")

    def test_le_plan_de_projection_voyage(self):
        """Sans lui, refaire une figure reprend le plan qui étale le plus l'agrégat — pas celui
        sous lequel on avait vu quelque chose."""
        import numpy as np
        from lilian.dock.qtaimmm import Settings
        plan = {"origin": np.array([1.0, 2.0, 3.0]), "u": np.array([1.0, 0.0, 0.0]),
                "v": np.array([0.0, 1.0, 0.0])}
        relu = repro.decode(repro.encode_qtaimmm(Settings(graph_plane=plan)))["qtaimmm"]
        self.assertIsNotNone(relu["graph_plane"])
        for cle in ("origin", "u", "v"):
            np.testing.assert_allclose(plan[cle], relu["graph_plane"][cle], atol=1e-6)


class LeCodeEstLisible(unittest.TestCase):
    """Un code qu'on ne sait pas lire ne sert à rien : c'est tout l'objet de la page Reproducibility."""

    def test_chaque_tag_a_son_explication(self):
        tags = ({t for _k, t, _ty in repro.QTAIMMM_KEYS}
                | {t for _k, t, _ty in repro.MD_KEYS})
        manque = sorted(tags - set(explain.FIELDS))
        self.assertEqual([], manque, f"tags sans explication : {manque}")

    def test_la_campagne_figure_dans_les_exemples(self):
        titres = [titre for titre, _c, _w in explain.EXAMPLES]
        self.assertIn("Dock QTAIM/MM", titres)

    def test_les_exemples_se_decoupent_sans_champ_inconnu(self):
        for titre, c, _why in explain.EXAMPLES:
            for morceau, nom, _w in explain.rows(c):
                self.assertFalse(nom.startswith("réglage "),
                                 f"« {morceau} » de l'exemple « {titre} » n'a pas d'explication")

    def test_le_code_de_campagne_se_decoupe_entierement(self):
        from lilian.dock.qtaimmm import Settings
        c = repro.encode_qtaimmm(Settings(seed=1, fig_opts={"nci": {"s_max": 1.0}}))
        for morceau, nom, _w in explain.rows(c):
            self.assertFalse(nom.startswith("réglage "), f"« {morceau} » sans explication")


class LaFenetreDeCampagne(unittest.TestCase):
    """Le code doit être accessible et re-posable depuis la fenêtre."""

    def _fenetre(self):
        from lilian.ui.qtaimmm_window import QtaimMmWindow
        return QtaimMmWindow()

    def test_le_bouton_code_existe(self):
        from PySide6.QtWidgets import QPushButton
        w = self._fenetre()
        try:
            self.assertTrue(any(b.text() == "Code…" for b in w.findChildren(QPushButton)))
            self.assertTrue(callable(w.code_repro))
        finally:
            w.close()

    def test_la_graine_vide_est_tiree_et_conservee(self):
        """« vide = au hasard » ne doit pas vouloir dire « rien dans le code » : c'est la valeur
        TIRÉE qu'il faut enregistrer."""
        w = self._fenetre()
        try:
            w.ed_seed.setText("")
            s = w.settings()
            self.assertGreater(s.seed, 0)
            self.assertEqual(str(s.seed), w.ed_seed.text(),
                             "la graine tirée n'est pas écrite dans le champ")
            self.assertEqual(s.seed, w.settings().seed, "la graine change d'un appel à l'autre")
        finally:
            w.close()

    def test_aller_retour_par_la_fenetre(self):
        w = self._fenetre()
        w2 = self._fenetre()
        try:
            w._fig_opts = {"nci": {"s_max": 1.3, "bandes": False}}
            w.sp_exh.setValue(24)
            w.sp_ph.setValue(6.5)
            w.sp_box.setValue(18.0)
            w.sp_cseed.setValue(55)
            c = w.code_repro()
            self.assertTrue(w2.appliquer_code(c))
            self.assertEqual(24, w2.sp_exh.value())
            self.assertAlmostEqual(6.5, w2.sp_ph.value(), places=3)
            self.assertAlmostEqual(18.0, w2.sp_box.value(), places=3)
            self.assertEqual(55, w2.sp_cseed.value())
            self.assertEqual(w.ed_seed.text(), w2.ed_seed.text())
            self.assertEqual({"s_max": 1.3, "bandes": False}, w2._fig_opts["nci"])
        finally:
            w.close()
            w2.close()

    def test_un_code_dun_autre_moteur_est_refuse(self):
        w = self._fenetre()
        try:
            self.assertFalse(w.appliquer_code("LIL1,XTB,GFN2,OPT,CHG:0"))
            self.assertFalse(w.appliquer_code("n'importe quoi"))
        finally:
            w.close()

    def test_le_code_est_ecrit_avant_de_lancer(self):
        src = (RACINE / "lilian" / "ui" / "qtaimmm_window.py").read_text(encoding="utf-8")
        i = src.index("def _start")
        bout = src[i:i + 1800]
        self.assertIn("encode_qtaimmm", bout)
        self.assertIn("code_reproductibilite.txt", bout,
                      "le code n'est pas déposé dans le dossier de sortie")


if __name__ == "__main__":
    unittest.main()
