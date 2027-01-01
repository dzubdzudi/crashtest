"""Onglet Info : ce que Lilian est, ce qu'elle contient, et comment elle fait chaque chose.

Cinq sous-onglets, et la raison de chacun :

* **Infos** — la carte d'identité : version, licence, état des moteurs, logiciels embarqués avec
  leur version. Ce qu'on vient chercher quand on se demande « qu'est-ce que j'ai installé ? ».
* **Détails** — comment chaque méthode marche, dans quelles unités, et comment vérifier son
  résultat. C'est le sous-onglet le plus long, et c'est voulu : un résultat qu'on ne peut pas
  refaire ailleurs ne vaut rien.
* **Crédits** — qui a écrit quoi, sous quelle licence, avec quoi le citer et où en trouver la
  source. Le journal des versions n'y est PLUS : il encombrait la seule page qui doit rester
  lisible quand on cherche une référence à mettre dans un article.
* **Journal** — l'historique des versions, à sa place à lui.
* **Moteurs** — l'état réel du dossier `engines`, les versions lues sur le disque et le
  diagnostic. C'était une fenêtre à part dans le menu DFT, ce qui n'avait pas de sens : on n'y va
  pas pour calculer.

Les versions affichées dans « Infos » sont celles que déclare la table des logiciels, remplacées
par les versions RÉELLEMENT installées dès que leur lecture revient — elle se fait dans un fil, car
elle lance le python des moteurs et prend une seconde ou deux.
"""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QDialog, QHBoxLayout, QPushButton, QTabWidget, QTextBrowser,
                               QVBoxLayout, QWidget)

from lilian import AUTHOR, __version__
from lilian.i18n import t
from lilian.changelog import (SOFTWARE, auteurs_de, licence_de, nom_de,
                              reference_de, role_de)
from lilian.ui.details import details_html
from lilian.ui.engines_dialog import CheckThread, PanneauMoteurs

def _tr(s):
    """Traduit un MODÈLE de texte avant que ses valeurs n'y entrent.

    Formaté d'abord, un message ne correspond plus à aucune entrée du dictionnaire et reste dans
    sa langue d'origine. C'est ainsi qu'une interface se retrouve à moitié traduite sans que rien
    ne le signale.
    """
    from lilian.traduction import tr_texte
    return tr_texte(str(s)) if s else s


#: Logiciels mis en avant dans « Infos ». La liste complète est dans « Crédits » ; celle-ci ne garde
#: que ceux qui font le travail scientifique, pour que la page reste lisible. Les noms doivent
#: correspondre à ceux de la table SOFTWARE : un test le vérifie.
EN_AVANT = ("RDKit", "xtb", "PySCF", "AutoDock Vina", "smina", "OpenMM", "Meeko", "PDBFixer",
            "MDTraj", "simple-dftd3", "geomeTRIC", "Open Babel", "OpenFF Toolkit",
            "Qt for Python (PySide6)", "NumPy", "SciPy")

#: Correspondance entre un nom de la table et la clé que `manager.versions()` emploie. Sans elle,
#: les versions réelles ne se rattachent à rien.
# Nom affiché -> clé rendue par `manager.versions()`. Un nom absent de cette table affiche la
# version DÉCLARÉE, et « ? » quand elle vaut « voir Info » : c'est ainsi que PySide6 montrait « ? »,
# faute d'entrée ici. `tests/test_lot56.py` vérifie que chaque logiciel mis en avant a sa clé.
CLES_VERSION = {"RDKit": "rdkit", "xtb": "xtb", "PySCF": "pyscf", "OpenMM": "openmm",
                "psutil": "psutil",
                "Meeko": "meeko", "PDBFixer": "pdbfixer", "MDTraj": "mdtraj",
                "simple-dftd3": "dftd3", "geomeTRIC": "geometric", "NumPy": "numpy",
                "SciPy": "scipy", "AutoDock Vina": "vina", "smina": "smina",
                "Open Babel": "openbabel", "OpenFF Toolkit": "openff.toolkit",
                "Qt for Python (PySide6)": "PySide6",
                # Ceux-ci manquaient : faute de clé, le tableau n'avait RIEN à lire et affichait
                # « ? » pour des paquets parfaitement installés.
                "OpenFF Interchange": "openff.interchange", "OpenFF NAGL": "openff.nagl",
                "openmmforcefields": "openmmforcefields", "lxml": "lxml", "TinyDB": "tinydb",
                "validators": "validators", "importlib_resources": "importlib_resources",
                "pyscf-properties": "pyscf_properties"}

