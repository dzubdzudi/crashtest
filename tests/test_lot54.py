"""Lot 54 : carte ESP et recherche d'état de transition au niveau GFN2-xTB.

Deux choses que xtb « ne savait pas faire », et qui n'étaient pas des limites de xtb :

* l'ESP demandait PySCF, dont les intégrales coûtent des minutes. Il suffit de la fonction d'onde
  Molden que xtb écrit déjà, et d'une convolution de Fourier pour le terme électronique ;
* l'optTS demandait PySCF alors que geomeTRIC, embarqué depuis toujours, sait chercher un point
  selle. Il manquait seulement un moteur pour faire parler les deux.

CE QUE CES TESTS VÉRIFIENT VRAIMENT. Une convolution de Fourier est facile à écrire et facile à
écrire faux — un facteur h³ oublié, un noyau mal replié, le terme central absent — et rien dans
l'image produite ne le dirait. Elle est donc comparée à une réponse ANALYTIQUE. De même, la
recherche d'état de transition est lancée sur une surface dont le col est connu exactement, avec un
faux xtb : on vérifie qu'elle y revient, et pas seulement qu'elle s'arrête quelque part.
"""
from __future__ import annotations

import copy
import math
import os
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from lilian.qm import xtb as X                                              # noqa: E402
from lilian.qm import xtb_esp as E                                          # noqa: E402
from lilian.qm import xtb_ts as T                                           # noqa: E402
from lilian.qm.orbitals import parse_molden                                 # noqa: E402

MOLDEN = RACINE / "tests" / "data" / "water_pyscf.molden"


def _md_tous_electrons():
    return parse_molden(MOLDEN.read_text(encoding="utf-8"))


def _md_valence():
    """Une densité de VALENCE fabriquée depuis l'eau : on retire l'orbitale de cœur.

    C'est la forme de ce que xtb écrit — huit électrons de valence, aucun électron de cœur — et
    c'est sur cette forme-là que la méthode doit être exacte."""
    md = copy.deepcopy(_md_tous_electrons())
    occupees = [i for i, o in enumerate(md.orbs) if o.occ > 0]
    md.orbs[occupees[0]].occ = 0.0            # la plus basse : le 1s de l'oxygène
    return md


