"""Production des figures d'une pose, DANS UN PROCESSUS À PART.

Pourquoi un processus séparé plutôt qu'un simple try/except. Une campagne de docking QtaiM/MM s'est
terminée deux fois par la fermeture brutale du logiciel, juste après la topologie : aucune trace, aucun
message, la fenêtre disparaît. Ce n'est pas une exception Python — celles-ci sont déjà attrapées une par
une — mais un arrêt au niveau du système : dépassement mémoire sur une allocation, ou faute dans une
bibliothèque native. Les figures sont justement l'étape qui en fait le plus : grilles de densité de
plusieurs millions de points, images de 5 000 pixels de côté, et pour la carte de déformation des
densités atomiques de référence calculées par PySCF, dont le noyau est en C et dont le support de
Windows n'est pas officiel.

Tant que ce travail se fait dans le processus principal, n'importe laquelle de ces opérations peut
emporter le logiciel ET la campagne — c'est-à-dire plusieurs heures de calcul déjà faites et pas encore
écrites. Dans un processus à part, le pire qui puisse arriver est une pose sans figures, signalée comme
telle, et la campagne continue.

Le dialogue se fait par un fichier : un pickle en entrée, un JSON en sortie. Rien n'est partagé, et le
processus fils n'ouvre aucune fenêtre (plateforme Qt « offscreen »).
"""
import json
import os
import pickle
import sys
import traceback


#: Les figures, dans l'ordre où elles sont produites.
FIGURES = ["graphe", "barres", "correlation", "surface", "densite", "laplacien", "deformation",
           "nci"]

#: EN TROIS PROCESSUS, PAS UN SEUL. Tout faire dans un même fils coûtait tout dès qu'il tombait : sur
#: la campagne de l'utilisateur, un arrêt du système juste après le graphe a emporté les quatre autres
#: figures, qui n'avaient pourtant même pas commencé. Un processus par figure ferait relire le fichier
#: molden cinq fois ; trois groupes suffisent, car les trois cartes partagent leur grille de champs,
#: qui est la partie chère. Le graphe, qui ne coûte presque rien, est seul et passe donc toujours.
GROUPES = [("graphe", ["graphe", "barres", "correlation"]),
           ("surface", ["surface"]),
           ("cartes", ["densite", "laplacien", "deformation"]),
           # L'analyse NCI a son propre processus : elle échantillonne un volume et calcule des
           # hessiens, c'est la plus chère des figures, et il n'y a aucune raison qu'un incident de
           # sa part emporte les cartes.
           ("nci", ["nci"])]