#: Les composants qui n'ONT PAS de version d'exécution, et pourquoi. Afficher « ? » pour eux était
#: trompeur : « ? » veut dire « le numéro n'a pas pu être lu », donc un défaut à chercher, alors
#: qu'ici il n'y a rien à lire. Un outil de compilation n'est plus là quand le logiciel tourne, et
#: une fonction de score compilée dans smina n'a pas de numéro à elle.
#: L'anglais est écrit en premier, par convention.
SANS_VERSION = {
    "PyInstaller": ("build tool (not present at run time)",
                    "outil de compilation (absent à l'exécution)"),
    "Inno Setup": ("build tool (not present at run time)",
                   "outil de compilation (absent à l'exécution)"),
    "micromamba / conda-forge": ("build tool (not present at run time)",
                                 "outil de compilation (absent à l'exécution)"),
    "Vinardo (fonction de score)": ("compiled into smina, no version of its own",
                                    "compilée dans smina, sans version propre"),
    "Vinardo (scoring function)": ("compiled into smina, no version of its own",
                                   "compilée dans smina, sans version propre"),
}


def _echappe(s: str) -> str:
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _en() -> bool:
    from lilian import i18n
    return i18n.lang() == "en"


def _d(en_txt: str, fr_txt: str) -> str:
    """Le texte dans la langue courante. L'anglais est écrit en premier, par convention."""
    return en_txt if _en() else fr_txt