class LaConvolutionEstJuste(unittest.TestCase):
    """∫ρ/|r−r'| par transformée de Fourier, comparé à une réponse qu'on connaît."""

    def test_contre_une_charge_gaussienne(self):
        """ρ = q(α/π)^{3/2}e^{−αr²} donne V = q·erf(√α r)/r, exactement.

        L'écart doit être celui de la DISCRÉTISATION, donc petit et décroissant quand la grille
        s'affine. Un facteur oublié donnerait un écart constant, ou pire, proportionnel.
        """
        ecarts = []
        for n, demi, alpha in ((48, 6.0, 1.0), (64, 8.0, 0.4), (96, 10.0, 0.4)):
            pas = 2 * demi / (n - 1)
            ax = -demi + np.arange(n) * pas
            Xg, Yg, Zg = np.meshgrid(ax, ax, ax, indexing="ij")
            R = np.sqrt(Xg ** 2 + Yg ** 2 + Zg ** 2)
            rho = (alpha / math.pi) ** 1.5 * np.exp(-alpha * R ** 2)
            charge = float(rho.sum()) * pas ** 3
            self.assertAlmostEqual(1.0, charge, places=3, msg="la grille ne porte pas la charge")
            V = E.potentiel_electronique(rho, pas)
            Vex = E.potentiel_gaussienne_exact(R, alpha, q=1.0)
            m = (R > 1.0) & (R < demi * 0.7)
            rel = float((np.abs(V[m] - Vex[m]) / np.maximum(np.abs(Vex[m]), 1e-12)).max())
            ecarts.append(rel)
            self.assertLess(rel, 0.01, f"écart de {100*rel:.2f} % sur la grille n={n}")
        self.assertLessEqual(ecarts[-1], ecarts[0] + 1e-6,
                             "l'écart doit décroître quand la grille s'affine ; sinon ce n'est pas "
                             "une erreur de discrétisation mais une erreur de formule")

    def test_le_terme_central_est_present(self):
        """Au point r = 0, 1/r diverge mais son intégrale sur la maille ne diverge pas. Sans ce
        terme, chaque point ignorerait sa propre charge et le potentiel serait sous-estimé partout,
        d'autant plus que la grille est fine — l'inverse de ce qu'on attend."""
        K = E._noyau_inverse_r((8, 8, 8), 0.25)
        self.assertAlmostEqual(E.AUTO_CUBE / 0.25, float(K[0, 0, 0]), places=6)
        self.assertGreater(K[0, 0, 0], K[1, 0, 0], "le terme central doit dominer ses voisins")

    def test_le_noyau_est_replie(self):
        """Sans repliement, le potentiel d'un bord ressortirait sur le bord opposé : une molécule
        aurait un halo du mauvais côté de la boîte."""
        K = E._noyau_inverse_r((8, 8, 8), 0.25)
        self.assertEqual((16, 16, 16), K.shape, "la grille doit être doublée")
        # La distance repliée est symétrique : K[1] et K[-1] voient le même voisin.
        self.assertAlmostEqual(float(K[1, 0, 0]), float(K[-1, 0, 0]), places=12)

    def test_contre_une_sommation_directe(self):
        """Sur une vraie densité moléculaire, la convolution doit rendre EXACTEMENT ce que rendrait
        la somme Σ_j ρ_j K(r_i − r_j) h³, qui est sa définition."""
        md = _md_valence()
        o, h, d = E.grille_cube(np.asarray(md.atoms, float), 40, 3.0)
        from lilian.qm import qtaim
        pts = E.points_de(o, h, d)
        rho = qtaim.density(md, pts * E.BOHR).reshape(d)
        V = E.potentiel_electronique(rho, h)
        rng = np.random.default_rng(0)
        plat = rho.ravel()
        for _ in range(6):
            i = int(rng.integers(0, len(pts)))
            dd = np.linalg.norm(pts - pts[i], axis=1)
            k = np.where(dd < 1e-12, E.AUTO_CUBE / h, 1.0 / np.maximum(dd, 1e-30))
            attendu = float((plat * k).sum()) * h ** 3
            self.assertAlmostEqual(attendu, float(V.ravel()[i]), places=7)


class LesChargesDeCoeur(unittest.TestCase):
    """Le piège de la densité de valence : employer Z donnerait une molécule massivement positive."""

    def test_valence_et_tous_electrons_different(self):
        self.assertEqual(6.0, E.charges_de_coeur(["O"], valence=True)[0])
        self.assertEqual(8.0, E.charges_de_coeur(["O"], valence=False)[0])
        self.assertEqual(1.0, E.charges_de_coeur(["H"], valence=True)[0])

    def test_la_densite_de_valence_est_reconnue(self):
        self.assertFalse(E.est_valence(_md_tous_electrons()))
        self.assertTrue(E.est_valence(_md_valence()))

    def test_la_table_saccorde_au_fichier(self):
        for md in (_md_tous_electrons(), _md_valence()):
            ok, pourquoi = E.verifier_valence(md)
            self.assertTrue(ok, pourquoi)

    def test_un_element_hors_table_est_refuse(self):
        """Mieux vaut une carte refusée qu'une carte dont un atome serait neutre sans qu'on le
        sache."""
        md = copy.deepcopy(_md_valence())
        md.els = ["Og"] + list(md.els[1:])
        ok, pourquoi = E.verifier_valence(md)
        self.assertFalse(ok)
        self.assertIn("Og", pourquoi)

    def test_la_table_de_valence_suit_les_groupes(self):
        """Pour le bloc principal, les électrons de valence de GFN2 sont le numéro de groupe."""
        for el, attendu in (("C", 4), ("N", 5), ("O", 6), ("F", 7), ("S", 6), ("Cl", 7),
                            ("Br", 7), ("I", 7), ("Zn", 12), ("Fe", 8)):
            self.assertEqual(attendu, E.VALENCE[el], el)


