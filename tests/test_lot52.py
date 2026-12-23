"""Lot 52 : pages Info en anglais, image importée en 2D, chaque figure du dock réglable.

Trois demandes, trois pièges différents :

* la traduction du CORPS des pages — le HTML construit dans le code échappe à la traduction au
  moment de l'affichage, et deux versions qui vivent côte à côte dérivent l'une de l'autre dès
  qu'on n'en modifie qu'une ;
* l'image importée — elle ne doit rien changer au moteur 2D, qui marche ;
* les réglages par figure — le bouton « personnaliser » ouvrait les réglages du graphe QTAIM quelle
  que soit la figure affichée, si bien qu'on réglait une figure en croyant en régler une autre.
"""
from __future__ import annotations

import os
import re
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication                                  # noqa: E402
from PySide6.QtGui import QColor, QImage                                    # noqa: E402

_app = QApplication.instance() or QApplication([])

from lilian import i18n                                                     # noqa: E402


def _sections(html: str):
    """Les numéros de section d'une page, dans l'ordre."""
    out = []
    for titre in re.findall(r"<h3>([^<]*)</h3>", html):
        if not titre or not titre[0].isdigit():
            continue
        tete = titre.split(" ")[0].rstrip(".")
        out.append(tete)
    return out


def _nombres(html: str):
    """Les nombres d'une page. Ce sont EUX le contenu : ils doivent être identiques d'une langue à
    l'autre, à la virgule décimale près."""
    texte = re.sub(r"<[^>]+>", " ", html)
    bruts = re.findall(r"\d+[.,]?\d*", texte)
    return sorted(b.replace(",", ".").rstrip(".") for b in bruts)


class PagesInfoBilingues(unittest.TestCase):
    """« corps des page info fais quand-même le passage en anglais »."""

    @classmethod
    def setUpClass(cls):
        from lilian.ui.details import details_html
        i18n.set_lang("fr")
        cls.fr = details_html()
        i18n.set_lang("en")
        cls.en = details_html()
        i18n.set_lang("fr")

    def test_la_page_change_vraiment_de_langue(self):
        self.assertNotEqual(self.fr, self.en)
        self.assertIn("Modèle de données", self.fr)
        self.assertIn("Data model", self.en)
        self.assertNotIn("Modèle de données", self.en)

    def test_les_deux_versions_ont_les_memes_sections(self):
        """La panne qu'on ne voit jamais : une version qui évolue et pas l'autre."""
        self.assertEqual(_sections(self.fr), _sections(self.en))
        self.assertGreaterEqual(len(_sections(self.fr)), 30)

    def test_les_deux_versions_portent_les_memes_nombres(self):
        """Les seuils, distances et facteurs sont le CONTENU. Une valeur qui diffère entre les deux
        langues est une erreur scientifique, pas une nuance de traduction."""
        nf, ne = _nombres(self.fr), _nombres(self.en)
        manquants = [x for x in set(nf) - set(ne)]
        ajoutes = [x for x in set(ne) - set(nf)]
        self.assertEqual([], sorted(manquants)[:5],
                         f"nombres présents en français et absents en anglais : {manquants[:10]}")
        self.assertEqual([], sorted(ajoutes)[:5],
                         f"nombres présents en anglais et absents en français : {ajoutes[:10]}")

    def test_la_version_anglaise_na_pas_de_francais_oublie(self):
        """Des mots français très courants ne doivent plus se trouver dans la page anglaise."""
        suspects = ("Densité", "calculé", "fichier ", "ångströms et", "n'est pas", "c'est-à-dire",
                    "Limites :", "Références à")
        trouves = [s for s in suspects if s in self.en]
        self.assertEqual([], trouves, f"français resté dans la page anglaise : {trouves}")

    def test_les_fichiers_dechange_sont_nommes_dans_les_deux(self):
        for f in ("depart.xyz", "entree_pyscf.py", "molden.input", "system.xml",
                  "resume_lilian.txt", "Multiwfn"):
            self.assertIn(f, self.fr, f"{f} absent du français")
            self.assertIn(f, self.en, f"{f} absent de l'anglais")

    def test_le_piege_des_nanometres_est_dans_les_deux(self):
        self.assertIn("nanomètres", self.fr)
        self.assertIn("nanometres", self.en)

    def test_les_pages_infos_et_credits_basculent(self):
        from lilian.ui.info_dialog import InfoDialog
        for code, present, absent in (("fr", "Logiciels intégrés", "Bundled software"),
                                      ("en", "Bundled software", "Logiciels intégrés")):
            i18n.set_lang(code)
            d = InfoDialog()
            try:
                h = d.vue_infos.toHtml()
                self.assertIn(present, h, f"« {present} » absent en {code}")
                self.assertNotIn(absent, h, f"« {absent} » encore présent en {code}")
            finally:
                d.close()
        i18n.set_lang("fr")

    def test_les_conversions_sont_identiques_dans_les_deux_langues(self):
        """Le tableau des facteurs est le pire endroit pour une divergence."""
        from lilian.ui.details_verif import CONVERSIONS, CONVERSIONS_EN
        self.assertEqual(len(CONVERSIONS), len(CONVERSIONS_EN))
        def chiffres(s):
            return [x.replace(",", ".") for x in re.findall(r"\d+[.,]?\d*", s)]

        for (af, bf, _cf), (ae, be, _ce) in zip(CONVERSIONS, CONVERSIONS_EN):
            # La prose diffère forcément (« à 298,15 K » contre « at 298.15 K ») ; ce sont les
            # NOMBRES qui doivent coïncider, et c'est eux qu'une divergence rendrait faux.
            self.assertEqual(chiffres(af), chiffres(ae),
                             f"la grandeur diffère : « {af} » contre « {ae} »")
            self.assertEqual(chiffres(bf), chiffres(be),
                             f"le facteur diffère : « {bf} » contre « {be} »")

    def test_chaque_methode_est_decrite_dans_les_deux_langues(self):
        from lilian.ui.details_verif import CHEMINS, CHEMINS_EN
        self.assertEqual(len(CHEMINS), len(CHEMINS_EN))
        from lilian.ui.details_verif import ALEAS, ALEAS_EN
        self.assertEqual(len(ALEAS), len(ALEAS_EN))