def run_payload(path: str) -> int:
    """Lit le dossier de travail décrit par `path`, écrit les figures, puis le compte rendu. 0 si tout va bien."""
    with open(path, "rb") as f:
        job = pickle.load(f)

    # LA LANGUE VOYAGE AVEC LE TRAVAIL.
    #
    # Les figures sont dessinées ICI, dans un sous-processus, qui démarrait toujours dans la langue
    # par défaut. Les titres et les légendes PEINTS SUR les images restaient donc en français quelle
    # que soit la langue de l'interface — et une figure se télécharge pour être publiée, c'est-à-dire
    # que le français s'y retrouvait dans un article en anglais. Les dialogues, eux, étaient traduits
    # depuis longtemps : rien ne laissait deviner que les images suivaient un autre chemin.
    try:
        from lilian import i18n
        langue = str(job.get("lang") or "fr")
        if langue:
            i18n.set_lang(langue)
    except Exception:
        pass

    sortie = {"figures": {}, "echecs": []}

    def rendre_compte():
        """Écrit le compte rendu APRÈS CHAQUE FIGURE, et pas seulement à la fin.

        Le fils peut tomber au niveau du système (violation d'accès, code 3221225477) : aucune
        exception, aucun `finally`, rien. Tout ce qui était en mémoire est perdu — y compris les figures
        déjà écrites sur le disque, que le père ne saura plus retrouver. En réécrivant le compte rendu à
        chaque étape, une chute ne coûte que la figure en cours.
        """
        try:
            with open(path + ".out", "w", encoding="utf-8") as fo:
                json.dump(sortie, fo)
                fo.flush()
                os.fsync(fo.fileno())
        except Exception:
            pass

    try:
        # PAS de plateforme « offscreen » sous Windows. Le greffon offscreen n'y donne pas accès à la
        # base de polices du système : QPainter dessine alors chaque lettre en CARRÉ VIDE. C'est très
        # exactement ce qu'on voyait sur le graphe QTAIM produit par le fils, alors que le même code
        # donnait un texte correct dans la fenêtre. Peindre dans une QImage n'ouvre aucune fenêtre : la
        # plateforme native convient et ne montre rien.
        if sys.platform != "win32":
            os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        # Plusieurs bibliothèques natives du dossier des moteurs embarquent chacune leur exécution
        # OpenMP. Deux d'entre elles chargées dans un même processus se disputent le même espace et le
        # font tomber sans message. Cette variable est la sortie prévue par Intel pour ce cas.
        os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")
        from PySide6.QtGui import QGuiApplication
        if QGuiApplication.instance() is None:
            QGuiApplication(["lilian-figures"])
        import numpy as np
        from lilian.qm.orbitals import parse_molden
        from lilian.dock import qtaimmm_figs as G

        md = parse_molden(job["molden"])
        cl = job["cluster"]
        cl["xyz"] = np.asarray(cl["xyz"], float)
        cl["is_ligand"] = np.asarray(cl["is_ligand"], bool)
        cps, iface, sub = job["cps"], job["iface"], job["dir"]
        want, ech = job.get("want"), float(job.get("scale", 1.0))
        # RÉGLAGES PAR FIGURE. `job["opts"]` reste les réglages du graphe, pour que les travaux
        # enregistrés par une version précédente continuent de s'ouvrir ; `job["fig_opts"]` porte un
        # dictionnaire par figure. Une figure sans entrée garde ses valeurs par défaut.
        fo = job.get("fig_opts") or {}

        def ropt(nom):
            """Réglages de la figure `nom`, en reprenant l'ancien emplacement pour le graphe."""
            if nom == "graphe":
                base = dict(job.get("opts") or {})
                base.update(fo.get("graphe") or {})
                return base
            return fo.get(nom) or {}

        def essai(nom, fn):
            if want is not None and nom not in want:
                return
            try:
                got = fn()
                if got:
                    sortie["figures"][nom] = got if isinstance(got, str) else got.get("path", "")
            except Exception as e:
                sortie["echecs"].append([nom, "%s: %s" % (type(e).__name__, e)])
            rendre_compte()

        j = lambda n: os.path.join(sub, n)
        essai("graphe", lambda: G.qtaim_graph(cl, cps, iface, j("graphe_qtaim.png"), scale=ech,
                                              plane=job.get("plane"), opts=ropt("graphe")))
        if iface:
            essai("barres", lambda: G.contacts_barres(iface, cl, j("contacts_barres.png"),
                                                      scale=ech, opts=ropt("barres")))
            essai("correlation", lambda: G.correlation_rho_energie(
                iface, j("correlation_rho_energie.png"), scale=ech, opts=ropt("correlation")))
        # LA FIGURE NCI MANQUAIT SANS LAISSER DE TRACE.
        #
        # Elle était la seule à être gardée par un `if "nci" in want:` écrit à la main, au lieu de
        # passer par `essai`, qui filtre déjà sur `want`. Or `want` vaut None quand le travail ne
        # demande pas de liste — c'est-à-dire « toutes les figures » : `"nci" in None` lève alors une
        # TypeError. Et comme elle survenait AVANT l'appel à `essai`, elle échappait au try/except
        # qui consigne les échecs : le processus de la figure NCI mourait, aucun échec n'était
        # inscrit, et la galerie n'avait donc rien à signaler. La figure la plus attendue d'une étude
        # d'interface était absente, en silence, exactement dans le cas « produis tout ».
        #
        # Le filtre est rendu à `essai`, et le calcul des réglages passe dans la fonction différée,
        # pour qu'un réglage illisible soit lui aussi consigné comme un échec de CETTE figure.
        def _nci():
            onci = G.options_figure("nci", ropt("nci"))
            return G.nci_diagram(
                G.nci_points(md, cl, rho_max=float(onci["rho_max"]), s_max=float(onci["s_max"]),
                             n_points=int(onci["n_points"])),
                j("diagramme_nci.png"), scale=ech, opts=ropt("nci"))

        essai("nci", _nci)
        essai("surface", lambda: G.density_surface(md, cl, iface, cps, j("surface_densite.png"),
                                                   glb=j("surface_densite.glb"), scale=ech,
                                                   opts=ropt("surface")))
        if iface:
            plane = job["plane"] if job.get("plane_impose") and job.get("plane") \
                else G.contact_plane(cl, iface[0], cps)
            # Le cadrage, lui, suit le LIGAND : l'orientation vient du contact, l'étendue de la
            # molécule. Trois ronds dans un dégradé ne se lisent pas, même quand ils sont justes.
            cadre = G.cadre_ligand(cl, plane)
            plane = cadre["plane"]
            # Quel contact définit ce plan : sans cette phrase, la carte est une belle image dont on
            # ne sait pas ce qu'elle coupe.
            c0 = iface[0]
            lab = cl.get("labels") or []
            def _nom(i):
                i = int(i)
                if i < len(lab) and lab[i]:
                    return str(lab[i]).replace(":", " ")
                return "%s%d" % (cl["els"][i], i + 1)
            sous = "plan contenant le contact %s ⋯ %s et son point critique" % (_nom(c0["i_lig"]),
                                                                                _nom(c0["i_rec"]))
            # La résolution suit la taille, pour garder un pas comparable d'une pose à l'autre.
            nres = int(max(200, min(340, 240 * cadre["half_u"] / 3.2)))
            fields = G.plane_fields(md, plane, half_u=cadre["half_u"], half_v=cadre["half_v"], n=nres)
            essai("densite", lambda: G.density_map(md, cl, plane, fields, j("carte_densite.png"),
                                                   scale=ech, sous=sous, opts=ropt("densite")))
            essai("laplacien", lambda: G.laplacian_map(md, cl, plane, fields,
                                                       j("carte_laplacien.png"), scale=ech,
                                                       sous=sous, opts=ropt("laplacien")))
            essai("deformation", lambda: G.deformation_map(md, cl, plane, fields,
                                                           j("carte_deformation.png"),
                                                           basis=job.get("basis", "6-31G*"),
                                                           scale=ech, opts=ropt("deformation")))
    except Exception as e:
        sortie["echecs"].append(["*", "%s: %s\n%s" % (type(e).__name__, e, traceback.format_exc())])
    with open(path + ".out", "w", encoding="utf-8") as f:
        json.dump(sortie, f)
    return 0


if __name__ == "__main__":
    sys.exit(run_payload(sys.argv[1]))