class LaCarteEsp(unittest.TestCase):
    """Le produit fini : deux grilles, dans le format que l'affichage attend déjà."""

    @classmethod
    def setUpClass(cls):
        cls.carte = E.carte_esp(_md_valence(), n_pot=48, n_rho=48, marge=3.0)

    def test_le_format_est_celui_de_pyscf(self):
        """L'affichage, l'échelle de couleurs, les extrêmes et l'export 600 dpi doivent fonctionner
        sans rien changer : le descripteur doit donc avoir les mêmes clés."""
        for cle in ("dims", "origin", "step", "pot_dims", "pot_origin", "pot_step",
                    "n_points", "pot_min", "pot_max"):
            self.assertIn(cle, self.carte, cle)
        self.assertEqual(3, len(self.carte["dims"]))
        self.assertEqual(tuple(self.carte["dims"]), self.carte["rho"].shape)
        self.assertEqual(tuple(self.carte["pot_dims"]), self.carte["pot"].shape)

    def test_la_densite_integre_au_bon_nombre_delectrons(self):
        """Sur une densité de VALENCE, la grille capture presque tout : c'est ce qui rend la méthode
        applicable. Sur une densité tous électrons, le pic au noyau est raté — mesuré, 9 % de perte —
        et c'est pourquoi PySCF passe par des intégrales analytiques plutôt que par une grille."""
        ecart = abs(self.carte["n_electrons_grille"] - self.carte["n_electrons"])
        self.assertLess(ecart / self.carte["n_electrons"], 0.03,
                        "la grille perd trop de densité")

    def test_les_valeurs_sont_physiquement_sensees(self):
        """Sur l'eau : négatif du côté des doublets, positif du côté des hydrogènes, et une étendue
        de l'ordre de la dizaine de kcal/mol sur la surface."""
        kcal = 627.5094740631
        self.assertLess(self.carte["pot_min"] * kcal, 0.0, "aucune région négative")
        self.assertGreater(self.carte["pot_max"] * kcal, 0.0, "aucune région positive")

    def test_une_densite_tous_electrons_est_signalee(self):
        """Elle n'est pas refusée — la carte reste utilisable — mais l'écart doit être mesuré et
        écrit, pas tu."""
        dits = []
        c = E.carte_esp(_md_tous_electrons(), n_pot=40, n_rho=40, marge=3.0,
                        log=lambda s: dits.append(s))
        self.assertFalse(c["valence"])
        self.assertTrue(any("tous électrons" in s for s in dits))
        self.assertTrue(any("intégrale de la densité" in s for s in dits))

    def test_ecrire_depose_les_grilles(self):
        d = Path(tempfile.mkdtemp())
        desc = E.ecrire(d, self.carte)
        self.assertTrue((d / "esp_rho.npy").exists())
        self.assertTrue((d / "esp_pot.npy").exists())
        self.assertEqual("esp_rho.npy", desc["rho_file"])
        self.assertNotIn("rho", desc, "les tableaux ne doivent pas rester dans le descripteur")
        relu = np.load(d / "esp_pot.npy")
        self.assertEqual(tuple(self.carte["pot_dims"]), relu.shape)

    def test_le_pas_est_le_meme_dans_les_trois_directions(self):
        """Un pas qui varierait selon l'axe donnerait une surface étirée, et toute distance lue
        dessus serait fausse."""
        o, h, d = E.grille_cube(np.array([[0.0, 0.0, 0.0], [3.0, 1.0, 0.5]]), 40, 3.0)
        self.assertIsInstance(h, float)
        pts = E.points_de(o, h, d)
        for k in range(3):
            uniques = np.unique(np.round(pts[:, k], 9))
            if len(uniques) > 1:
                self.assertAlmostEqual(h, float(np.diff(uniques).min()), places=9)