class ImageImporteeEn2D(unittest.TestCase):
    """« 2D: ajouter une option importer image … on pourra la déplacer, l'agrandir, rétrécir
    changer que l'un des bord »."""

    def _vue(self):
        from lilian.ui.view2d import View2D
        v = View2D()
        v.resize(800, 600)
        return v

    def _fichier(self, w=400, h=200, suffixe=".png"):
        img = QImage(w, h, QImage.Format_RGB32)
        img.fill(QColor(200, 80, 60))
        chemin = os.path.join(tempfile.mkdtemp(), "essai" + suffixe)
        img.save(chemin)
        return chemin

    def test_importer_un_png(self):
        v = self._vue()
        self.assertTrue(v.importer_image(self._fichier()))
        self.assertEqual(1, len(v.images.images))
        self.assertEqual("image", v.tool, "l'outil image doit être choisi après un import")

    def test_importer_un_jpeg(self):
        v = self._vue()
        self.assertTrue(v.importer_image(self._fichier(suffixe=".jpg")))

    def test_un_fichier_qui_nest_pas_une_image_est_refuse(self):
        v = self._vue()
        chemin = os.path.join(tempfile.mkdtemp(), "pas_une_image.png")
        Path(chemin).write_text("ceci n'est pas une image", encoding="utf-8")
        self.assertIsNone(v.images.ajouter(chemin, 0.0, 0.0))

    def test_le_rapport_dorigine_est_respecte(self):
        v = self._vue()
        v.importer_image(self._fichier(400, 200))
        im = v.images.images[0]
        self.assertAlmostEqual(2.0, im.w / im.h, places=3)

    def test_deplacer(self):
        v = self._vue()
        v.importer_image(self._fichier())
        im = v.images.images[0]
        x0, y0 = im.x, im.y
        v.images.commencer("deplacer", 0)
        v.images.avancer(1.5, -2.0)
        v.images.finir()
        self.assertAlmostEqual(x0 + 1.5, im.x, places=6)
        self.assertAlmostEqual(y0 - 2.0, im.y, places=6)

    def test_un_seul_bord_a_la_fois(self):
        """C'est la demande précise : « changer que l'un des bord »."""
        v = self._vue()
        v.importer_image(self._fichier())
        im = v.images.images[0]
        for poignee, change in (("e", "w"), ("w", "w"), ("n", "h"), ("s", "h")):
            x0, y0, w0, h0 = im.x, im.y, im.w, im.h
            v.images.commencer(poignee, 0)
            v.images.avancer(1.0, 1.0)
            v.images.finir()
            if change == "w":
                self.assertAlmostEqual(h0, im.h, places=6,
                                       msg=f"la poignée « {poignee} » a changé la hauteur")
            else:
                self.assertAlmostEqual(w0, im.w, places=6,
                                       msg=f"la poignée « {poignee} » a changé la largeur")

    def test_maj_garde_les_proportions(self):
        v = self._vue()
        v.importer_image(self._fichier(400, 200))
        im = v.images.images[0]
        v.images.commencer("se", 0)
        v.images.avancer(3.0, 0.0, garder_rapport=True)
        v.images.finir()
        self.assertAlmostEqual(2.0, im.w / im.h, places=3)

    def test_une_image_ne_peut_pas_devenir_invisible(self):
        """Réduite à rien, elle n'aurait plus de poignées et serait irrécupérable."""
        from lilian.ui.images2d import MIN_MONDE
        v = self._vue()
        v.importer_image(self._fichier())
        im = v.images.images[0]
        v.images.commencer("se", 0)
        v.images.avancer(-1000.0, 1000.0)
        v.images.finir()
        self.assertGreaterEqual(im.w, MIN_MONDE)
        self.assertGreaterEqual(im.h, MIN_MONDE)

    def test_annuler_et_supprimer(self):
        v = self._vue()
        v.importer_image(self._fichier())
        larg = v.images.images[0].w
        v.images.commencer("e", 0)
        v.images.avancer(5.0, 0.0)
        v.images.finir()
        self.assertTrue(v.images.annuler())
        self.assertAlmostEqual(larg, v.images.images[0].w, places=6)
        self.assertTrue(v.supprimer_image())
        self.assertEqual(0, len(v.images.images))

    def test_lordre_de_superposition(self):
        v = self._vue()
        v.importer_image(self._fichier())
        v.importer_image(self._fichier(100, 100))
        premier = v.images.images[0]
        self.assertTrue(v.images.devant(0))
        self.assertIs(premier, v.images.images[-1])
        self.assertTrue(v.images.derriere(len(v.images.images) - 1))
        self.assertIs(premier, v.images.images[0])

    def test_le_moteur_2d_nest_pas_touche_sans_loutil_image(self):
        """Tant que l'outil « image » n'est pas choisi, aucun clic ne doit toucher une image."""
        src = (RACINE / "lilian" / "ui" / "view2d.py").read_text(encoding="utf-8")
        i = src.index("def mousePressEvent")
        bout = src[i:i + 1400]
        self.assertIn('if self.tool == "image"', bout,
                      "l'appui sur les images n'est pas gardé par l'outil")

    def test_les_images_sont_dessinees_au_fond(self):
        """Dessinées après la molécule, elles la cacheraient."""
        src = (RACINE / "lilian" / "ui" / "view2d.py").read_text(encoding="utf-8")
        i = src.index("def paintEvent")
        j = src.index("heavy = self._drawn()", i)
        self.assertIn("self.images.peindre(p, self._s)", src[i:j],
                      "les images ne sont pas peintes avant la molécule")

    def test_le_dessin_passe_par_le_calque(self):
        v = self._vue()
        v.importer_image(self._fichier())
        from PySide6.QtGui import QPainter
        img = QImage(800, 600, QImage.Format_RGB32)
        img.fill(0xFFFFFFFF)
        p = QPainter(img)
        try:
            v.images.peindre(p, v._s)
            v.images.peindre_poignees(p, v._s)
        finally:
            p.end()
        a = np.frombuffer(img.constBits(), np.uint8).reshape(600, 800, 4)[:, :, :3]
        self.assertGreater(len(np.unique(a.reshape(-1, 3), axis=0)), 1,
                           "rien n'a été dessiné")