def table_logiciels(versions=None, complet: bool = False) -> str:
    """Tableau des logiciels tiers, tiré de la table SOFTWARE.

    `versions` est le relevé des versions réellement installées, quand il est disponible : il
    l'emporte sur la version déclarée, parce que c'est lui qui dit la vérité sur CETTE
    installation — et c'est cette version-là qu'il faut écrire dans un article.
    """
    versions = versions or {}
    lignes = SOFTWARE if complet else [s for s in SOFTWARE if s.name in EN_AVANT]
    if complet:
        lignes = sorted(lignes, key=lambda s: s.name.lower())
    else:
        rang = {n: i for i, n in enumerate(EN_AVANT)}
        lignes = sorted(lignes, key=lambda s: rang.get(s.name, 99))
    out = ["<table cellspacing='0' cellpadding='4' border='0'>"]
    th = ("Software", "Version", "License", "Authors", "Role in Lilian", "Source") if _en() else \
         ("Logiciel", "Version", "Licence", "Auteurs", "Rôle dans Lilian", "Source")
    if complet:
        out.append("<tr style='background:#eef1f5'>"
                   + "".join("<th align='left'>%s</th>" % x for x in th) + "</tr>")
    else:
        out.append("<tr style='background:#eef1f5'>"
                   + "".join("<th align='left'>%s</th>" % x for x in (th[0], th[1], th[2], th[4]))
                   + "</tr>")
    for i, s in enumerate(lignes):
        reelle = versions.get(CLES_VERSION.get(s.name, ""))
        if reelle and reelle.upper() != "ABSENT":
            ver = f"<b>{_echappe(reelle)}</b>"
        elif s.name in SANS_VERSION:
            ver = "<i>%s</i>" % _echappe(_d(*SANS_VERSION[s.name]))
        elif reelle and reelle.upper() == "ABSENT":
            # Le paquet n'a pas pu être lu DANS le Python des moteurs. Le dire franchement vaut
            # mieux qu'un « ? » : cela nomme l'endroit où regarder.
            ver = "<i>%s</i>" % _echappe(_d("not found in the engines", "introuvable dans les moteurs"))
        else:
            ver = _echappe(s.version if s.version not in ("voir Info", "—") else "?")
        fond = "#f7f8fa" if i % 2 else "#ffffff"
        if complet:
            # LA RÉFÉRENCE PLUTÔT QU'UN LIEN.
            #
            # La colonne portait un lien « source » vers un dépôt. Or ce qu'on vient chercher dans
            # un tableau de crédits, c'est CE QU'ON DOIT CITER : un article a un auteur, une revue
            # et une année, qui se recopient dans une bibliographie ; une adresse de dépôt, non —
            # elle change, et elle ne se cite pas. L'adresse ne reste donc que lorsqu'il n'existe
            # aucun article, et elle est alors écrite en clair, pour qu'on puisse la recopier.
            src = _echappe(reference_de(s, _en()) or s.source or "—")
            out.append(f"<tr style='background:{fond}'><td><b>{_echappe(nom_de(s, _en()))}</b></td>"
                       f"<td>{ver}</td><td>{_echappe(licence_de(s, _en()))}</td>"
                       f"<td>{_echappe(auteurs_de(s, _en()))}</td>"
                       f"<td>{_echappe(role_de(s, _en()))}</td>"
                       f"<td>{src}</td></tr>")
        else:
            out.append(f"<tr style='background:{fond}'><td><b>{_echappe(nom_de(s, _en()))}</b></td>"
                       f"<td>{ver}</td><td>{_echappe(licence_de(s, _en()))}</td>"
                       f"<td>{_echappe(role_de(s, _en()))}</td></tr>")
    out.append("</table>")
    return "".join(out)


def _liste_des_morceaux(langue: str) -> str:
    """Chaque pièce, son auteur, son année, et ce que la réduction contient.

    Nommer les œuvres une par une n'est pas une politesse : l'utilisateur a demandé que les
    créateurs de tout ce qui sert soient cités correctement, et une réduction de quelques mesures
    reste l'œuvre de celui qui l'a écrite.
    """
    from lilian import ambiance
    lignes = []
    for m in ambiance.liste():
        from lilian.traduction import tr_texte
        titre = tr_texte(m.titre) if langue == "en" else m.titre
        quoi = tr_texte(m.quoi) if langue == "en" else m.quoi
        # L'INTERPRÈTE EST CITÉ À PART DU COMPOSITEUR, quand le morceau est livré joué plutôt
        # que calculé. Ce sont deux travaux distincts : Mozart a écrit le Lacrimosa en 1791,
        # d'autres l'ont joué en 1956. Ne nommer que le compositeur ferait disparaître des
        # musiciens derrière un fichier, ce qui est exactement ce que la règle de citation de ce
        # logiciel interdit.
        joue = ""
        if getattr(m, "enregistrement", "") and getattr(m, "interpretes", ""):
            interpretes = (tr_texte(m.interpretes) if langue == "en" else m.interpretes)
            joue = " <i>%s</i> %s." % (
                _d("Recording played as is:", "Enregistrement joué tel quel :"), interpretes)
        lignes.append("<li><b>%s</b> — %s, %d. %s%s</li>"
                      % (titre, m.compositeur, m.annee, quoi, joue))
    return "<ul>" + "".join(lignes) + "</ul>"