# ===================================================================================================
#  État de transition
# ===================================================================================================
#: Une surface analytique à trois atomes dont le col est connu exactement.
#:
#: E = a(d12−D12)² + a(d23−D23)² − b(d13−D13)². En coordonnées (d12, d23, d13) — qui sont bien trois
#: coordonnées indépendantes pour trois atomes — la hessienne vaut diag(2a, 2a, −2b) : UN mode
#: négatif, donc d = D est un point selle d'ordre un, et on en connaît la position.
_D = {"12": 2.00, "23": 2.00, "13": 3.40}
_A, _B = 0.30, 0.10


def _energie_gradient(xb):
    x = np.asarray(xb, float).reshape(-1, 3)
    paires = {"12": (0, 1), "23": (1, 2), "13": (0, 2)}
    poids = {"12": _A, "23": _A, "13": -_B}
    e = 0.0
    g = np.zeros_like(x)
    for cle, (i, j) in paires.items():
        v = x[i] - x[j]
        d = float(np.linalg.norm(v))
        w = poids[cle]
        e += w * (d - _D[cle]) ** 2
        u = v / max(d, 1e-12)
        g[i] += 2.0 * w * (d - _D[cle]) * u
        g[j] -= 2.0 * w * (d - _D[cle]) * u
    return e, g.ravel()


def _triangle(d12, d23, d13):
    cx = (d12 ** 2 + d13 ** 2 - d23 ** 2) / (2 * d12)
    cy = math.sqrt(max(d13 ** 2 - cx ** 2, 1e-12))
    return np.array([[0.0, 0.0, 0.0], [d12, 0.0, 0.0], [cx, cy, 0.0]])


class _FauxXtb:
    """Remplace `xtb.run` par la surface analytique. Compte les appels."""

    def __init__(self):
        self.appels = 0
        self._vrai = X.run

    def __enter__(self):
        X.run = self._faux
        return self

    def __exit__(self, *a):
        X.run = self._vrai

    def _faux(self, workdir, args, xyz_text, files=None, cores=1, log=None, cancel=None,
              holder=None, tick=None):
        self.appels += 1
        workdir = Path(workdir)
        workdir.mkdir(parents=True, exist_ok=True)
        lignes = xyz_text.strip().splitlines()
        n = int(lignes[0])
        els, xyz = [], []
        for l in lignes[2:2 + n]:
            p = l.split()
            els.append(p[0])
            xyz.append([float(v) for v in p[1:4]])
        xb = (np.asarray(xyz, float) / T.BOHR).ravel()
        e, g = _energie_gradient(xb)
        out = ["$grad          cartesian gradients",
               "  cycle =      1    SCF energy =  %18.10f   |dE/dxyz| = %12.6f"
               % (e, float(np.linalg.norm(g)))]
        for el, r in zip(els, xb.reshape(-1, 3)):
            out.append("  %18.14f %18.14f %18.14f      %s" % (r[0], r[1], r[2], el))
        for gr in g.reshape(-1, 3):
            out.append("  %18.10E %18.10E %18.10E" % (gr[0], gr[1], gr[2]))
        out.append("$end")
        (workdir / "gradient").write_text("\n".join(out) + "\n", encoding="utf-8")

        class R:
            code = 0
            out = ""
        return R()