class ChaqueFigureEstReglable(unittest.TestCase):
    """« les bouton rôle de la figure et personnalisation ne concernent que le graphe QTAIM là,
    il faut adapter à chaque figure »."""

    FIGURES = ("graphe", "densite", "laplacien", "deformation", "surface", "barres",
               "correlation", "nci", "radar")

    def test_les_neuf_figures_ont_des_reglages(self):
        from lilian.dock.qtaimmm_figs import OPTIONS_FIGURES
        for cle in self.FIGURES:
            self.assertIn(cle, OPTIONS_FIGURES, f"« {cle} » n'a aucun réglage")
            self.assertGreaterEqual(len(OPTIONS_FIGURES[cle]), 4,
                                    f"« {cle} » n'a que {len(OPTIONS_FIGURES[cle])} réglages")

    def test_chaque_figure_a_des_reglages_qui_lui_sont_propres(self):
        """Si deux figures avaient la même liste, le panneau serait de nouveau générique."""
        from lilian.dock.qtaimmm_figs import OPTIONS_FIGURES
        cles = {c: tuple(sorted(o[0] for o in OPTIONS_FIGURES[c])) for c in self.FIGURES}
        # Les cartes partagent des réglages d'affichage, c'est normal ; mais chacune doit avoir au
        # moins un réglage que les autres n'ont pas.
        for c, k in cles.items():
            propres = set(k) - set().union(*(set(v) for cc, v in cles.items() if cc != c))
            self.assertTrue(propres, f"« {c} » n'a aucun réglage qui lui soit propre")

    def test_les_defauts_sont_complets_et_typés(self):
        from lilian.dock.qtaimmm_figs import OPTIONS_FIGURES, options_figure
        for cle in self.FIGURES:
            o = options_figure(cle)
            for entree in OPTIONS_FIGURES[cle]:
                k, _n, _e, typ, defaut, mini, maxi, _p = entree
                self.assertIn(k, o)
                if typ == "bool":
                    self.assertIsInstance(o[k], bool)
                elif typ == "int":
                    self.assertIsInstance(o[k], int)
                    self.assertGreaterEqual(defaut, mini)
                    self.assertLessEqual(defaut, maxi)
                elif typ == "float":
                    self.assertIsInstance(o[k], float)
                    self.assertGreaterEqual(defaut, mini)
                    self.assertLessEqual(defaut, maxi)
                else:
                    self.assertIn(defaut, mini, f"le défaut de « {k} » n'est pas dans ses choix")

    def test_une_valeur_illisible_retombe_sur_le_defaut(self):
        from lilian.dock.qtaimmm_figs import options_figure
        o = options_figure("nci", {"s_max": "oui", "n_points": None, "bandes": 1})
        self.assertEqual(2.0, o["s_max"])
        self.assertEqual(20000, o["n_points"])
        self.assertTrue(o["bandes"])

    def test_une_cle_inconnue_est_ignoree(self):
        """Un travail enregistré par une version précédente peut porter des clés disparues ; elles
        ne doivent pas être passées à une fonction de dessin qui ne les attend pas."""
        from lilian.dock.qtaimmm_figs import options_figure
        o = options_figure("barres", {"n_max": 5, "cette_cle_nexiste_pas": 42})
        self.assertNotIn("cette_cle_nexiste_pas", o)
        self.assertEqual(5, o["n_max"])

    def test_le_panneau_se_construit_pour_chaque_figure(self):
        from lilian.ui.qtaimmm_window import ReglagesFigure
        from lilian.dock.qtaimmm_figs import OPTIONS_FIGURES
        for cle in self.FIGURES:
            d = ReglagesFigure(None, cle)
            try:
                self.assertEqual(len(OPTIONS_FIGURES[cle]), len(d.widgets),
                                 f"le panneau de « {cle} » n'a pas tous ses réglages")
                self.assertIn("Personnaliser", d.windowTitle())
                lues = d.options()
                for k in (o[0] for o in OPTIONS_FIGURES[cle]):
                    self.assertIn(k, lues)
            finally:
                d.close()

    def test_le_panneau_rend_ce_quon_lui_donne(self):
        from lilian.ui.qtaimmm_window import ReglagesFigure
        d = ReglagesFigure(None, "nci", {"s_max": 1.2, "bandes": False, "n_points": 5000})
        try:
            o = d.options()
            self.assertAlmostEqual(1.2, o["s_max"], places=3)
            self.assertFalse(o["bandes"])
            self.assertEqual(5000, o["n_points"])
        finally:
            d.close()

    def test_le_bouton_des_defauts_remet_les_defauts(self):
        from lilian.ui.qtaimmm_window import ReglagesFigure
        from lilian.dock.qtaimmm_figs import options_figure
        d = ReglagesFigure(None, "surface", {"iso": 0.2, "residus": False})
        try:
            d._defauts()
            self.assertEqual(options_figure("surface"), d.options())
        finally:
            d.close()

    def test_le_bouton_personnaliser_suit_la_figure_affichee(self):
        """C'était tout le défaut : il ouvrait le graphe quoi qu'il arrive."""
        src = (RACINE / "lilian" / "ui" / "qtaimmm_window.py").read_text(encoding="utf-8")
        i = src.index("def _personnaliser")
        bout = src[i:i + 2200]
        self.assertIn("self._cle_courante()", bout,
                      "le panneau ne regarde pas quelle figure est affichée")
        self.assertIn("ReglagesFigure(self, cle", bout)
        self.assertIn("refaire_figure(d, cle", bout)
        self.assertNotIn("ReglagesGraphe(self", bout)

    def test_refaire_une_figure_depose_ses_reglages(self):
        from lilian.ui import qtaim3d
        src = (RACINE / "lilian" / "ui" / "qtaim3d.py").read_text(encoding="utf-8")
        self.assertIn("def refaire_figure", src)
        self.assertIn('job["fig_opts"]', src)
        # Le graphe garde AUSSI l'ancien emplacement, pour les travaux déjà enregistrés.
        i = src.index("def refaire_figure")
        self.assertIn('job["opts"] = dict(opts)', src[i:i + 2000])
        for cle in self.FIGURES:
            if cle == "radar":
                continue
            self.assertIn(cle, qtaim3d.GROUPE_DE, f"« {cle} » n'a pas de groupe de travail")
            self.assertIn(cle, qtaim3d.FICHIER_DE, f"« {cle} » n'a pas de nom de fichier")

    def test_les_reglages_sont_relus_a_la_reouverture(self):
        """Rouvrir sur les valeurs d'origine défait le travail qu'on vient de faire."""
        src = (RACINE / "lilian" / "ui" / "qtaim3d.py").read_text(encoding="utf-8")
        self.assertIn("def reglages_enregistres", src)
        w = (RACINE / "lilian" / "ui" / "qtaimmm_window.py").read_text(encoding="utf-8")
        self.assertIn("reglages_enregistres(d, cle)", w)