def credits_html(versions=None) -> str:
    """Page « Crédits » : tous les logiciels, leurs auteurs, leurs licences et quoi citer.

    SANS LE JOURNAL DES VERSIONS. Les deux cohabitaient, et chercher une référence à mettre dans un
    article obligeait à traverser tout l'historique des corrections.
    """
    refs = [s for s in sorted(SOFTWARE, key=lambda x: x.name.lower())
            if s.reference and not s.reference.startswith("http")]
    liste = "".join(f"<li><b>{_echappe(nom_de(s, _en()))}</b> — {_echappe(reference_de(s, _en()))}</li>" for s in refs)
    if _en():
        return (
            "<h2>Credits</h2>"
            f"<p>Lilian is written by <b>{_echappe(AUTHOR)}</b> and its code is under the <b>MIT</b> "
            "license. It computes nothing itself: all the scientific work is done by the programs "
            "below, written by other people, each of which stays under its own license.</p>"
            "<p>The versions in <b>bold</b> are those actually installed on this machine, read from "
            "the engines folder. Those are the ones to put in a paper: a declared version is not an "
            "installed version.</p>"
            + table_logiciels(versions, complet=True)
            + "<h3>References to cite</h3>"
            "<p>Using one of these programs for published work carries an obligation to cite it. The "
            "references are reproduced here so they can be copied without leaving Lilian.</p>"
            f"<ul>{liste}</ul>"
            "<h3>Licenses</h3>"
            "<p>Only two components carry a strong copyleft — <b>smina</b> and <b>Open Babel</b>, both "
            "GPL-2.0 — and they come as a pair: smina reads chemical formats by linking against Open "
            "Babel. Lilian links against neither: it runs their executables in separate processes and "
            "exchanges data through files. The complete inventory, with the source address of every "
            "component, is in the repository's <code>THIRD-PARTY-LICENSES.md</code>, and in "
            "<code>engines/THIRD_PARTY_LICENSES.txt</code> beside the engines, whose licence texts "
            "sit in <code>engines/licenses/</code>.</p>"
            "<h3>Ambient music</h3>"
            "<p>The optional background music is a set of short pieces, all in the <b>public "
            "domain</b>. What you hear is <b>not a recording</b>: a performance carries rights "
            "of its own, held by the performer and the producer, which Lilian could not "
            "redistribute while remaining free. Lilian therefore synthesises each piece from "
            "the notes, on your machine. <b>No audio file is shipped in this package</b>, and a "
            "test checks it.</p>"
            + _liste_des_morceaux("en"))
    return (
        "<h2>Crédits</h2>"
        f"<p>Lilian est écrite par <b>{_echappe(AUTHOR)}</b> et son code est sous licence "
        "<b>MIT</b>. Elle ne calcule rien elle-même : tout le travail scientifique est fait par les "
        "logiciels ci-dessous, écrits par d'autres, et chacun reste sous sa propre licence.</p>"
        "<p>Les versions en <b>gras</b> sont celles réellement installées sur cette machine, lues "
        "dans le dossier des moteurs. Ce sont celles-là qu'il faut écrire dans un article : une "
        "version déclarée n'est pas une version installée.</p>"
        + table_logiciels(versions, complet=True)
        + "<h3>Références à citer</h3>"
        "<p>Employer un de ces logiciels pour un travail publié engage à le citer. Les références "
        "sont reproduites ici pour qu'on puisse les copier sans quitter Lilian.</p>"
        f"<ul>{liste}</ul>"
        "<h3>Licences</h3>"
        "<p>Deux composants seulement sont sous copyleft fort — <b>smina</b> et <b>Open Babel</b>, "
        "tous deux en GPL-2.0 — et ils vont ensemble : smina lit les formats chimiques en éditant "
        "un lien avec Open Babel. Lilian, elle, ne lie ni l'un ni l'autre : elle lance leurs "
        "exécutables dans des processus séparés et communique par fichiers. Le relevé complet, avec "
        "l'adresse du code source de chaque composant, est dans le fichier "
        "<code>THIRD-PARTY-LICENSES.md</code> du dépôt, et dans "
        "<code>engines/THIRD_PARTY_LICENSES.txt</code> à côté des moteurs.</p>"
        "<h3>Musique d'ambiance</h3>"
        # CE PARAGRAPHE A DÛ ÊTRE RÉÉCRIT, ET C'EST LE POINT IMPORTANT.
        #
        # Il affirmait : « ce que vous entendez n'est pas un enregistrement » et « aucun
        # fichier sonore n'est livré dans ce paquet ». C'était vrai, et deux morceaux livrés
        # joués l'ont rendu FAUX. Une page de crédits qui se trompe est pire qu'une page de
        # crédits absente : on s'y fie pour savoir ce qu'on redistribue. Un test vérifiait
        # justement la cohérence entre ce texte et ce que le catalogue contient, et c'est lui
        # qui a relevé la contradiction.
        "<p>Le fond sonore est facultatif, et ses œuvres sont toutes dans le <b>domaine "
        "public</b>. Une œuvre libre ne rend pas pour autant libre une INTERPRÉTATION : jouer "
        "une partition est un travail à part, et l'enregistrement qui en résulte porte des "
        "droits propres, ceux des musiciens et du producteur, qui durent des décennies après "
        "la mort du compositeur.</p>"
        "<p>Deux pièces sont livrées sous forme d'<b>enregistrements</b>, dont les droits sont "
        "éteints ; les interprètes sont nommés ci-dessous, et le détail de leur statut figure "
        "dans <code>assets/musique/CREDITS.md</code>. Toutes les autres sont <b>synthétisées "
        "par Lilian à partir des notes</b>, sur votre machine. Les deux enregistrements ont "
        "eux aussi leur version calculée, qui sert de secours si votre système ne sait pas "
        "décoder l'Ogg.</p>"
        "<p>Vous pouvez remplacer tout cela par vos propres fichiers : <i>Réglages → Musique → "
        "Choisir un fichier</i> accepte n'importe quel format audio ou vidéo.</p>"
        + _liste_des_morceaux("fr"))