class LeLecteurDeGradient(unittest.TestCase):
    """Le format Turbomole : les atomes et les dérivées ont le même nombre de lignes, et la seule
    façon de les distinguer est que les lignes d'atomes finissent par un symbole chimique."""

    TEXTE = ("$grad          cartesian gradients\n"
             "  cycle =      1    SCF energy =    -5.0705923928   |dE/dxyz| =  0.012345\n"
             "      0.00000000000000      0.00000000000000      0.22109000000000      O\n"
             "      0.00000000000000      1.43052000000000     -0.88623000000000      H\n"
             "      0.00000000000000     -1.43052000000000     -0.88623000000000      H\n"
             "  -0.1234567890E-02   0.0000000000E+00  -0.9012345678E-03\n"
             "   0.5678000000E-03   0.1111000000E-02   0.4506000000E-03\n"
             "  -0.5678000000E-03  -0.1111000000E-02   0.4506000000E-03\n"
             "$end\n")

    def test_energie_et_gradient(self):
        e, g = T.lire_gradient(self.TEXTE)
        self.assertAlmostEqual(-5.0705923928, e, places=9)
        self.assertEqual(9, len(g))
        self.assertAlmostEqual(-0.001234567890, g[0], places=12)

    def test_les_atomes_ne_sont_pas_pris_pour_des_derivees(self):
        """Trois atomes donnent neuf dérivées, pas dix-huit."""
        _e, g = T.lire_gradient(self.TEXTE)
        self.assertEqual(9, len(g))

    def test_un_fichier_sans_energie_est_refuse(self):
        with self.assertRaises(ValueError):
            T.lire_gradient(self.TEXTE.replace("SCF energy =    -5.0705923928", "x"))

    def test_un_fichier_sans_derivees_est_refuse(self):
        with self.assertRaises(ValueError):
            T.lire_gradient("$grad\n  cycle = 1    SCF energy = -1.0   |dE/dxyz| = 0\n$end\n")

    def test_un_compte_incoherent_est_refuse(self):
        mauvais = self.TEXTE.replace("  -0.5678000000E-03  -0.1111000000E-02   0.4506000000E-03\n", "")
        with self.assertRaises(ValueError):
            T.lire_gradient(mauvais)


class LaRechercheDeCol(unittest.TestCase):
    """Le test qui compte : la recherche revient-elle au col qu'on connaît ?"""

    def test_elle_retrouve_le_col_exact(self):
        col = _triangle(_D["12"], _D["23"], _D["13"])
        rng = np.random.default_rng(3)
        depart = (col + rng.normal(0, 0.08, col.shape)) * T.BOHR
        with _FauxXtb() as faux:
            res = T.chercher_ts(["H", "H", "H"], depart, X.XtbSettings(level="--gfn 2"),
                                Path(tempfile.mkdtemp()), maxiter=200)
        self.assertTrue(res["ok"], res["message"])
        P = np.asarray(res["xyz"], float) / T.BOHR

        def dd(i, j):
            return float(np.linalg.norm(P[i] - P[j]))

        for (i, j), cle in (((0, 1), "12"), ((1, 2), "23"), ((0, 2), "13")):
            self.assertAlmostEqual(_D[cle], dd(i, j), places=3,
                                   msg="distance %s : %.5f au lieu de %.5f"
                                       % (cle, dd(i, j), _D[cle]))
        self.assertGreater(faux.appels, 6 * 3, "la hessienne de départ coûte 6N gradients")

    def test_le_point_trouve_est_bien_un_col_dordre_un(self):
        """Converger ne suffit pas : il faut UNE valeur propre négative, pas zéro ni deux."""
        col = _triangle(_D["12"], _D["23"], _D["13"])
        rng = np.random.default_rng(3)
        depart = (col + rng.normal(0, 0.08, col.shape)) * T.BOHR
        with _FauxXtb():
            res = T.chercher_ts(["H", "H", "H"], depart, X.XtbSettings(),
                                Path(tempfile.mkdtemp()), maxiter=200)
        xb = (np.asarray(res["xyz"], float) / T.BOHR).ravel()
        h = 1e-4
        H = np.zeros((len(xb), len(xb)))
        for i in range(len(xb)):
            xp = xb.copy(); xp[i] += h
            xm = xb.copy(); xm[i] -= h
            H[i] = (_energie_gradient(xp)[1] - _energie_gradient(xm)[1]) / (2 * h)
        w = np.linalg.eigvalsh(0.5 * (H + H.T))
        # Six modes sont les translations et les rotations : ils valent zéro à la précision des
        # différences finies, d'où un seuil franc plutôt que 1e-6.
        internes = w[np.abs(w) > 1e-3]
        self.assertEqual(1, int((internes < 0).sum()),
                         "valeurs propres internes : %s" % np.round(internes, 5))

    def test_un_moteur_qui_echoue_ne_plante_pas(self):
        """Un xtb absent ou un gradient illisible doivent donner un résultat en échec, pas une
        exception qui remonte jusqu'à l'interface."""
        vrai = X.run

        class R:
            code = 1
            out = "xtb est absent"

        X.run = lambda *a, **k: R()
        try:
            res = T.chercher_ts(["H", "H", "H"], _triangle(2.0, 2.0, 3.4) * T.BOHR,
                                X.XtbSettings(), Path(tempfile.mkdtemp()), maxiter=5)
        finally:
            X.run = vrai
        self.assertFalse(res["ok"])
        self.assertIn("message", res)

    def test_une_hessienne_inconnue_est_refusee(self):
        with self.assertRaises(ValueError):
            T.chercher_ts(["H", "H", "H"], _triangle(2.0, 2.0, 3.4) * T.BOHR, X.XtbSettings(),
                          Path(tempfile.mkdtemp()), hessienne="n-importe-quoi")

    def test_une_direction_dirc_inconnue_est_refusee(self):
        with self.assertRaises(ValueError):
            T.descendre_irc(["H", "H", "H"], _triangle(2.0, 2.0, 3.4) * T.BOHR, X.XtbSettings(),
                            Path(tempfile.mkdtemp()), direction="de-cote")