class LesReglagesChangentVraimentLaFigure(unittest.TestCase):
    """Un réglage qui n'a aucun effet est pire que pas de réglage."""

    @classmethod
    def setUpClass(cls):
        from lilian.qm.orbitals import parse_molden
        from lilian.ui.cartes import plan_principal
        from lilian.dock import qtaimmm_figs as G
        cls.G = G
        cls.md = parse_molden((RACINE / "tests" / "data" / "water_pyscf.molden")
                              .read_text(encoding="utf-8"))
        P = np.asarray(cls.md.atoms, float)
        cls.cl = {"els": list(cls.md.els), "xyz": P,
                  "is_ligand": np.ones(len(cls.md.els), bool),
                  "n_lig": len(cls.md.els), "n_rec": 0, "n_cap": 0, "labels": []}
        cls.plane = plan_principal(P)
        cls.fields = G.plane_fields(cls.md, cls.plane, 2.5, 2.0, 70)
        cls.dossier = tempfile.mkdtemp()

    def _poids(self, nom, **kw):
        chemin = os.path.join(self.dossier, nom)
        return chemin, kw

    def test_les_bornes_changent_la_carte_de_densite(self):
        a = os.path.join(self.dossier, "d_a.png")
        b = os.path.join(self.dossier, "d_b.png")
        self.G.density_map(self.md, self.cl, self.plane, self.fields, a,
                           opts={"rho_lo": 1e-3, "rho_hi": 0.5})
        self.G.density_map(self.md, self.cl, self.plane, self.fields, b,
                           opts={"rho_lo": 1e-4, "rho_hi": 0.05})
        self.assertNotEqual(Path(a).read_bytes(), Path(b).read_bytes(),
                            "changer les bornes n'a rien changé à la carte")

    def test_masquer_les_etiquettes_change_la_carte(self):
        a = os.path.join(self.dossier, "e_a.png")
        b = os.path.join(self.dossier, "e_b.png")
        self.G.density_map(self.md, self.cl, self.plane, self.fields, a,
                           opts={"etiquettes": True})
        self.G.density_map(self.md, self.cl, self.plane, self.fields, b,
                           opts={"etiquettes": False})
        self.assertNotEqual(Path(a).read_bytes(), Path(b).read_bytes())

    def test_la_borne_du_laplacien_change_la_carte(self):
        a = os.path.join(self.dossier, "l_a.png")
        b = os.path.join(self.dossier, "l_b.png")
        self.G.laplacian_map(self.md, self.cl, self.plane, self.fields, a, opts={"lap_lim": 0.1})
        self.G.laplacian_map(self.md, self.cl, self.plane, self.fields, b, opts={"lap_lim": 2.0})
        self.assertNotEqual(Path(a).read_bytes(), Path(b).read_bytes())

    def test_le_contour_zero_peut_etre_retire(self):
        a = os.path.join(self.dossier, "z_a.png")
        b = os.path.join(self.dossier, "z_b.png")
        self.G.laplacian_map(self.md, self.cl, self.plane, self.fields, a,
                             opts={"lap_lim": 0.5, "zero": True})
        self.G.laplacian_map(self.md, self.cl, self.plane, self.fields, b,
                             opts={"lap_lim": 0.5, "zero": False})
        self.assertNotEqual(Path(a).read_bytes(), Path(b).read_bytes())

    def test_le_seuil_des_batons_ecarte_des_contacts(self):
        iface = [{"i_lig": 0, "i_rec": 1, "rho": 0.03, "E_espinosa_kcal": -5.0,
                  "allure_liaison_H": True, "distance": 2.1, "cp": 0},
                 {"i_lig": 1, "i_rec": 2, "rho": 0.01, "E_espinosa_kcal": -0.2,
                  "allure_liaison_H": False, "distance": 3.4, "cp": 1}]
        a = os.path.join(self.dossier, "b_a.png")
        b = os.path.join(self.dossier, "b_b.png")
        self.G.contacts_barres(iface, self.cl, a, opts={"seuil": 0.0})
        self.G.contacts_barres(iface, self.cl, b, opts={"seuil": 1.0})
        self.assertNotEqual(Path(a).read_bytes(), Path(b).read_bytes(),
                            "le seuil n'écarte rien")

    def test_le_tri_des_batons(self):
        from lilian.dock.qtaimmm_figs import options_figure
        self.assertEqual("energie", options_figure("barres")["tri"])
        self.assertEqual("ligand", options_figure("barres", {"tri": "ligand"})["tri"])

    def test_le_nci_respecte_ses_bornes(self):
        from lilian.dock.qtaimmm_figs import options_figure
        o = options_figure("nci", {"rho_max": 0.02, "s_max": 1.0, "n_points": 3000})
        self.assertEqual(0.02, o["rho_max"])
        self.assertEqual(1.0, o["s_max"])
        self.assertEqual(3000, o["n_points"])
        # et nci_points doit bien accepter ces bornes
        import inspect
        sig = inspect.signature(self.G.nci_points)
        for nom in ("rho_max", "s_max", "n_points"):
            self.assertIn(nom, sig.parameters, f"nci_points n'accepte pas « {nom} »")

    def test_la_surface_accepte_ses_reglages(self):
        import inspect
        sig = inspect.signature(self.G.density_surface)
        self.assertIn("opts", sig.parameters)
        src = inspect.getsource(self.G.density_surface)
        # Les réglages doivent l'emporter sur les paramètres, sinon ils paraissent sans effet.
        self.assertIn('iso = float(_o_surf["iso"])', src)
        self.assertIn('_o_surf["residus"]', src, "les noms de résidus ne sont pas réglables")

    def test_toutes_les_fonctions_de_figure_acceptent_opts(self):
        import inspect
        for nom in ("density_map", "laplacian_map", "deformation_map", "density_surface",
                    "contacts_barres", "correlation_rho_energie", "nci_diagram", "radar",
                    "qtaim_graph"):
            fn = getattr(self.G, nom)
            self.assertIn("opts", inspect.signature(fn).parameters,
                          f"{nom} n'accepte pas de réglages")


if __name__ == "__main__":
    unittest.main()