class InfoDialog(QDialog):
    """La fenêtre Info. Les boutons du bas mènent aux panneaux dont il vient d'être question."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(t("info"))
        self.resize(980, 760)
        # Les paquets de l'application (NumPy, SciPy, PySide6, RDKit) se lisent ici même, sans
        # sous-processus : la table est juste dès l'ouverture. Le fil ne sert qu'aux moteurs.
        try:
            from lilian.engines import manager as _mgr
            self._versions = _mgr.versions_locales()
        except Exception:
            self._versions = {}

        self.vue_infos = QTextBrowser()
        self.vue_infos.setOpenExternalLinks(True)
        self.vue_credits = QTextBrowser()
        self.vue_credits.setOpenExternalLinks(True)
        self._peupler()

        det = QTextBrowser()
        det.setOpenExternalLinks(True)
        det.setHtml(details_html())
        tabs = QTabWidget()
        # Le journal des versions N'EST PLUS ICI : on ouvre Info pour savoir ce que Lilian a sous
        # le capot et quoi citer, pas pour relire l'historique des corrections. Il reste écrit dans
        # `changelog.py` et dans le README, qui sont ses places.
        tabs.addTab(self.vue_infos, _d("Info", "Infos"))
        tabs.addTab(det, _d("Details", "Détails"))
        tabs.addTab(self.vue_credits, _d("Credits", "Crédits"))
        tabs.addTab(PanneauMoteurs(self), _d("Engines", "Moteurs"))
        self.tabs = tabs

        lay = QVBoxLayout(self)
        lay.addWidget(tabs, 1)
        lay.addLayout(self._barre_navigation())

        # Les versions réelles sont lues dans un fil : la lecture lance le python des moteurs et
        # prendrait une à deux secondes sur le fil de l'interface, c'est-à-dire que la fenêtre
        # s'ouvrirait figée.
        self._fil = CheckThread(self)
        self._fil.done.connect(self._versions_arrivees)
        self._fil.start()

    # ------------------------------------------------------------------ contenu
    def _peupler(self):
        from lilian.engines import manager
        st = manager.status()
        prets = sum(1 for v in st.values() if v)
        manquants = [k for k, v in sorted(st.items()) if not v]
        if _en():
            etat = (f"<p><b>Bundled engines:</b> {prets} of {len(st)} present."
                    + (f" Missing: <span style='color:#c33'>{', '.join(manquants)}</span>."
                       if manquants else " Everything is there.")
                    + " Nothing to install and nothing to download: the engines ship with Lilian and "
                      "work offline. The detail is in the <b>Engines</b> sub-tab.</p>")
        else:
            etat = (f"<p><b>Moteurs embarqués :</b> {prets} sur {len(st)} présents."
                    + (f" Manquant : <span style='color:#c33'>{', '.join(manquants)}</span>."
                       if manquants else " Tout est là.")
                    + " Rien à installer et rien à télécharger : les moteurs sont livrés avec Lilian "
                      "et fonctionnent hors ligne. Le détail est dans le sous-onglet "
                      "<b>Moteurs</b>.</p>")
        self.vue_infos.setHtml(
            f"<h2>Lilian {__version__}</h2>"
            # Le code de Lilian est sous MIT ; l'INSTALLATION est une collection sous licences
            # mixtes, ce qui n'est pas la même chose et doit se lire tel quel.
            + f"<p>{t('licence_line').format(auteur=_echappe(AUTHOR))}</p>"
            + etat
            + f"<h3>{t('dev')}</h3><p>{t('dev_text')}</p>"
            + "<h3>%s</h3>" % _d("Bundled software", "Logiciels intégrés")
            + _d("<p>The versions in <b>bold</b> are read from this installation; the others are "
                 "those Lilian declares it bundles. The complete list, with the authors and the "
                 "references to cite, is in the <b>Credits</b> sub-tab.</p>",
                 "<p>Les versions en <b>gras</b> sont lues sur cette installation ; les autres sont "
                 "celles que Lilian déclare embarquer. La liste complète, avec les auteurs et les "
                 "références à citer, est dans le sous-onglet <b>Crédits</b>.</p>")
            + table_logiciels(self._versions)
            + "<h3>%s</h3>" % _d("Where to find what", "Où trouver quoi")
            + _d("<ul><li><b>Details</b> — how each method works, in which units, and how to check "
                 "its result elsewhere.</li>"
                 "<li><b>Credits</b> — authors, licenses, references to cite, source addresses.</li>"
                 "<li><b>Changelog</b> — what changed in each version, including what was removed "
                 "and why.</li>"
                 "<li><b>Engines</b> — the real state of the engines folder, and the diagnosis to "
                 "copy when a component is missing.</li></ul>",
                 "<ul><li><b>Détails</b> — comment chaque méthode marche, dans quelles unités, et "
                 "comment vérifier son résultat ailleurs.</li>"
                 "<li><b>Crédits</b> — auteurs, licences, références à citer, adresse des "
                 "sources.</li>"
                 "<li><b>Journal</b> — ce qui a changé à chaque version, y compris ce qui a été "
                 "retiré et pourquoi.</li>"
                 "<li><b>Moteurs</b> — l'état réel du dossier des moteurs et le diagnostic à copier "
                 "quand un composant manque.</li></ul>"))
        self.vue_credits.setHtml(credits_html(self._versions))

    def _versions_arrivees(self, v):
        if isinstance(v, dict) and "erreur" not in v:
            self._versions = v
            self._peupler()

    # ------------------------------------------------------------------ navigation
    def _barre_navigation(self) -> QHBoxLayout:
        """« Aller voir » : depuis une explication, on ouvre le panneau dont elle parle.

        Lire comment le docking fonctionne et devoir ensuite refermer, rouvrir un menu et retrouver
        le bon panneau, c'est perdre le fil entre l'explication et la chose expliquée.
        """
        row = QHBoxLayout()
        w = self.parent()
        liens = (
            ("Aller voir le calcul quantique", "calc_dock",
             "Ouvre le panneau de chimie quantique (xtb, PySCF, orbitales, Fukui, IR, scan)."),
            ("Aller voir le docking", "dock_dock",
             "Ouvre le panneau de docking (Vina, smina, poses, interactions)."),
            ("Aller voir la dynamique", "md_dock",
             "Ouvre le panneau de dynamique moléculaire (préparation, équilibrage, production)."),
        )
        for libelle, attribut, bulle in liens:
            # L'infobulle est traduite ICI, avant d'être composée. Posée seule, elle passe par
            # l'enrobage de Qt et se traduit ; recollée à un complément, elle ne correspond plus à
            # rien et reste française — le bouton actif était donc en anglais et le bouton inerte
            # en français, dans la même rangée.
            bulle = _tr(bulle)
            b = QPushButton(libelle)
            b.setToolTip(bulle)
            cible = getattr(w, attribut, None) if w is not None else None
            if cible is None:
                # Info peut être ouverte sans fenêtre principale (tests, outils) : le bouton reste
                # visible mais inerte, plutôt que de faire échouer l'ouverture.
                b.setEnabled(False)
                b.setToolTip(bulle + _tr(" (indisponible : aucune fenêtre principale)"))
            else:
                b.clicked.connect(lambda _=False, d=cible: self._aller(d))
            row.addWidget(b)
        row.addStretch()
        b_rap = QPushButton("Rapport d'incident…")
        b_rap.setToolTip("Rassemble en un texte la version, la machine, l'état des moteurs, le "
                         "dernier calcul lancé et la fin des journaux. C'est ce qu'il faut joindre "
                         "pour signaler une panne — et il n'y a aucun chemin de fichier personnel "
                         "dedans, seulement des noms.")
        b_rap.clicked.connect(self._rapport)
        row.addWidget(b_rap)
        b_fermer = QPushButton(t("close") if t("close") != "close" else "Fermer")
        b_fermer.clicked.connect(self.accept)
        row.addWidget(b_fermer)
        return row

    def _rapport(self):
        """Le rapport d'incident, copié et écrit. Accessible SANS attendre un plantage.

        Une panne ne se manifeste pas toujours par une exception : un calcul qui ne rend rien, un
        moteur absent, une figure vide. Dans ces cas-là il n'y a aucune boîte d'erreur, et le rapport
        doit pouvoir être demandé.
        """
        from PySide6.QtWidgets import QApplication, QMessageBox
        from lilian import rapport as R
        parent = self.parent()
        dernier = getattr(parent, "dernier_calcul", None) if parent is not None else None
        texte = R.rapport_incident(dernier=dernier)
        QApplication.clipboard().setText(texte)
        f = R.ecrire(dernier=dernier)
        b = QMessageBox(self)
        b.setWindowTitle("Rapport d'incident")
        b.setText(_tr("Le rapport est dans le presse-papiers")
                  + (_tr(" et dans « %s ».") % f.name if f else ".")
                  + _tr("\n\nIl contient la version, la machine, les bibliothèques, l'état des moteurs, "
                    "le dernier calcul lancé et la fin des journaux. Aucun chemin de fichier "
                    "personnel : seulement des noms."))
        b.setDetailedText(texte)
        b.exec()

    def _aller(self, dock):
        """Montre le panneau demandé et referme Info : on veut la chose, pas la notice."""
        try:
            dock.show()
            dock.raise_()
        except Exception:
            pass
        self.accept()

    def closeEvent(self, ev):
        # Un QThread détruit en cours d'exécution tue le processus : on l'attend.
        try:
            if self._fil.isRunning():
                self._fil.wait(3000)
        except Exception:
            pass
        super().closeEvent(ev)