class LeCatalogueEstAJour(unittest.TestCase):
    """Les deux mots-clés annonçaient « indisponible en semi-empirique ». Ils le sont désormais."""

    def test_esp_et_optts_ne_demandent_plus_pyscf(self):
        from lilian.qm.catalog import KEYWORDS
        par_cle = {k.key: k for k in KEYWORDS}
        for cle in ("esp", "optts"):
            self.assertFalse(getattr(par_cle[cle], "needs_pyscf", False),
                             "« %s » demande encore PySCF" % cle)

    def test_la_rmn_et_la_tddft_en_demandent_toujours(self):
        """Elles, xtb ne sait vraiment pas les faire : le dire reste juste."""
        from lilian.qm.catalog import KEYWORDS
        par_cle = {k.key: k for k in KEYWORDS}
        for cle in ("nmr", "tddft"):
            self.assertTrue(getattr(par_cle[cle], "needs_pyscf", False), cle)

    def test_le_texte_ne_dit_plus_indisponible(self):
        from lilian.qm.catalog import KEYWORDS
        par_cle = {k.key: k for k in KEYWORDS}
        self.assertNotIn("Indisponible en semi-empirique", par_cle["esp"].note)
        self.assertIn("GFN2", par_cle["esp"].note, "le texte doit dire que c'est désormais possible")
        self.assertIn("GFN2", par_cle["optts"].note)

    def test_le_panneau_sait_router_les_deux(self):
        src = (RACINE / "lilian" / "ui" / "calc_panel.py").read_text(encoding="utf-8")
        i = src.index("TRADUCTION DES MOTS-CLÉS VERS CE QUE xtb SAIT FAIRE")
        bloc = src[i:src.index("fn = table.get(self.task)", i)]
        for cle in ("esp", "esp_opt", "optts", "optts_freq"):
            self.assertIn('"%s"' % cle, bloc, "« %s » n'est pas routé" % cle)

    def test_les_taches_existent(self):
        from lilian.qm import tasks
        self.assertTrue(callable(tasks.xtb_esp))
        self.assertTrue(callable(tasks.xtb_optts))

    def test_le_message_derreur_est_a_jour(self):
        """Il annonçait que l'ESP et les états de transition demandent PySCF : c'est faux
        maintenant, et un message faux envoie l'utilisateur dans le mur."""
        src = (RACINE / "lilian" / "ui" / "calc_panel.py").read_text(encoding="utf-8")
        i = src.index("xtb ne sait pas faire")
        bout = src[i:i + 500]
        self.assertNotIn("les états de transition, la RMN, l'ESP", bout)
        self.assertIn("carte ESP", bout)


if __name__ == "__main__":
    unittest.main()
