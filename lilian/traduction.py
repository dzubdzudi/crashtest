"""Traduction de l'interface au moment où elle s'affiche.

POURQUOI PAS DES CLÉS
---------------------
La façon habituelle — `t("bouton_lancer")` partout — demande de toucher chaque endroit où un texte
est écrit, et l'interface en compte plus de cinq cents. Surtout, elle ne couvre pas les textes
composés à l'exécution (« 12 poses retenues », « Échec à l'étape NPT »), qui sont justement ceux
qu'on lit le plus. Une traduction oubliée ne se voit pas non plus : rien ne la signale.

CE QU'ON FAIT À LA PLACE
------------------------
On parcourt l'arbre des widgets au moment où une fenêtre s'affiche, et l'on remplace chaque texte
connu. Le dictionnaire est la seule chose à tenir à jour, un test parcourt l'application et signale
ce qui reste en français, et un texte inconnu traverse sans être abîmé — on ne traduit QUE sur
correspondance exacte, jamais par ressemblance. Un symbole chimique, un chemin de fichier ou un nom
de molécule ne risquent donc rien.
"""
from __future__ import annotations

import re
from typing import Dict, List, Optional, Tuple, Any

from lilian import i18n

#: Ce qui précède ou suit un texte sans en faire partie : on le retire pour chercher, puis on le
#: remet. Sans cela, « Lancer » et « Lancer… » demanderaient deux entrées, et « ⚠ Échec » n'en
#: trouverait aucune.
_PREFIXES = ("⚠ ", "⚠️ ", "▶ ", "■ ", "● ", "✓ ", "✗ ", "… ", "? ", "?  ")
_SUFFIXES = ("…", "...", " :", ":", " ?", "?", " !", "!", " ")


def _decouper(s: str):
    """Sépare ce qui entoure un texte de son noyau. Rend (avant, noyau, après).

    L'ESPACE DE TÊTE COMPTE PARMI CE QUI ENTOURE. Les libellés de réglage sont indentés de huit
    espaces pour aligner l'explication sous sa case à cocher ; la correspondance étant exacte, la
    même phrase traduite ailleurs ne se retrouvait plus ici, et les explications des figures
    restaient en français sans qu'on voie pourquoi — le texte du dictionnaire paraissait pourtant
    identique, à huit espaces invisibles près. L'indentation est retirée pour chercher, puis remise
    telle quelle : l'alignement à l'écran ne change pas.
    """
    avant, apres = "", ""
    t = s
    tete = len(t) - len(t.lstrip(" \t"))
    if tete and t.strip():
        avant, t = t[:tete], t[tete:]
    queue = len(t) - len(t.rstrip(" \t"))
    if queue:
        apres, t = t[-queue:], t[:-queue]
    change = True
    while change:
        change = False
        for p in _PREFIXES:
            if t.startswith(p):
                avant += p
                t = t[len(p):]
                change = True
        for q in _SUFFIXES:
            if t.endswith(q) and len(t) > len(q):
                apres = q + apres
                t = t[: -len(q)]
                change = True
    return avant, t, apres


# ---------------------------------------------------------------- textes déjà formatés
#
# LA CAUSE PROFONDE DU FRANÇAIS QUI PASSE ENTRE LES MAILLES.
#
# Un gabarit formaté avant d'être traduit — « Résultat : %d atomes » % 12 — arrive ici sous la
# forme « Résultat : 12 atomes ». Aucune table ne peut contenir cette chaîne : il en faudrait une
# par valeur possible. La correspondance exacte échoue donc toujours, et le texte traverse en
# français. Le balayage d'interface ne les voit pas davantage, car beaucoup ne sont jamais posés
# dans un widget : ce sont des lignes de journal et des messages d'erreur.
#
# Le code source en contient plus de deux cent cinquante. Les corriger un par un en déplaçant la
# traduction avant le formatage réparerait les sites connus et laisserait revenir le défaut au
# premier message écrit ensuite — c'est d'ailleurs ce qui s'est produit trois fois de suite.
#
# On répare donc le mécanisme : chaque gabarit français des tables devient un motif, et un texte
# inconnu est confronté à ces motifs. Reconnu, il est reconstruit à partir du gabarit anglais en y
# replaçant les valeurs mesurées. Le site d'appel n'a plus rien à faire de particulier.

_SPEC = re.compile(r"%[-+ #0]*[0-9]*(?:\.[0-9]+)?[a-zA-Z]")
_NOMBRE = re.compile(r"\s*[-+]?[0-9][0-9\s.,eE+-]*\s*\Z")
_MOTIFS: List[Tuple[Any, str, int, str]] = []
_ABSENT = object()
_MOTIFS_PRETS = False


def _motif_depuis(gabarit: str) -> Optional[Any]:
    """Transforme « Il reste %d images sur %d » en une expression régulière qui la reconnaît."""
    bouts = _SPEC.split(gabarit)
    specs = _SPEC.findall(gabarit)
    if not specs:
        return None
    # Sans assez de texte fixe, le motif reconnaîtrait n'importe quoi : on s'abstient.
    if sum(len(b) for b in bouts) < 12:
        return None
    morceaux = []
    for i, bout in enumerate(bouts):
        morceaux.append(re.escape(bout).replace("\\%\\%", "%"))
        if i < len(specs):
            # Un nombre est capturé étroitement ; %s peut tout contenir, donc non gourmand.
            # Un nombre ne contient ni espace ni signe après son premier caractère : sans cette
            # rigueur, « %d + %d » avalait « 30 + 30 » d'un seul tenant et le motif échouait.
            morceaux.append(r"([-+]?[0-9][0-9.,]*(?:[eE][-+]?[0-9]+)?)"
                            if specs[i][-1] in "dioxXeEfFgGu" else r"(.+?)")
    try:
        return re.compile("".join(morceaux) + r"\Z", re.DOTALL)
    except re.error:
        return None


def _preparer_motifs() -> None:
    global _MOTIFS_PRETS
    if _MOTIFS_PRETS:
        return
    _MOTIFS_PRETS = True
    for fr, en in FR_EN.items():
        if "%" not in fr or not isinstance(en, str):
            continue
        if len(_SPEC.findall(fr)) != len(_SPEC.findall(en)):
            continue              # gabarits désaccordés : on ne tente rien
        motif = _motif_depuis(fr)
        if motif is not None:
            # ON GARDE LE PLUS LONG MORCEAU FIXE DU GABARIT.
            #
            # Il sert de filtre : un simple test d'appartenance, immédiat, écarte la quasi-totalité
            # des motifs avant qu'une expression régulière ne soit seulement tentée. Sans lui, tout
            # texte inconnu affrontait les cinq cents motifs l'un après l'autre, et ceux qui
            # contiennent plusieurs « %s » — donc plusieurs groupes non gourmands — pouvaient
            # repartir en arrière un nombre de fois qui explose avec la longueur du texte. Le
            # balayage de l'interface s'en trouvait figé, et l'application avec lui.
            morceaux = [m for m in _SPEC.split(fr) if len(m) >= 4]
            ancre = max(morceaux, key=len) if morceaux else ""
            _MOTIFS.append((motif, en, len(fr), ancre))
    # Le gabarit le plus long d'abord : le plus spécifique gagne.
    _MOTIFS.sort(key=lambda x: -x[2])
    global _LONGUEUR_MAX
    if _MOTIFS:
        # Une valeur insérée est plus longue que son « %s » : on laisse de la place.
        _LONGUEUR_MAX = max(_LONGUEUR_MAX, int(_MOTIFS[0][2] * 1.5) + 120)


def _valeur_traduite(v: Optional[str]) -> Optional[str]:
    """Traduit une valeur capturée si on la connaît, la rend intacte sinon.

    On regarde les phrases entières puis les morceaux : un %s porte souvent un seul mot
    (« activée », « eau »), qui vit dans la table des morceaux et non dans celle des phrases. Un
    chemin, un nom de molécule ou un nom propre n'est dans aucune des deux et traverse tel quel.
    """
    if not v:
        return v
    noyau = v.strip()
    for table in (FR_EN, MORCEAUX):
        trouve = table.get(v) or table.get(noyau)
        if trouve:
            return v.replace(noyau, trouve) if noyau != v else trouve
    return v


#: Au-delà de cette longueur, on ne tente pas la reconnaissance par gabarit : c'est sur les textes
#: longs que la reprise arrière coûte cher. Le plafond se DÉDUIT des tables, avec une marge pour
#: les valeurs insérées — figé à la main, il aurait fini par écarter un gabarit légitime écrit plus
#: tard, qui aurait alors cessé d'être traduit sans que rien ne le signale.
_LONGUEUR_MAX = 600
#: Mémoire des réponses déjà données. Les mêmes textes reviennent sans cesse — un journal qui
#: défile, une infobulle reposée à chaque survol — et les reconnaître une fois suffit.
_DEJA_VU: Dict[str, Optional[str]] = {}
_DEJA_VU_MAX = 4000


def oublier_memoire() -> None:
    """Vide la mémoire des reconnaissances. À appeler quand la langue change.

    LA MÉMOIRE DOIT SUIVRE LA LANGUE, SINON ELLE MENT.
    #
    En français, aucun texte n'est à traduire : la recherche rend « rien à faire » pour chacun, et
    la mémoire enregistre cette réponse. Si la langue passe ensuite à l'anglais sans que la
    mémoire soit vidée, ces réponses sont resservies telles quelles — les textes déjà rencontrés
    restent en français, et seuls ceux vus pour la première fois sont traduits. L'interface se
    retrouve alors à moitié dans chaque langue, d'autant plus que l'on a travaillé avant de
    changer.
    """
    _DEJA_VU.clear()


def _par_gabarit(s: str) -> Optional[str]:
    """Reconnaît un texte déjà formaté et le reconstruit en anglais, ou rend None."""
    _preparer_motifs()                     # le plafond se connaît une fois les tables lues
    if len(s) > _LONGUEUR_MAX:
        return None
    connu = _DEJA_VU.get(s, _ABSENT)
    if connu is not _ABSENT:
        return connu
    reponse = _chercher_gabarit(s)
    if len(_DEJA_VU) >= _DEJA_VU_MAX:
        _DEJA_VU.clear()
    _DEJA_VU[s] = reponse
    return reponse


def _chercher_gabarit(s: str) -> Optional[str]:
    _preparer_motifs()
    for motif, anglais, _, ancre in _MOTIFS:
        # Filtre immédiat : si le plus long morceau fixe du gabarit n'est pas dans le texte,
        # l'expression régulière ne peut pas correspondre et n'a pas à être tentée.
        if ancre and ancre not in s:
            continue
        m = motif.match(s)
        if m is None:
            continue
        # LA VALEUR CAPTURÉE PEUT ÊTRE ELLE-MÊME DU FRANÇAIS.
        #
        # « Air : %d molécule(s) ajoutée(s) — %s » % (3, "eau") donne un %s qui vaut « eau ». Le
        # gabarit traduit, ce mot resterait français au milieu d'une phrase anglaise. On repasse
        # donc chaque valeur textuelle par le traducteur ; un nombre, un chemin ou un nom propre
        # n'y est pas connu et traverse intact, ce qui est exactement le comportement voulu.
        valeurs = [v if _NOMBRE.match(v or "") else _valeur_traduite(v) for v in m.groups()]
        sortie, reste = [], anglais
        for valeur in valeurs:
            trouve = _SPEC.search(reste)
            if trouve is None:
                break
            sortie.append(reste[:trouve.start()])
            sortie.append(valeur)
            reste = reste[trouve.end():]
        sortie.append(reste)
        return "".join(sortie)
    return None


def tr(s: Optional[str]) -> Optional[str]:
    """Traduit un texte s'il est connu, le rend inchangé sinon."""
    if not s or i18n.lang() != "en":
        return s
    v = FR_EN.get(s)
    if v is not None:
        return v
    avant, noyau, apres = _decouper(s)
    v = FR_EN.get(noyau)
    if v is not None:
        return avant + v + _ponctuation_anglaise(apres)
    if "%" not in s:
        par_gabarit = _par_gabarit(s)
        if par_gabarit is not None:
            return par_gabarit
        if noyau and noyau != s:
            par_gabarit = _par_gabarit(noyau)
            if par_gabarit is not None:
                return avant + par_gabarit + _ponctuation_anglaise(apres)
    return s


def _ponctuation_anglaise(fin: str) -> str:
    """Enlève l'espace que le français met devant « : ; ! ? », et que l'anglais ne met pas.

    Sans cela, « Copier : » devenait « Copy : », avec une espace avant les deux-points. Personne ne
    saurait dire d'où elle vient, mais elle signale à un lecteur anglophone que le texte a été
    traduit depuis le français — exactement ce qu'on cherche à éviter.
    """
    for signe in (":", ";", "!", "?"):
        fin = fin.replace(" " + signe, signe).replace("\u00a0" + signe, signe)
    return fin


#: Fragments traduits à l'intérieur d'un texte composé à l'exécution. Appliqués seulement quand le
#: texte entier n'est pas connu, et du plus long au plus court pour qu'un fragment n'en coupe pas un
#: autre en deux.
MORCEAUX: Dict[str, str] = {}


def tr_texte(s: Optional[str]) -> Optional[str]:
    """Traduit un texte d'interface, sur correspondance EXACTE seulement.

    C'est le traducteur employé pour tout ce qui est posé dans un widget. Il ne touche JAMAIS aux
    morceaux : un texte qu'il ne connaît pas traverse intact. Un chemin de fichier, un nom de
    molécule, une valeur mesurée ne risquent donc rien.

    `tr_riche`, lui, traduit aussi les morceaux connus d'un texte composé. C'est indispensable pour
    les lignes de journal, dont le texte entier ne peut pas figurer dans un dictionnaire — mais
    appliqué à tout ce qui passe, cela produit des phrases hachées : le morceau « contient », venu
    du tableau des moteurs, transformait « le dossier existe mais ne contient pas de fichier de
    résultat » en « ne artifact holds pas de fichier de résultat ». Un morceau ne sait pas d'où
    vient le texte qu'il coupe.
    """
    if not s or i18n.lang() != "en":
        return s
    direct = tr(s)
    if direct != s:
        return direct
    if "\n" in s:
        lignes = [tr(l) for l in s.split("\n")]
        joint = "\n".join(lignes)
        if joint != s:
            return joint
    # LES ESPACES ET SAUTS DE LIGNE AUTOUR NE FONT PAS PARTIE DE LA PHRASE.
    #
    # Un texte comme « \n--- résumé ---\n » ou «  ; échec :  » porte sa mise en page dans la chaîne
    # même. Exiger que le dictionnaire reproduise ces espaces au caractère près est une fragilité
    # inutile : ils se perdent au premier remaniement du code, et la traduction cesse alors de
    # correspondre sans que rien ne le signale. On traduit donc le CŒUR du texte et on remet la
    # mise en page autour.
    coeur = s.strip()
    if coeur and coeur != s:
        traduit = tr(coeur)
        if traduit != coeur:
            avant = s[:len(s) - len(s.lstrip())]
            apres = s[len(s.rstrip()):]
            return avant + traduit + apres
    return s


def tr_erreur(e) -> str:
    """Traduit le texte d'une EXCEPTION avant de le montrer.

    Les messages levés par les moteurs sont écrits en français — « aucun ligand co-cristallisé
    trouvé pour le redocking » — et traversaient l'interface intacts : le gabarit qui les accueille
    était traduit, leur contenu non, et la phrase finissait à moitié dans chaque langue. On emploie
    `tr_riche` parce qu'un message d'erreur porte presque toujours une partie variable (un chemin,
    un code de retour) qui lui interdit de figurer en entier dans un dictionnaire.
    """
    return tr_riche(str(e)) or str(e)


def tr_riche(s: Optional[str]) -> Optional[str]:
    """Comme `tr`, mais traduit aussi les morceaux connus d'un texte composé.

    Les messages fabriqués à l'exécution — « Échec à l'étape NPT : énergie infinie » — ne peuvent pas
    figurer en entier dans un dictionnaire : leurs parties variables sont sans fin. On traduit donc
    ce qui est fixe.
    """
    if not s or i18n.lang() != "en":
        return s
    direct = tr(s)
    if direct != s:
        return direct
    # LIGNE PAR LIGNE quand le texte en compte plusieurs. Une infobulle de trois phrases ne figurera
    # jamais en entier dans un dictionnaire : la moindre virgule changée ailleurs la rendrait
    # introuvable. Ses lignes, elles, sont stables et se retrouvent.
    if "\n" in s:
        lignes = [tr(l) if tr(l) != l else (tr_gabarit(l) or _morceaux(l)) for l in s.split("\n")]
        joint = "\n".join(lignes)
        if joint != s:
            return joint
    par_gabarit = tr_gabarit(s)
    if par_gabarit:
        return par_gabarit
    return _morceaux(s)


# ---------------------------------------------------------------------------
# LES GABARITS, APPARIÉS AUX LIGNES DÉJÀ REMPLIES
#
# Les dictionnaires portent des entrées à trous : « densité %s : terme nucléaire avec %s ». Les
# moteurs, eux, journalisent la phrase une fois le « % » appliqué — « densité alpha : terme
# nucléaire avec PySCF ». La recherche par égalité ne pouvait donc jamais aboutir : toutes les
# entrées paramétrées, dans tous les moteurs, étaient là sans servir à rien, et les journaux
# restaient français précisément là où ils disent quelque chose d'utile.
#
# On relit donc chaque gabarit comme un motif : le texte fixe doit correspondre, les trous
# capturent ce qui s'y trouve, et les valeurs capturées sont replacées dans la phrase anglaise,
# dans le même ordre. Un gabarit presque sans texte fixe (« %s » seul) est écarté : il
# attraperait n'importe quelle ligne.

# Pas d'espace dans les drapeaux : « 44 % de » est un pourcentage écrit en français, pas une
# conversion « % d ». Le code n'emploie nulle part le drapeau espace, et le confondre avec un
# trou découperait une phrase ordinaire au mauvais endroit.
_TROU = re.compile(r"%%|%[-+0#]*\d*(?:\.\d+)?[sdifgeExX]")
_CAPTURE = {
    "s": r"(.*?)",
    "d": r"([-+]?\d[\d  \u202f]*)",
    "i": r"([-+]?\d+)",
    "x": r"([0-9a-fA-F]+)",
    "X": r"([0-9A-Fa-f]+)",
}
_CAPTURE_NOMBRE = r"([-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?|nan|-?inf)"


def _trous(s):
    return [m.group(0) for m in _TROU.finditer(s) if m.group(0) != "%%"]


def _motif(fr):
    """Transforme un gabarit français en expression régulière, ou rend None s'il est trop vague."""
    bouts, dernier, lettres = [], 0, []
    fixe = 0
    for m in _TROU.finditer(fr):
        litteral = fr[dernier:m.start()]
        fixe += len(litteral)
        bouts.append(re.escape(litteral))
        if m.group(0) == "%%":
            bouts.append("%")
        else:
            lettre = m.group(0)[-1]
            lettres.append(lettre)
            bouts.append(_CAPTURE.get(lettre, _CAPTURE_NOMBRE))
        dernier = m.end()
    queue = fr[dernier:]
    fixe += len(queue)
    bouts.append(re.escape(queue))
    if fixe < 12 or not lettres:
        return None               # pas assez de texte fixe pour identifier la phrase
    try:
        return re.compile("".join(bouts) + r"\Z", re.S), lettres
    except re.error:
        return None


def _construire_gabarits():
    """Prépare une fois pour toutes la liste des gabarits exploitables."""
    out = []
    for fr, en in FR_EN.items():
        if not isinstance(fr, str) or not isinstance(en, str):
            continue
        if _trous(fr) != _trous(en):
            continue              # les deux côtés doivent porter les mêmes trous, dans le même ordre
        fait = _motif(fr)
        if not fait:
            continue
        rx, lettres = fait
        # le plus long morceau fixe sert de filtre bon marché avant l'expression régulière
        ancre = max(re.split(r"%%|%[-+0#]*\d*(?:\.\d+)?[sdifgeExX]", fr), key=len).strip()
        out.append((ancre, rx, en))
    out.sort(key=lambda x: -len(x[0]))
    return out


_GABARITS = None


def tr_gabarit(s):
    """Traduit une ligne déjà remplie en la reconnaissant dans un gabarit. Rend None sinon."""
    global _GABARITS
    if not s or i18n.lang() != "en":
        return None
    if _GABARITS is None:
        try:
            _GABARITS = _construire_gabarits()
        except Exception:
            _GABARITS = []
    for ancre, rx, en in _GABARITS:
        if ancre and ancre not in s:
            continue
        m = rx.match(s)
        if not m:
            continue
        valeurs = list(m.groups())
        morceaux, reste = [], 0
        try:
            for bout in _TROU.split(en):
                morceaux.append(bout)
            # on remplace les trous de l'anglais par les valeurs capturées, dans l'ordre
            sortie, i = [], 0
            dernier = 0
            for mm in _TROU.finditer(en):
                sortie.append(en[dernier:mm.start()])
                if mm.group(0) == "%%":
                    sortie.append("%")
                else:
                    # LA VALEUR CAPTURÉE PASSE AUSSI PAR LE DICTIONNAIRE. Un gabarit comme
                    # « %s : %.1f ps en %s » reçoit un nom d'étape — « chauffage NVT » — qui
                    # resterait français au milieu d'une phrase anglaise. Un nombre, un chemin ou
                    # un nom de fichier ne correspond à aucune clé et traverse intact.
                    brut = valeurs[i] if i < len(valeurs) else mm.group(0)
                    # On ne traduit la valeur que si elle est CONNUE EN ENTIER. Traduire des
                    # fragments à l'intérieur abîmerait un chemin ou un nom de fichier qui
                    # contiendrait par hasard un mot du dictionnaire.
                    if isinstance(brut, str):
                        brut = FR_EN.get(brut) or MORCEAUX.get(brut) or brut
                    sortie.append(brut)
                    i += 1
                dernier = mm.end()
            sortie.append(en[dernier:])
            return "".join(sortie)
        except Exception:
            return None
    return None


def _morceaux(s: str) -> str:
    out = s
    for fr in _MORCEAUX_TRIES:
        if fr in out:
            out = out.replace(fr, MORCEAUX[fr])
    return out


_MORCEAUX_TRIES: List[str] = []


def _reclasser():
    global _MORCEAUX_TRIES
    _MORCEAUX_TRIES = sorted(MORCEAUX, key=len, reverse=True)


# ===================================================================================================
#  Parcours de l'arbre des widgets
# ===================================================================================================
#: (méthode de lecture, méthode d'écriture) appliquées à chaque widget rencontré.
_PAIRES = (("text", "setText"), ("toolTip", "setToolTip"), ("windowTitle", "setWindowTitle"),
           ("placeholderText", "setPlaceholderText"), ("title", "setTitle"),
           ("statusTip", "setStatusTip"), ("whatsThis", "setWhatsThis"))


#: Dernier texte que NOUS avons écrit, par (identité du widget, propriété). Sert à ne rien refaire :
#: la repasse périodique ne doit pas coûter plus qu'un battement de cils, sous peine de remplacer un
#: défaut de traduction par un ralentissement — ce qui serait un mauvais échange.
_ECRIT: Dict = {}


def traduire_widget(w, complet: bool = True) -> int:
    """Traduit un widget et ce qu'il contient. Rend le nombre de textes changés.

    `complet` à faux ne parcourt que ce qui est VISIBLE : c'est le mode de la repasse périodique.
    Un panneau caché n'a pas besoin d'être traduit tout de suite — il le sera en s'affichant — et
    l'écarter divise le travail par cinq sur la fenêtre principale.
    """
    if i18n.lang() != "en" or w is None:
        return 0
    from PySide6.QtWidgets import QWidget
    if complet:
        # Une passe COMPLÈTE fait autorité : elle réexamine tout, y compris ce qu'une repasse
        # économe avait classé « rien à faire ». Sans cela, un texte écarté une fois ne serait plus
        # jamais regardé, et le cache qui rend la repasse peu coûteuse se retournerait contre elle.
        _ECRIT.clear()
    n = _textes_simples(w, not complet) + _conteneurs(w)
    # JUSTESSE POUR LA PASSE COMPLÈTE, VITESSE POUR LA REPASSE. La passe complète parcourt TOUS les
    # objets : actions de menu, boutons de barre d'outils, et tout ce qui porte un texte sans être
    # un widget. Se limiter aux widgets rendait la passe deux fois plus rapide et laissait des
    # entrées de menu en français — un mauvais échange, d'autant qu'elle ne tourne qu'à l'ouverture
    # d'une fenêtre. La repasse périodique, elle, se limite aux widgets visibles : c'est elle qui
    # tourne sans arrêt, et elle n'a qu'à rattraper les textes réécrits en marchant.
    enfants = w.findChildren(object) if complet else w.findChildren(QWidget)
    for enfant in enfants:
        try:
            if not complet and not enfant.isVisible():
                continue
            n += _textes_simples(enfant, not complet)
            n += _conteneurs(enfant)
        except Exception:
            pass
    # LES ACTIONS AUSSI. Une QAction n'est pas un QWidget : limiter le parcours aux widgets, pour
    # qu'il coûte moins cher, laissait en français les entrées de menu et les boutons de barre
    # d'outils, qui sont justement ce qu'on lit en premier. Elles sont peu nombreuses, donc les
    # ajouter ne coûte rien.
    try:
        from PySide6.QtGui import QAction
        for act in w.findChildren(QAction):
            n += _textes_simples(act, not complet)
    except Exception:
        pass
    return n


#: Propriétés surveillées par la repasse périodique. Une infobulle ou un texte d'invite ne change
#: pas en cours de route ; les étiquettes et les titres, si. Les laisser de côté divise par deux le
#: coût d'une repasse, et la première passe, elle, les couvre toutes.
_PAIRES_VIVES = (("text", "setText"), ("title", "setTitle"), ("windowTitle", "setWindowTitle"))


def _textes_simples(w, vives: bool = False) -> int:
    n = 0
    for lire, ecrire in (_PAIRES_VIVES if vives else _PAIRES):
        f_lire, f_ecrire = getattr(w, lire, None), getattr(w, ecrire, None)
        if not callable(f_lire) or not callable(f_ecrire):
            continue
        try:
            avant = f_lire()
        except Exception:
            continue
        if not isinstance(avant, str) or not avant.strip():
            continue
        cle = (id(w), lire)
        if _ECRIT.get(cle) == avant:
            continue                 # c'est nous qui l'avons écrit : rien n'a bougé depuis
        apres = tr_riche(avant)
        if apres != avant:
            try:
                f_ecrire(apres)
                _ECRIT[cle] = apres
                n += 1
            except Exception:
                pass
        else:
            _ECRIT[cle] = avant      # déjà en anglais, ou inconnu : on ne le relira plus
    return n


def _conteneurs(w) -> int:
    """Listes déroulantes, onglets, tableaux, menus : leurs textes ne sont pas dans `text()`."""
    n = 0
    try:
        from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QListWidget, QMenu,
                                       QTabWidget, QTableWidget, QTreeWidget)
    except Exception:
        return 0
    if isinstance(w, QComboBox):
        for i in range(w.count()):
            a = w.itemText(i)
            b = tr_riche(a)
            if b != a:
                w.setItemText(i, b)
                n += 1
    if isinstance(w, QTabWidget):
        for i in range(w.count()):
            a = w.tabText(i)
            b = tr_riche(a)
            if b != a:
                w.setTabText(i, b)
                n += 1
            a = w.tabToolTip(i)
            b = tr_riche(a)
            if a and b != a:
                w.setTabToolTip(i, b)
                n += 1
    if isinstance(w, (QTableWidget, QTreeWidget, QListWidget)):
        n += _modele(w)
    if isinstance(w, QMenu):
        for act in w.actions():
            for lire, ecrire in (("text", "setText"), ("toolTip", "setToolTip"),
                                 ("statusTip", "setStatusTip")):
                try:
                    a = getattr(act, lire)()
                except Exception:
                    continue
                b = tr_riche(a)
                if isinstance(a, str) and b != a:
                    getattr(act, ecrire)(b)
                    n += 1
    try:
        for act in w.actions():
            a = act.text()
            b = tr_riche(a)
            if b != a:
                act.setText(b)
                n += 1
            a = act.toolTip()
            b = tr_riche(a)
            if a and b != a:
                act.setToolTip(b)
                n += 1
    except Exception:
        pass
    return n


def _modele(w) -> int:
    """En-têtes et cellules d'un tableau ou d'un arbre.

    Les CELLULES aussi : les tableaux de Lilian portent des libellés fixes dans leur première
    colonne — « Durée réelle », « Atomes du soluté » — et les laisser en français donnerait un
    tableau à moitié traduit, ce qui est pire que pas de traduction du tout.
    """
    n = 0
    try:
        from PySide6.QtWidgets import QListWidget, QTableWidget, QTreeWidget
    except Exception:
        return 0
    if isinstance(w, QTableWidget):
        for i in range(w.columnCount()):
            it = w.horizontalHeaderItem(i)
            if it is not None:
                a = it.text()
                b = tr_riche(a)
                if b != a:
                    it.setText(b)
                    n += 1
        for r in range(w.rowCount()):
            it = w.verticalHeaderItem(r)
            if it is not None:
                a = it.text()
                b = tr_riche(a)
                if b != a:
                    it.setText(b)
                    n += 1
            for c in range(w.columnCount()):
                it = w.item(r, c)
                if it is None:
                    continue
                a = it.text()
                b = tr_riche(a)
                if b != a:
                    it.setText(b)
                    n += 1
    if isinstance(w, QListWidget):
        for i in range(w.count()):
            it = w.item(i)
            a = it.text()
            b = tr_riche(a)
            if b != a:
                it.setText(b)
                n += 1
    if isinstance(w, QTreeWidget):
        for i in range(w.columnCount()):
            a = w.headerItem().text(i) if w.headerItem() else ""
            b = tr_riche(a)
            if a and b != a:
                w.headerItem().setText(i, b)
                n += 1
    return n


# ===================================================================================================
#  Installation
# ===================================================================================================
class _Traducteur:
    """Traduit chaque fenêtre la première fois qu'elle s'affiche.

    Les boîtes de dialogue sont créées à la volée, souvent très loin du démarrage : les traduire une
    fois pour toutes au lancement laisserait en français tout ce qui apparaît ensuite. On attend donc
    qu'elles se montrent. Un widget déjà traduit est marqué, pour ne pas repasser dessus à chaque
    affichage.
    """

    def __init__(self):
        self.vus = set()

    def eventFilter(self, obj, ev):
        from PySide6.QtCore import QEvent
        if i18n.lang() == "en" and ev.type() in (QEvent.Show, QEvent.Polish, QEvent.LanguageChange):
            try:
                cle = id(obj)
                if ev.type() == QEvent.LanguageChange:
                    self.vus.discard(cle)
                if cle not in self.vus and hasattr(obj, "findChildren"):
                    self.vus.add(cle)
                    traduire_widget(obj)
            except Exception:
                pass
        return False


_FILTRE = None
_MINUTERIE = None


def installer(app) -> None:
    """Pose le traducteur sur l'application. Sans effet si la langue est le français."""
    global _FILTRE
    from PySide6.QtCore import QObject
    if _FILTRE is not None:
        return

    class Filtre(QObject, _Traducteur):
        def __init__(self):
            QObject.__init__(self)
            _Traducteur.__init__(self)

    _FILTRE = Filtre()
    app.installEventFilter(_FILTRE)

    # LA TRADUCTION SE FAIT À LA SOURCE : les méthodes de Qt qui posent du texte sont enrobées, si
    # bien qu'un texte français ne peut plus être posé. Le filtre ci-dessus ne sert plus qu'au
    # changement de langue en cours de route, où les widgets déjà bâtis doivent être repris.
    from lilian import traduction_source
    traduction_source.poser()

    # LA REPASSE PÉRIODIQUE A ÉTÉ RETIRÉE, et c'est le fond de la correction.
    #
    # Elle repassait toutes les neuf cents millisecondes sur la fenêtre active pour rattraper ce qui
    # avait été écrit depuis l'affichage — une étiquette d'état, un titre recalculé, une cellule
    # remplie après coup. Mais rattraper, c'est laisser le texte français s'afficher d'abord : on
    # voyait donc le français, puis le basculement, jusqu'à une seconde plus tard. Sur un panneau
    # qui s'actualise en marchant, le texte vacillait en permanence.
    #
    # Repasser plus souvent aurait été le même défaut, plus rapide. L'enrobage ci-dessus empêche le
    # texte français d'être posé, de sorte qu'il n'y a plus rien à rattraper.


def _repasser(app) -> None:
    if i18n.lang() != "en":
        return
    try:
        w = app.activeWindow()
        if w is not None:
            traduire_widget(w, complet=False)
    except Exception:
        pass


def retraduire(w) -> int:
    """Force la traduction d'un widget déjà affiché — après l'avoir rempli, par exemple."""
    return traduire_widget(w)


# ===================================================================================================
#  Le dictionnaire
# ===================================================================================================
#: Correspondance exacte, français → anglais. Rien n'est traduit par ressemblance : un texte absent
#: d'ici traverse tel quel, ce qui met à l'abri les symboles chimiques, les chemins et les noms que
#: l'utilisateur a saisis.
FR_EN: Dict[str, str] = {
    # ---------------------------------------------------------------- actions courantes
    "Copier": "Copy", "Coller": "Paste", "Couper": "Cut", "Copier tout": "Copy all",
    "Copier le journal": "Copy log", "Copier le tableau": "Copy table",
    "Copier l'image": "Copy image", "Copier le code": "Copy code",
    "Verrouiller": "Lock", "Déverrouiller": "Unlock", "Outils": "Tools",
    "Enregistrer": "Save", "Enregistrer sous…": "Save as…", "Enregistrer le journal": "Save log",
    "Enregistrer l'image…": "Save image…", "Enregistrer sous": "Save as",
    "Ouvrir": "Open", "Fermer": "Close", "Annuler": "Cancel", "Rétablir": "Redo",
    "Supprimer": "Delete", "Appliquer": "Apply", "Parcourir…": "Browse…", "Parcourir": "Browse",
    "Lancer": "Run", "Arrêter": "Stop", "Aide": "Help", "Détails": "Details",
    "Tout décocher": "Uncheck all", "Tout cocher": "Check all", "Select all": "Select all",
    "Réinitialiser": "Reset", "Remettre à zéro": "Reset", "Exporter": "Export",
    "Exporter…": "Export…", "Importer": "Import", "Importer…": "Import…",
    "Ajouter": "Add", "Retirer": "Remove", "Modifier": "Edit", "Renommer": "Rename",
    "Valider": "Confirm", "Continuer": "Continue", "Revenir": "Back", "Suivant": "Next",
    "Précédent": "Previous", "Oui": "Yes", "Non": "No", "Fermer la fenêtre": "Close window",
    "Agrandir": "Enlarge", "Réduire": "Shrink", "Zoom": "Zoom", "Tout cadrer": "Fit all",
    "Actualiser": "Refresh", "Rafraîchir": "Refresh", "Choisir…": "Choose…", "Choisir": "Choose",
    "Par défaut": "Default", "Avancé": "Advanced", "Options": "Options",
    "Personnaliser": "Customise", "Dupliquer": "Duplicate",
    # ---------------------------------------------------------------- menus et fenêtre principale
    "Fichier": "File", "Édition": "Edit", "Affichage": "View", "Projet": "Project",
    "Paramètres": "Settings", "Langue": "Language", "Développement": "Development",
    "Nouveau projet (.lilian)…": "New project (.lilian)…",
    "Ouvrir un projet (.lilian)…": "Open project (.lilian)…",
    "Projets récents": "Recent projects",
    "Enregistrer le projet": "Save project", "Enregistrer le projet sous…": "Save project as…",
    "Nouvelle molécule": "New molecule", "Enregistrer la molécule": "Save molecule",
    "Ouvrir un fichier (.mol, .sdf, .xyz, .pdb, .lilian)…":
        "Open a file (.mol, .sdf, .xyz, .pdb, .lilian)…",
    "Importer une molécule…": "Import molecule…", "Exporter en .xyz…": "Export as .xyz…",
    "Quitter": "Quit", "Molécules": "Molecules", "Calculs": "Calculations",
    "Résultats": "Results", "Sessions": "Sessions", "Session": "Session",
    "Ajouter une session": "Add session", "Supprimer la session": "Delete session",
    "Aucun projet ouvert": "No project open",
    "Ouvre ou crée d'abord un projet.": "Open or create a project first.",
    "Nom du projet": "Project name", "Choisir le dossier du projet": "Choose project folder",
    "Nom": "Name", "Sans titre": "Untitled",
    "Zone 3D (moteur : étape 2)": "3D area (engine: step 2)",
    "Zone 2D (éditeur : étape 3)": "2D area (editor: step 3)",
    "La langue sera appliquée au prochain démarrage.": "Language applies at next start.",
    "Logiciel programmé avec l'aide de Claude (Anthropic).":
        "Software written with the help of Claude (Anthropic).",
    "Couleur du fond 3D…": "3D background colour…",
    # ---------------------------------------------------------------- édition de molécule
    "Ajouter les H": "Add hydrogens", "Retirer les H": "Remove hydrogens",
    "Ajouter les H selon le pH…": "Add hydrogens for pH…",
    "Afficher les H en 3D": "Show hydrogens in 3D", "Afficher les H": "Show hydrogens",
    "Ajouter les H de la protéine": "Add protein hydrogens",
    "Ajouter un hydrogène (au-delà de la valence usuelle)":
        "Add a hydrogen (beyond the usual valence)",
    "Afficher la configuration R/S et E/Z": "Show R/S and E/Z configuration",
    "Choisis un élément…": "Pick an element…", "Choisis un élément": "Pick an element",
    "Ajuster la vue (F)": "Fit the view (F)", "Ajuster la vue": "Fit the view",
    "Annuler la sélection": "Clear selection", "Ajouter la sélection": "Add selection",
    "Annule la dernière action, y compris la suppression d'une brique":
        "Undoes the last action, including deleting a block",
    "Aucun atome lu dans ce fichier.": "No atom read from this file.",
    "Taille des cercles de rotation": "Rotation circle size",
    "Mode des cercles": "Circle mode", "Déplacement (curseurs)": "Move (sliders)",
    "Rotation automatique": "Auto rotation",
    "Importer une image": "Import an image", "Importer une image…": "Import an image…",
    # ---------------------------------------------------------------- calcul quantique
    "Calcul": "Calculation", "Calcul quantique": "Quantum calculation",
    "Niveau de théorie": "Level of theory", "Fonctionnelle": "Functional", "Base": "Basis set",
    "Charge": "Charge", "Multiplicité": "Multiplicity", "Solvant": "Solvent",
    "Solvatation": "Solvation", "Aucun": "None", "Aucune": "None",
    "Moteur": "Engine", "Moteur de calcul": "Calculation engine",
    "Moteurs de calcul…": "Calculation engines…", "Moteurs de calcul": "Calculation engines",
    "Optimisation de géométrie": "Geometry optimisation", "Optimisation": "Optimisation",
    "Fréquences": "Frequencies", "Fréquences de vibration": "Vibrational frequencies",
    "Orbitales": "Orbitals", "Orbitales moléculaires": "Molecular orbitals",
    "Scan relaxé": "Relaxed scan", "Scan 1D": "1D scan", "Scan 2D": "2D scan",
    "État de transition": "Transition state", "Profil énergétique": "Energy profile",
    "Énergie": "Energy", "Énergie relative": "Relative energy",
    "Distance": "Distance", "Angle": "Angle", "Dièdre": "Dihedral",
    "Nombre d'images": "Number of images", "Images": "Images",
    "Affiner autour du maximum": "Refine around the maximum",
    "Détecter": "Detect", "Journal": "Log", "Journal du moteur": "Engine log",
    "Afficher la console": "Show console", "Console": "Console",
    "Afficher le code de calcul (reproductibilité) avant de lancer":
        "Show the calculation code (reproducibility) before running",
    "Appliquer le code": "Apply code", "Appliquer et lancer": "Apply and run",
    "Code de reproductibilité": "Reproducibility code",
    "Arrêter le calcul": "Stop the calculation",
    "Arrêter le calcul en cours": "Stop the running calculation",
    "Arrêt demandé…": "Stop requested…", "Action annulée.": "Action cancelled.",
    "Afficher en 3D": "Show in 3D", "Afficher :": "Show:", "Afficher": "Show",
    "Masquer": "Hide", "Afficher / masquer la carte": "Show / hide the map",
    "Afficher / masquer les lobes": "Show / hide the lobes",
    "Afficher / masquer l'échelle": "Show / hide the scale",
    "Afficher la densité (φ²) au lieu de l'amplitude":
        "Show the density (φ²) instead of the amplitude",
    "Afficher les valeurs sur la molécule": "Show the values on the molecule",
    "Affiche d'abord la carte ESP.": "Show the ESP map first.",
    "(lance d'abord un calcul quantique)": "(run a quantum calculation first)",
    "Aucun lobe à cette isovaleur : essaie plus petit.":
        "No lobe at this isovalue: try a smaller one.",
    "0 % : surfaces invisibles. 100 % : complètement opaques.":
        "0%: surfaces invisible. 100%: fully opaque.",
    "1 = singulet (valeur par défaut). « Détecter » propose la multiplicité de la molécule.":
        "1 = singlet (default). “Detect” suggests the molecule's multiplicity.",
}
_reclasser()

FR_EN.update({
    # ---------------------------------------------------------------- titres et sections
    "1 · Molécules": "1 · Molecules", "2 · Conformères": "2 · Conformers",
    "3 · Région QM": "3 · QM region", "4 · Région QM": "4 · QM region",
    "5 · Résultats et figures": "5 · Results and figures",
    "1) Conformères et moyenne de Boltzmann": "1) Conformers and Boltzmann averaging",
    "3) Correction empirique des H polaires": "3) Empirical correction for polar hydrogens",
    "4) Référence et présentation": "4) Reference and presentation",
    "<b>Ce que la vue montre</b>": "<b>What the view shows</b>",
    "<b>Colonnes du tableau final</b>": "<b>Columns of the final table</b>",
    "<b>Conformères</b>": "<b>Conformers</b>",
    "<b>Figures produites pour chaque pose</b>": "<b>Figures produced for each pose</b>",
    "<b>Journal du moteur</b>": "<b>Engine log</b>",
    "<b>Le projet n'est pas enregistré.</b>": "<b>The project is not saved.</b>",
    "<b>Molécules retenues</b>": "<b>Molecules kept</b>", "<b>Molécules</b>": "<b>Molecules</b>",
    "<b>Poses</b> — clique une ligne : le diagramme et la vue 3D suivent.":
        "<b>Poses</b> — click a row: the diagram and the 3D view follow.",
    "<b>Résidus inclus dans la région QM</b>": "<b>Residues included in the QM region</b>",
    "<b>Résidus proches, à inclure si besoin</b>": "<b>Nearby residues, to include if needed</b>",
    "?  À quoi sert cette figure": "?  What this figure is for",
    "À quoi sert cette figure": "What this figure is for",
    "CATÉGORIES": "CATEGORIES",
    "CSV intermédiaires — molécules retirées, étape par étape":
        "Intermediate CSVs — molecules removed, step by step",
    # ---------------------------------------------------------------- messages d'état
    "Aucun bloc placé avant celui-ci ne produit de colonne.":
        "No block placed before this one produces a column.",
    "Aucun fichier intermédiaire : lance le script (ou aucune molécule n'a été écartée).":
        "No intermediate file: run the script (or no molecule was discarded).",
    "Aucun ligand co-cristallisé reconnu : donne un centre à la main.":
        "No co-crystallised ligand recognised: give a centre by hand.",
    "Aucun proton échangeable (O–H, N–H, S–H) dans ce résultat.":
        "No exchangeable proton (O–H, N–H, S–H) in this result.",
    "Aucun résultat dans cette session.": "No result in this session.",
    "Aucune figure pour l'instant.": "No figure yet.",
    "Aucune fréquence calculée.": "No frequency calculated.",
    "Aucune fréquence imaginaire avec déplacements disponibles.":
        "No imaginary frequency with displacements available.",
    "Aucune molécule chargée : taille laissée telle quelle.":
        "No molecule loaded: size left unchanged.",
    "Aucune pose sélectionnée.": "No pose selected.",
    "Aucune pose à enregistrer.": "No pose to save.",
    "Aucune surface affichée : lance d'abord un calcul d'orbitales, de Fukui ou de carte ESP.":
        "No surface shown: run an orbital, Fukui or ESP calculation first.",
    "Aucune surface à cette isovaleur. Essaie une valeur plus petite (0,002 est l'usage).":
        "No surface at this isovalue. Try a smaller one (0.002 is customary).",
    "C'est le dernier conformère de cette molécule : il doit en rester un.":
        "This is the last conformer of this molecule: one must remain.",
    "Cette carte n'est rattachée à aucun dossier de pose : exporte-la plutôt en PNG.":
        "This map is not attached to any pose folder: export it as a PNG instead.",
    "Cette cible n'a pas de ligand co-cristallisé de référence.":
        "This target has no reference co-crystallised ligand.",
    "Cette cible n'a pas de récepteur ou de pose à écrire.":
        "This target has no receptor or pose to write.",
    "Cette étape se calcule sur la trajectoire de production : lance d'abord « Production ».":
        "This step is computed on the production trajectory: run “Production” first.",
    "Charge d'abord une structure.": "Load a structure first.",
    "Charge une structure dans l'onglet 3, puis reviens ici pour compter.":
        "Load a structure in tab 3, then come back here to count.",
    "Chaîne posée et liée. Double-clique sur le bloc CSV pour indiquer le fichier.":
        "Chain placed and linked. Double-click the CSV block to point to the file.",
    "Choisis d'abord un mode (clic sur le spectre ou dans la liste).":
        "Pick a mode first (click the spectrum or the list).",
    "Choisis d'abord une molécule ou un CSV.": "Pick a molecule or a CSV first.",
    "Choisis d'abord une orbitale dans la liste.": "Pick an orbital in the list first.",
    "Choisis le moteur et le type de docking, puis lance.":
        "Pick the engine and the docking type, then run.",
    "Choisis un complexe .pdb qui existe.": "Pick a .pdb complex that exists.",
    "Choisis un fichier PDB de complexe protéine-ligand.":
        "Pick a PDB file of a protein-ligand complex.",
    "Choisis une molécule dans l'arbre, ou déplie une catégorie qui propose un configurateur.":
        "Pick a molecule in the tree, or expand a category that offers a configurator.",
    "Choisis une molécule dans l'onglet 1 pour compter.":
        "Pick a molecule in tab 1 to count.",
    "Choisis une pose dans le tableau du docking pour voir ses interactions.":
        "Pick a pose in the docking table to see its interactions.",
    "Coche d'abord les résultats à supprimer.": "Tick the results to delete first.",
    # ---------------------------------------------------------------- commandes
    "Calculer le TMS au même niveau (δ exploitables) — mis en cache":
        "Compute TMS at the same level (usable δ) — cached",
    "Calculer les populations de Boltzmann": "Compute Boltzmann populations",
    "Calibrer les H échangeables…": "Calibrate exchangeable hydrogens…",
    "Calibrer les protons échangeables": "Calibrate exchangeable protons",
    "Chercher les conformères et les tester tous": "Search conformers and test them all",
    "Choisir la couleur…": "Choose colour…", "Choisir le CSV…": "Choose CSV…",
    "Choisir les atomes…": "Choose atoms…",
    "Choisir les familles de points critiques et les éléments affichés, puis refaire la figure.":
        "Choose the critical-point families and the elements shown, then redraw the figure.",
    "Choisir un .pdb…": "Choose a .pdb…", "Choisir un fichier .pdb local": "Choose a local .pdb file",
    "Ajouter le terme de coordination métal–donneur": "Add the metal–donor coordination term",
    "Adaptative — chaque pose a sa propre région": "Adaptive — each pose has its own region",
    "Chaîne latérale entière des résidus concernés": "Whole side chain of the residues involved",
    "Centre de la boîte": "Box centre",
    "0 = laisser OpenMM décider": "0 = let OpenMM decide",
    "Ce code + le xyz suffisent pour relancer exactement ce calcul (onglet Reproducibility) :":
        "This code plus the xyz is enough to rerun exactly this calculation (Reproducibility tab):",
    "Axe des ordonnées en transmittance (%), comme un spectre expérimental (allure qualitative)":
        "Y axis in transmittance (%), like an experimental spectrum (qualitative shape)",
})
_reclasser()

FR_EN.update({
    "Cocher tous les résultats de la session": "Tick every result of the session",
    "Code PDB (ex. 1IEP) ou fichier .pdb": "PDB code (e.g. 1IEP) or .pdb file",
    "Code de calcul": "Calculation code",
    "Code de calcul (reproductibilité)": "Calculation code (reproducibility)",
    "Code de reproductibilité — docking": "Reproducibility code — docking",
    "Code repris : tous les réglages ci-dessus viennent de ce code.":
        "Code loaded: every setting above comes from this code.",
    "Code à trois lettres (Ala-Cys-Asp…)": "Three-letter code (Ala-Cys-Asp…)",
    "Code à une lettre (ACDEFG…)": "One-letter code (ACDEFG…)",
    "Colorer seulement les atomes sélectionnés": "Colour only the selected atoms",
    "Colorer tous les atomes d'un élément :": "Colour every atom of an element:",
    "Comparative — tous les résidus vus par au moins une pose":
        "Comparative — every residue seen by at least one pose",
    "Compléter les H automatiquement": "Complete hydrogens automatically",
    "Compléter les atomes manquants des résidus": "Complete the residues' missing atoms",
    "Composants de la structure à conserver": "Parts of the structure to keep",
    "Conduite par étapes…": "Step-by-step run…", "Conduite par étapes": "Step-by-step run",
    "Conformation alternative à garder quand le cristal en propose plusieurs":
        "Alternate conformation to keep when the crystal offers several",
    "Conformères": "Conformers", "Construction de la surface…": "Building the surface…",
    "Contraintes, scan relaxé, seuils, ressources, température…":
        "Restraints, relaxed scan, thresholds, resources, temperature…",
    "Coordonnées choisies à la main": "Coordinates chosen by hand",
    "Copie tout le journal, pour le coller dans un rapport ou un message.":
        "Copies the whole log, to paste into a report or a message.",
    "Copier le SMILES": "Copy SMILES", "Copier le chemin": "Copy path",
    "Copier le rapport": "Copy report", "Copier tout le texte": "Copy all the text",
    "Couleurs d'origine (annuler les couleurs imposées)":
        "Original colours (undo the forced colours)",
    "Couleurs des atomes": "Atom colours", "Couleurs des atomes…": "Atom colours…",
    "Couper les liaisons de cette brique": "Cut this block's links",
    "Couper toutes les liaisons": "Cut every link",
    "Dessine (ou charge) d'abord la molécule à docker dans l'éditeur.":
        "Draw (or load) the molecule to dock in the editor first.",
    "Dessine d'abord une molécule.": "Draw a molecule first.",
    "Deux atomes pour un scan 1D, quatre pour un scan 2D ou 1D+1D.":
        "Two atoms for a 1D scan, four for a 2D or 1D+1D scan.",
    "Diagnostic complet (à copier-coller)": "Full diagnosis (to copy and paste)",
    "Diagnostic du rendu des surfaces…": "Surface rendering diagnosis…",
    "Distance (Å) et énergie relative (kJ/mol) de chaque image.":
        "Distance (Å) and relative energy (kJ/mol) of each image.",
    "Distance métal–donneur où le terme est maximal (distance de coordination visée)":
        "Metal–donor distance where the term peaks (target coordination distance)",
    "Docking en cours… (la graine est notée dans le code ci-dessus)":
        "Docking in progress… (the seed is recorded in the code above)",
    "Docking — résultats": "Docking — results",
    "Donne un code PDB à 4 caractères, ou choisis un fichier.":
        "Give a 4-character PDB code, or pick a file.",
    "Dossier de sortie": "Output folder", "Dossier de résultats :": "Results folder:",
    "Durées": "Durations", "Dynamique moléculaire — OpenMM": "Molecular dynamics — OpenMM",
    "Dynamique moléculaire — options": "Molecular dynamics — options",
    "Dynamique moléculaire — résultats": "Molecular dynamics — results",
    "Décaler les H échangeables (O–H, N–H, S–H)": "Shift exchangeable hydrogens (O–H, N–H, S–H)",
    "Définition de la région QM (figée)": "QM region definition (fixed)",
    "Démarrage progressif (chauffage par paliers, soluté retenu)":
        "Gradual start (stepwise heating, solute restrained)",
    "Déplacements": "Displacements", "Déplacer et orienter": "Move and orient",
    "Désigne aussi les deux atomes du couple ROUGE.": "Also pick the two atoms of the RED pair.",
    "Désigner les atomes…": "Pick the atoms…",
    "Détecter le ligand inclus dans le PDB": "Detect the ligand contained in the PDB",
    "Détermine le décalage empirique à partir d'un déplacement expérimental connu":
        "Works out the empirical offset from a known experimental shift",
    "Effacer les annotations (pKa…)": "Clear the annotations (pKa…)",
    "Enregistre le chemin complet en GIF animé, ou en MP4 si le codeur vidéo est présent.":
        "Saves the whole path as an animated GIF, or MP4 if the video encoder is present.",
    "Enregistrer cette figure…": "Save this figure…", "Enregistrer en .txt…": "Save as .txt…",
    "Enregistrer en CSV": "Save as CSV", "Enregistrer en CSV…": "Save as CSV…",
    "Enregistrer l'animation…": "Save the animation…",
    "Enregistrer l'image (PNG 600 dpi)": "Save image (PNG 600 dpi)",
    "Enregistrer l'image (PNG 600 dpi)…": "Save image (PNG 600 dpi)…",
    "Enregistrer la courbe (PNG 600 dpi)": "Save the curve (PNG 600 dpi)",
    "Enregistrer la protéine et la boîte en .glb": "Save protein and box as .glb",
    "Enregistrer le diagramme (PNG 600 dpi)": "Save the diagram (PNG 600 dpi)",
    "Enregistrer le tableau (.csv)": "Save the table (.csv)",
    "Enregistrer les surfaces en 3D (.glb)…": "Save the surfaces in 3D (.glb)…",
    "Entrées": "Inputs", "Extras du calcul": "Calculation extras",
    "Exemples de motifs (clique pour l'utiliser)": "Pattern examples (click to use)",
    "Extrémité C :": "C terminus:", "Extrémité N :": "N terminus:",
    "Facteur d'échelle des fréquences (1,00 = brut ; en DFT on utilise souvent 0,95–0,98)":
        "Frequency scaling factor (1.00 = raw; in DFT 0.95–0.98 is customary)",
    "Figure en cours de production sous cet angle…": "Figure being produced at this angle…",
    "Flèches de réaction": "Reaction arrows",
    "Fonctions de Fukui en volume disponibles — onglet « Fukui 3D ».":
        "Volumetric Fukui functions available — “Fukui 3D” tab.",
    "Fréquences à chaque image": "Frequencies at every image",
    "Garder les cofacteurs": "Keep cofactors",
    "Garder les cofacteurs (hème, NAD, FAD… : tout HETATM qui n'est ni solvant ni ion)":
        "Keep cofactors (haem, NAD, FAD… : every HETATM that is neither solvent nor ion)",
    "Garder les cofacteurs (hème, NAD…)": "Keep cofactors (haem, NAD…)",
    "Garder les hydrogènes présents dans le fichier (sinon PDBFixer les remet au pH choisi)":
        "Keep the hydrogens present in the file (otherwise PDBFixer re-adds them at the chosen pH)",
    "Grandeurs à calculer, et restrictions": "Quantities to compute, and restrictions",
    "Générer des conformères": "Generate conformers",
    "Générer les conformères": "Generate the conformers",
    "H sur carbone": "H on carbon", "Halogènes": "Halogens",
    "HMR (masse des H = 3 u) — pris en compte à la Préparation":
        "HMR (H mass = 3 u) — applied at Preparation",
    "Impossible de relire les deux ligands.": "The two ligands could not be read back.",
    "Indique le fichier CSV (colonne 1 « ID », colonne 2 « SMILES »).":
        "Point to the CSV file (column 1 “ID”, column 2 “SMILES”).",
    "Indique un code PDB (ou plusieurs séparés par « ; »).":
        "Give a PDB code (or several separated by “;”).",
    "Indique un emplacement et un nom de dossier.": "Give a location and a folder name.",
    "Indique une structure .pdb, ou dessine un ligand à simuler seul.":
        "Give a .pdb structure, or draw a ligand to simulate on its own.",
    "Insaturations espacées de 3 carbones (acides gras naturels)":
        "Unsaturations three carbons apart (natural fatty acids)",
    "Interactions de la pose choisie": "Interactions of the chosen pose",
})
_reclasser()

FR_EN.update({
    "Intégration": "Integration",
    "Journal du calcul (sortie de PDBFixer, Meeko, Vina ou smina)":
        "Calculation log (output of PDBFixer, Meeko, Vina or smina)",
    "Journal et crédits": "Log and credits",
    "La chimie du ligand n'a pas pu être reconstruite à partir des seules coordonnées.":
        "The ligand chemistry could not be rebuilt from the coordinates alone.",
    "La molette grossit la figure ; ce bouton revient au cadrage complet.":
        "The wheel zooms the figure; this button returns to the full frame.",
    "La molécule actuellement dessinée": "The molecule currently drawn",
    "La molécule est vide.": "The molecule is empty.",
    "Lance d'abord le script.": "Run the script first.",
    "Lance d'abord un criblage.": "Run a screening first.",
    "Lance d'abord un docking et choisis une pose.": "Run a docking and pick a pose first.",
    "Lance d'abord un scan complet.": "Run a full scan first.",
    "Lance d'abord un scan à deux coordonnées.": "Run a two-coordinate scan first.",
    "Lance d'abord un scan.": "Run a scan first.",
    "Lance un docking : les poses et les interactions s'afficheront ici.":
        "Run a docking: the poses and the interactions will appear here.",
    "Lancer l'analyse QTAIM": "Run the QTAIM analysis", "Lancer le docking": "Run the docking",
    "Le fichier d'orbitales n'a pas pu être relu.": "The orbital file could not be read back.",
    "Le plan de projection de la figure imprimée devient celui que tu vois ici.":
        "The printed figure's projection plane becomes the one you see here.",
    "Le travail de figures de cette pose est absent.": "This pose's figure job is missing.",
    "Les conformères dont le poids de Boltzmann est inférieur à ce seuil sont ignorés":
        "Conformers whose Boltzmann weight falls below this threshold are ignored",
    "Les deux ligands superposés, avec un code couleur, et l'image enregistrable en 600 dpi.":
        "The two ligands superimposed, colour-coded, and the image saveable at 600 dpi.",
    "Lier les blocs proches": "Link nearby blocks",
    "Lilian — criblage virtuel et calcul de propriétés":
        "Lilian — virtual screening and property calculation",
    "Lobes : il faut un fichier molden (xtb GFN1/GFN2).":
        "Lobes: a molden file is required (xtb GFN1/GFN2).",
    "Masque les bandes latérales et le catalogue : tout l'écran pour les briques":
        "Hides the side bars and the catalogue: the whole screen for the blocks",
    "Masquer les charges": "Hide the charges", "Masquer les lobes": "Hide the lobes",
    "Masquer les valeurs sur la molécule": "Hide the values on the molecule",
    "Modifier la configuration": "Change the configuration",
    "Modifier la configuration du calcul": "Change the calculation configuration",
    "Molécule vide : rien à détecter.": "Empty molecule: nothing to detect.",
    "Molécules de l'air": "Air molecules",
    "Montrer le ligand co-cristallisé": "Show the co-crystallised ligand",
    "Moteurs de calcul (xtb, PySCF, docking, MD)…":
        "Calculation engines (xtb, PySCF, docking, MD)…",
    # --- image importée dans l'éditeur 2D --------------------------------------------------------
    "Importer une image (PNG, JPEG)…": "Import an image (PNG, JPEG)…",
    "Importer une image": "Import an image",
    "Image importée : déplacer, redimensionner (coins et milieux de bord, "
    "Maj garde les proportions), Suppr efface.\n"
    "Pour en poser une : Fichier → Importer une image…":
        "Imported image: move, resize (corners and edge midpoints, Shift keeps the aspect ratio), "
        "Delete removes it.\nTo place one: File → Import an image…",
    "Importer une image PNG ou JPEG et la poser sur la page.":
        "Import a PNG or JPEG image and place it on the page.",
    "Importer une image (PNG, JPEG) et la poser sur la page.\n"
    "Une fois posée : la déplacer, la redimensionner par les coins et les milieux de bord "
    "(Maj garde les proportions), Suppr l'efface.":
        "Import an image (PNG, JPEG) and place it on the page.\n"
        "Once placed: move it, resize it from the corners and edge midpoints (Shift keeps the "
        "aspect ratio), Delete removes it.",
    "Pose une image derrière le dessin : on décalque une figure d'article ou "
    "une photo de cahier, puis on la retire.":
        "Places an image behind the drawing: you trace over a figure from a paper or a photo "
        "of a notebook page, then remove it.",
    "Ce fichier n'a pas pu être lu comme une image PNG ou JPEG.":
        "This file could not be read as a PNG or JPEG image.",
    "L'éditeur 2D n'est pas ouvert.": "The 2D editor is not open.",
    "verrouillée": "locked",
    # --- personnalisation de chaque figure du dock QTAIM/MM --------------------------------------
    "Personnaliser cette figure…": "Customize this figure…",
    "Les réglages de la figure affichée — ils diffèrent d'une figure à "
    "l'autre — puis la figure est refaite avec.":
        "The settings of the figure on screen — they differ from one figure to the next — then the "
        "figure is redrawn with them.",
    "Valeurs par défaut": "Default values",
    "Remet les réglages d'origine de cette figure.": "Restores this figure's original settings.",
    "Aucune figure sélectionnée.": "No figure selected.",
    "Figure en cours…": "Drawing the figure…",
    "Cette figure n'a pas de réglage.": "This figure has no settings.",
    # --- onglet Info remanié -------------------------------------------------------------------
    "Infos": "Info", "Détails": "Details", "Crédits": "Credits", "Journal": "Changelog",
    "Moteurs": "Engines",
    "Aller voir le calcul quantique": "Go to quantum chemistry",
    "Aller voir le docking": "Go to docking",
    "Aller voir la dynamique": "Go to molecular dynamics",
    "Fermer": "Close",
    "Logiciels intégrés": "Bundled software",
    "Où trouver quoi": "Where to find what",
    "Références à citer": "References to cite",
    "Licences": "Licenses",
    "Logiciel": "Software", "Version": "Version", "Licence": "License", "Auteurs": "Authors",
    "Rôle dans Lilian": "Role in Lilian", "Source": "Source",
    "Ouvre le panneau de chimie quantique (xtb, PySCF, orbitales, Fukui, IR, scan).":
        "Opens the quantum chemistry panel (xtb, PySCF, orbitals, Fukui, IR, scan).",
    "Ouvre le panneau de docking (Vina, smina, poses, interactions).":
        "Opens the docking panel (Vina, smina, poses, interactions).",
    "Ouvre le panneau de dynamique moléculaire (préparation, équilibrage, production).":
        "Opens the molecular dynamics panel (preparation, equilibration, production).",
    "Mots-clés du calcul": "Calculation keywords",
    "Moyenner les atomes équivalents (les 3 H d'un méthyle = un signal)":
        "Average equivalent atoms (a methyl's 3 H = one signal)",
    "Multiplicité impossible": "Impossible multiplicity",
    "Métalloprotéines (smina) — terme de coordination":
        "Metalloproteins (smina) — coordination term",
    "Méthode et limites": "Method and limits", "N-acétylée (Ac–)": "N-acetylated (Ac–)",
    "Niveaux de théorie": "Levels of theory", "Nom du dossier": "Folder name",
    "Numéros": "Numbers",
    "Optimisation de géométrie complète (MMFF94, plusieurs conformères)":
        "Full geometry optimisation (MMFF94, several conformers)",
    "Optimiser chaque conformère avant les écrans": "Optimise each conformer before the screens",
    "Options avancées": "Advanced options", "Ordre des blocs": "Block order",
    "Ouvre le journal dans une grande fenêtre, où il se lit et se sélectionne confortablement.":
        "Opens the log in a large window, comfortable to read and to select from.",
    "Ouvrir dans le tableur par défaut": "Open in the default spreadsheet",
    "Ouvrir le criblage et le calcul de propriétés…":
        "Open screening and property calculation…",
    "Ouvrir le dossier de la pose": "Open the pose folder", "Ouvrir le rapport": "Open the report",
    "Paramètres de l'étape sélectionnée": "Settings of the selected step",
    "Pas de Fukui : lance « Fukui + charges ».": "No Fukui: run “Fukui + charges”.",
    "Pas de charges disponibles : lance d'abord un calcul.":
        "No charges available: run a calculation first.",
    "Pas de déplacements pour ce mode.": "No displacements for this mode.",
    "Pas de poses à comparer.": "No poses to compare.",
    "Personnaliser le graphe QTAIM": "Customise the QTAIM graph",
    "Phase gaz (le vide n'est pas un défaut : préfère « Air »)":
        "Gas phase (vacuum is not a default: prefer “Air”)",
    "Phase gaz (xtb n'a pas de modèle « air »)": "Gas phase (xtb has no “air” model)",
    "Place le plan sur ces trois atomes, numérotés comme dans le tableau.":
        "Places the plane on these three atoms, numbered as in the table.",
    "Plan de coupe": "Cutting plane", "Plan moyen de toute la région": "Mean plane of the whole region",
    "Plan moyen du ligand": "Mean plane of the ligand",
    "Plusieurs tirages : travail moyen et estimation de Jarzynski":
        "Several pulls: mean work and Jarzynski estimate",
    "Points sur la plus grande dimension de la grille, à régler AVANT de lancer le calcul.":
        "Points along the grid's largest dimension, to set BEFORE running the calculation.",
    "Prendre le ligand dessiné dans l'éditeur": "Take the ligand drawn in the editor",
    "Préparation du récepteur, métaux, score, métalloprotéines, redocking":
        "Receptor preparation, metals, scoring, metalloproteins, redocking",
    "Prêt.": "Ready.", "Prêt": "Ready",
    "Prêt. Les écrans GIAO durent plusieurs minutes : l'avancement s'affiche ci-dessus.":
        "Ready. GIAO screens take several minutes: progress is shown above.",
    "RDKit est nécessaire pour exporter le ligand de l'éditeur.":
        "RDKit is required to export the ligand from the editor.",
    "RMN quantique (GIAO) — conformères, Boltzmann, TMS…":
        "Quantum NMR (GIAO) — conformers, Boltzmann, TMS…",
    "RMN quantique": "Quantum NMR",
    "Rapport copié.": "Report copied.", "Recadrer la figure (zoom ×1)": "Reframe the figure (zoom ×1)",
    "Recentrer la vue sur la molécule": "Recentre the view on the molecule",
    "Recherche des points critiques…": "Searching for critical points…",
    "Rechercher dans toutes les catégories (nom, code, remarque)…":
        "Search every category (name, code, note)…",
    "Reconstruire les résidus manquants (boucles)": "Rebuild the missing residues (loops)",
    "Reconstruire les résidus manquants (boucles) — à utiliser en connaissance de cause":
        "Rebuild the missing residues (loops) — use knowingly",
    "Redocking : reprendre un calcul à l'identique": "Redocking: repeat a calculation identically",
    "Refaire la figure 2D sous cet angle": "Redraw the 2D figure at this angle",
    "Refaire les cartes sous cet angle": "Redraw the maps at this angle",
    "Refait la figure de la galerie avec ce plan, pour qu'elle reste avec la pose.":
        "Redraws the gallery figure with this plane, so it stays with the pose.",
    "Remplacer la figure": "Replace the figure",
    "Rendre leur couleur d'élément aux atomes sélectionnés":
        "Give the selected atoms their element colour back",
    "Rendu des surfaces": "Surface rendering",
    "Rendu des surfaces : carte graphique ou processeur. Cliquer pour le diagnostic complet.":
        "Surface rendering: graphics card or processor. Click for the full diagnosis.",
    "Rendu par le processeur (choix forcé). Cliquer pour le diagnostic.":
        "Rendered by the processor (forced choice). Click for the diagnosis.",
    "Retirer un hydrogène ajouté": "Remove an added hydrogen",
    "Revenir au choix du moteur et du type de docking.":
        "Back to the choice of engine and docking type.",
    "Rien à ajouter": "Nothing to add", "Rien à annuler.": "Nothing to undo.",
    "Rouvrir le résultat": "Reopen the result", "Réglages": "Settings",
    "Réglages de cette brique…": "This block's settings…",
})
_reclasser()

FR_EN.update({
    "Réglages généraux": "General settings", "Réinitialiser le style": "Reset the style",
    "Répartir la masse des hydrogènes (permet un pas plus long)":
        "Repartition the hydrogen mass (allows a longer timestep)",
    "Résidus à retirer du récepteur, par nom (NAG) ou par résidu précis (GLU286A)":
        "Residues to strip from the receptor, by name (NAG) or by exact residue (GLU286A)",
    "SMD — tirage à vitesse constante": "SMD — constant-velocity pulling",
    "Scan relaxé : choisir les deux atomes…": "Relaxed scan: choose the two atoms…",
    "Scan relaxé — choisir les deux atomes…": "Relaxed scan — choose the two atoms…",
    "Scan — type de balayage": "Scan — sweep type",
    "Shaping : la molécule suit quand on déplace un atome (vert = actif)":
        "Shaping: the molecule follows when an atom is moved (green = on)",
    "Signes et texte entre les molécules": "Signs and text between the molecules",
    "Superposition : pose calculée vs ligand co-cristallisé":
        "Overlay: computed pose vs co-crystallised ligand",
    "Superposition — pose calculée et ligand co-cristallisé":
        "Overlay — computed pose and co-crystallised ligand",
    "Supprimer ce conformère": "Delete this conformer",
    "Sur le ligand co-cristallisé": "On the co-crystallised ligand",
    "Surfaces dessinées par la carte graphique": "Surfaces drawn by the graphics card",
    "Système": "System",
    "Système, champ de force, intégration, durées, SMD, umbrella sampling":
        "System, force field, integration, durations, SMD, umbrella sampling",
    "Sélection annulée. « Extras → Scan relaxé » pour recommencer.":
        "Selection cleared. “Extras → Relaxed scan” to start again.",
    "Séquence écrite 5' → 3'.": "Sequence written 5' → 3'.", "Série ω :": "ω series:",
    "Tableau copié (collable dans un tableur).": "Table copied (paste into a spreadsheet).",
    "Tableau périodique": "Periodic table", "Tableau périodique…": "Periodic table…",
    "Taille de l'atome…": "Atom size…",
    "Taille de la boîte autour du ligand co-cristallisé (détecté automatiquement)":
        "Box size around the co-crystallised ligand (detected automatically)",
    "Taille déduite de la plus grande molécule à tester":
        "Size derived from the largest molecule to test",
    "Taille fixée à la main.": "Size set by hand.",
    "Test QM : compter les atomes et lister les résidus":
        "QM test: count the atoms and list the residues",
    "Texte « Materials and Methods » des résultats cochés (avec références)":
        "“Materials and Methods” text for the ticked results (with references)",
    "Tout ce qu'il faut pour la dynamique est présent.":
        "Everything the dynamics needs is present.",
    "Détail dans le journal du moteur.": "Details in the engine log.",
    "Tout ce que le criblage a écrit : avancement, avertissements, plantages":
        "Everything the screening wrote: progress, warnings, crashes",
    "Tout remettre à la palette (annule toutes les colorations)":
        "Reset everything to the palette (undoes every colouring)",
    "Toutes les liaisons sont coupées.": "Every link is cut.",
    "Tutoriels et fiches d'apprentissage : à venir (interface, DFT pas à pas, docking, MD…).":
        "Tutorials and learning sheets: coming (interface, DFT step by step, docking, MD…).",
    "Type de charges :": "Charge type:", "Umbrella sampling et PMF": "Umbrella sampling and PMF",
    "Un projet doit garder au moins une session.": "A project must keep at least one session.",
    "Une liste de SMILES dans un fichier CSV": "A list of SMILES in a CSV file",
    "Une seule pose : rien à comparer.": "Only one pose: nothing to compare.",
    "Vinardo (reparamétrée)": "Vinardo (reparameterised)",
    "Voir le ligand détecté en 2D": "See the detected ligand in 2D",
    "Voir les résultats": "See the results", "Vue 3D du graphe QTAIM…": "3D view of the QTAIM graph…",
    "Vérification des moteurs…": "Checking the engines…",
    "Vérifier et lire les versions": "Check and read the versions",
    "aléatoire": "random", "arrêt demandé…": "stop requested…",
    "auto — ou x;y;z (Å)": "auto — or x;y;z (Å)",
    "cartes en cours de production sous cet angle…": "maps being produced at this angle…",
    "chaînes prêtes à l'emploi…": "ready-made chains…",
    "code PDB à 4 caractères (ex. 1HVR) ou chemin d'un fichier":
        "4-character PDB code (e.g. 1HVR) or a file path",
    "colle ici un code LIL1,VINA,… (ou LIL1,MDOCK,…) puis « Reprendre »":
        "paste a LIL1,VINA,… code here (or LIL1,MDOCK,…) then “Resume”",
    "complexe protéine + ligand au format .pdb, ou code PDB à 4 caractères":
        "protein + ligand complex in .pdb format, or a 4-character PDB code",
    "dossier où seront écrits trajectoire, graphiques et rapport":
        "folder where trajectory, plots and report will be written",
    "ester méthylique (–COOCH₃)": "methyl ester (–COOCH₃)",
    "ex. NAG, SO4, ou GLU286A — séparés par des virgules":
        "e.g. NAG, SO4, or GLU286A — comma separated",
    "f⁺ nucléophile": "f⁺ nucleophilic", "f⁻ électrophile": "f⁻ electrophilic",
    "journal copié dans le presse-papiers": "log copied to the clipboard",
    "ligand séparé (.sdf/.mol2) — seulement si le PDB n'en contient pas":
        "separate ligand (.sdf/.mol2) — only if the PDB contains none",
    "masquer le catalogue": "hide the catalogue", "nom du dossier à créer": "name of the folder to create",
    "ou un .sdf / .mol de ligand": "or a ligand .sdf / .mol",
    "plusieurs cibles : séparées par « ; »": "several targets: separated by “;”",
    "propriétés : CSV → standardiser → physico-chimie → accessibilité":
        "properties: CSV → standardise → physicochemistry → accessibility",
    "reprendre où ça s'était arrêté": "resume where it stopped",
    "smina (métalloprotéines)": "smina (metalloproteins)",
    # Le panneau des moteurs a quitté le menu DFT pour l'onglet Info : les renvois suivent.
    "smina est absent de cette installation (Info → Moteurs pour le détail).":
        "smina is missing from this installation (Info → Engines for details).",
    "smina est absent de cette installation — voir Info → Moteurs": "smina is missing from this installation — see Info → Engines",
    "Info → Moteurs pour le détail.": "Info → Engines for details.",
    "Info → Moteurs → Vérifier pour le détail ;": "Info → Engines → Check for details;",
    "Info → Moteurs → Vérifier donne le détail complet.":
        "Info → Engines → Check gives the full detail.",
    "vide = aléatoire (notée dans le code)": "empty = random (recorded in the code)",
    "vide = aléatoire (notée ensuite dans le code)": "empty = random (recorded in the code after)",
    "zoom inversé": "inverted zoom",
    "« ligand », « protein », « backbone », ou des numéros de résidus séparés par des virgules":
        "“ligand”, “protein”, “backbone”, or comma-separated residue numbers",
    "À quoi correspond chaque partie d'un code ?": "What each part of a code means",
    "Échec — le journal ci-dessous dit à quelle étape.":
        "Failed — the log below says at which step.",
    "Échelle": "Scale",
    "Écrire les H des hétéroatomes (O—H) plutôt que groupés (OH)":
        "Write heteroatom hydrogens (O—H) rather than grouped (OH)",
    "Écrire les valeurs extrêmes sur la surface": "Write the extreme values on the surface",
    "Épaisseur de la liaison…": "Bond thickness…",
    "Étapes (clique sur une étape pour régler ses paramètres)":
        "Steps (click a step to set its parameters)",
    "— charge une structure dans l'onglet 3 —": "— load a structure in tab 3 —",
    "↶ Annuler (Ctrl+Z)": "↶ Undo (Ctrl+Z)", "■ Arrêter l'animation": "■ Stop the animation",
    "▶ Analyser la densité": "▶ Analyse the density",
    "▶ Lancer l'analyse QTAIM sur les poses retenues":
        "▶ Run the QTAIM analysis on the selected poses",
    "▶ Lancer la RMN": "▶ Run the NMR",
    "▶ Lancer le docking de tous les conformères": "▶ Dock every conformer",
    "▶ Lancer le scan relaxé": "▶ Run the relaxed scan", "▶ Lancer le script": "▶ Run the script",
    "◉ Afficher les lobes de l'orbitale choisie": "◉ Show the chosen orbital's lobes",
    "✔ Aucune fréquence imaginaire : minimum local confirmé.":
        "✔ No imaginary frequency: local minimum confirmed.",
    "⟲ Suivre le mode imaginaire et ré-optimiser":
        "⟲ Follow the imaginary mode and re-optimise",
})

#: Morceaux traduits à l'intérieur des messages composés à l'exécution.
MORCEAUX.update({
    "Résultat rouvert depuis": "Result reopened from",
    "Dossier de travail": "Working folder", "Dossier de résultats": "Results folder",
    "Étapes déjà franchies dans ce dossier": "Steps already completed in this folder",
    "Durée réelle": "Wall-clock time", "Atomes du soluté": "Solute atoms",
    "Atomes solvatés": "Solvated atoms", "Résidus": "Residues",
    "Énergie avant minimisation": "Energy before minimisation",
    "Énergie après minimisation": "Energy after minimisation",
    "Résidus sans modèle": "Residues without a template", "Tâche": "Task",
    "plateforme": "platform", "fils de calcul": "compute threads",
    "cœurs disponibles": "cores available", "précision": "precision",
    "Échec": "Failed",
    "Erreur": "Error", "ERREUR": "ERROR", "Attention": "Warning", "ATTENTION": "WARNING",
    "Calcul terminé": "Calculation finished", "Calcul en cours": "Calculation running",
    "Terminé": "Finished", "en cours": "running", "annulé": "cancelled",
    "Temps restant estimé": "Estimated time remaining",
    "Projet enregistré": "Project saved", "secondes": "seconds", "minutes": "minutes",
    "heures": "hours", "jours": "days",
})
_reclasser()

FR_EN.update({
    # ---------------------------------------------------------------- édition 2D
    "Afficher / cacher les H explicites (2D)": "Show / hide explicit hydrogens (2D)",
    "Afficher f⁺ (attaque nucléophile)": "Show f⁺ (nucleophilic attack)",
    "Afficher f⁻ (attaque électrophile)": "Show f⁻ (electrophilic attack)",
    "Afficher le SMILES sous la molécule": "Show the SMILES under the molecule",
    "Afficher le descripteur dual (f⁺ − f⁻)": "Show the dual descriptor (f⁺ − f⁻)",
    "Afficher les charges": "Show the charges",
    "Ajouter une charge +": "Add a + charge", "Ajouter une charge −": "Add a − charge",
    "Doublet non liant (clics successifs : 1 à 4)": "Lone pair (successive clicks: 1 to 4)",
    "Demi-flèche courbe (radical)": "Curved half-arrow (radical)",
    "Flèche courbe (paire d'électrons)": "Curved arrow (electron pair)",
    "Flèche de réaction  →": "Reaction arrow  →", "Flèche pointillée  ⇢": "Dashed arrow  ⇢",
    "Pas de réaction (barrée)": "No reaction (crossed out)",
    "Liaison en coin plein (stéréochimie)": "Wedge bond (stereochemistry)",
    "Liaison hachurée (stéréochimie)": "Hashed bond (stereochemistry)",
    "Main : déplacer la page, ou un atome seul (molette = zoom)":
        "Hand: move the page, or a single atom (wheel = zoom)",
    "Mesurer : 2 atomes = distance, 3 = angle, 4 = dièdre":
        "Measure: 2 atoms = distance, 3 = angle, 4 = dihedral",
    "Déplacer un atome ou la sélection": "Move an atom or the selection",
    "Déplacement (perles)": "Move (beads)", "Palette d'éléments": "Element palette",
    "Couleur des atomes sélectionnés (et des suivants)":
        "Colour of the selected atoms (and the next ones)",
    "Couleur du fond 3D": "3D background colour",
    "Effacer les annotations": "Clear the annotations",
    "Taille de l'atome": "Atom size", "Épaisseur de la liaison": "Bond thickness",
    "Ajouter la molécule « CAT » au dessin": "Add the “CAT” molecule to the drawing",
    "Molécules de l'air : en choisir, ou tout ajouter d'un coup":
        "Air molecules: pick some, or add them all at once",
    "Boules et bâtons": "Ball and stick", "Mode de la sphère": "Sphere mode",
    "Opacité": "Opacity", "Échelle de couleurs": "Colour scale",
    "Bleu–blanc–rouge (inversé)": "Blue–white–red (inverted)", "Niveaux de gris": "Greyscale",
    "Noir (défaut)": "Black (default)", "Français": "French", "Anglais": "English",
    # ---------------------------------------------------------------- quantique
    "Niveau de théorie": "Level of theory", "Fonction de base": "Basis function",
    "Multiplicité": "Multiplicity", "Mémoire": "Memory", "Cœurs": "Cores",
    "Mots-clés du calcul": "Calculation keywords", "Modèle de solvatation": "Solvation model",
    "CAM-B3LYP — Séparation de portée": "CAM-B3LYP — Range separation",
    "LC-BLYP — Séparation de portée": "LC-BLYP — Range separation",
    "Charges atomiques (après calcul)": "Atomic charges (after calculation)",
    "Coordonnée : maximum": "Coordinate: maximum", "Coordonnée : minimum": "Coordinate: minimum",
    "Plage d'énergie": "Energy range", "Décalages": "Offsets",
    "Nombre maximum de conformères": "Maximum number of conformers",
    "Prédire logP (Crippen) et propriétés": "Predict logP (Crippen) and properties",
    # ---------------------------------------------------------------- docking
    "AutoDock Vina — redocking (ligand co-cristallisé, RMSD)":
        "AutoDock Vina — redocking (co-crystallised ligand, RMSD)",
    "AutoDock Vina — une molécule sur plusieurs cibles":
        "AutoDock Vina — one molecule against several targets",
    "Boîte": "Box", "Centre de boîte": "Box centre", "Marge de boîte": "Box margin",
    "Fonction de score": "Scoring function", "Dock poussé": "Thorough docking",
    "Poses et interactions": "Poses and interactions", "RMSD des poses": "Pose RMSD",
    "Meilleure pose + protéine (.pdb)": "Best pose + protein (.pdb)",
    "Chaînes gardées": "Chains kept", "Métaux conservés": "Metals kept",
    "Altloc gardée": "Altloc kept", "Coordination métallique": "Metal coordination",
    "Poids par contact idéal": "Weight per ideal contact", "Distance visée": "Target distance",
    "Contact défavorable": "Unfavourable contact", "Liaison hydrogène": "Hydrogen bond",
    "Liaison halogène": "Halogen bond", "Empilement π–π (parallèle)": "π–π stacking (parallel)",
    # ---------------------------------------------------------------- dynamique
    "Champ de force": "Force field", "Champ de force du ligand": "Ligand force field",
    "Modèle d'eau": "Water model", "Forme de la boîte": "Box shape",
    "Dodécaèdre rhombique (≈ 29 % d'eau en moins)":
        "Rhombic dodecahedron (≈ 29% less water)",
    "Octaèdre tronqué (≈ 23 % en moins)": "Truncated octahedron (≈ 23% less)",
    "Intégrateur": "Integrator", "Pas de temps": "Timestep",
    "Rayon de coupure": "Cutoff radius", "Minimisation (itérations)": "Minimisation (iterations)",
    "Minimisation seule (vérifier un système)": "Minimisation only (check a system)",
    "Dynamique classique (équilibrage + production)":
        "Classical dynamics (equilibration + production)",
    "PMF par WHAM (à partir d'un umbrella sampling)":
        "PMF by WHAM (from an umbrella sampling)",
    "Groupe tiré": "Pulled group", "Groupe de référence": "Reference group",
    "Raideur du ressort": "Spring stiffness", "Raideur des fenêtres": "Window stiffness",
    "Déplacement total": "Total displacement", "Nombre de tirages": "Number of pulls",
    "Nombre de fenêtres": "Number of windows", "Production par fenêtre": "Production per window",
    "Classes du WHAM": "WHAM bins",
    # ---------------------------------------------------------------- divers
    "Diagnostic du rendu des surfaces": "Surface rendering diagnosis",
    "Enregistrer le projet sous": "Save project as",
    "Enregistrer les surfaces en 3D (.glb)": "Save the surfaces in 3D (.glb)",
    "Importer une molécule": "Import a molecule",
    "Moteurs de calcul (xtb, PySCF, docking, MD)": "Calculation engines (xtb, PySCF, docking, MD)",
    "Ouvrir le criblage et le calcul de propriétés": "Open screening and property calculation",
    "RMN quantique (GIAO) — conformères, Boltzmann, TMS":
        "Quantum NMR (GIAO) — conformers, Boltzmann, TMS",
    "Ajouter les H selon le pH": "Add hydrogens for pH",
    "Copier la page en 600 dpi : un Ctrl+V suffit ensuite":
        "Copy the page at 600 dpi: a Ctrl+V is then enough",
    "0 (masquée)": "0 (hidden)",
})

#: Noms de solvants et autres mots qui apparaissent DANS des textes composés (« Acétone (ε = … ) »).
MORCEAUX.update({
    "Acide acétique": "Acetic acid", "Acétone": "Acetone", "Acétonitrile": "Acetonitrile",
    "Benzène": "Benzene", "Dichlorométhane": "Dichloromethane", "Méthanol": "Methanol",
    "Éthanol": "Ethanol", "Chloroforme": "Chloroform", 
    "chloroforme deutéré": "deuterated chloroform", "eau deutérée": "heavy water",
    "Toluène": "Toluene", "Cyclohexane": "Cyclohexane", "Hexane": "Hexane",
    "Diméthylsulfoxyde": "Dimethyl sulfoxide", "Tétrahydrofurane": "Tetrahydrofuran",
    "Pyridine": "Pyridine", "Ammoniac": "Ammonia", 
    
})
_reclasser()

FR_EN.update({
    "AutoDock Vina — dock poussé (on choisit ce qu'on garde de la structure)":
        "AutoDock Vina — thorough docking (you choose what to keep of the structure)",
    "AutoDock Vina — dock simple (un PDB + le ligand de l'éditeur)":
        "AutoDock Vina — simple docking (a PDB + the editor's ligand)",
    "Dessin : atome, liaison, clic sur une liaison = simple/double/triple":
        "Drawing: atom, bond, click a bond = single/double/triple",
    "Dessiner : clic = atome / changer l'élément · glisser = liaison":
        "Draw: click = atom / change the element · drag = bond",
    "Dessiner une molécule depuis un SMILES (ajoutée au dessin)":
        "Draw a molecule from a SMILES (added to the drawing)",
    "Déplacer / sélectionner (double-clic = toute la molécule)":
        "Move / select (double-click = the whole molecule)",
    "Enregistrer la page en PNG 600 dpi (sans les barres d'outils)":
        "Save the page as a 600 dpi PNG (without the toolbars)",
    "Les deux distances balayent toute leur grille : surface d'énergie.":
        "Both distances sweep their whole grid: an energy surface.",
    "Navigation : tourner (clic gauche), déplacer (clic droit), zoom (molette)":
        "Navigation: rotate (left click), pan (right click), zoom (wheel)",
    "PAINS : détecter et colorer en rouge (re-clic pour retirer)":
        "PAINS: detect and colour red (click again to remove)",
    "Renommer la session": "Rename the session", "Residues retirés": "Residues removed",
    "Régénérer la 3D depuis ce dessin (stéréochimie)":
        "Rebuild the 3D from this drawing (stereochemistry)",
    "Résidu du ligand": "Ligand residue", "Résonance  ↔": "Resonance  ↔",
    "Rétrosynthèse  ⇒": "Retrosynthesis  ⇒", "SCAN — Méta-GGA": "SCAN — Meta-GGA",
    "TPSS — Méta-GGA": "TPSS — Meta-GGA", "r²SCAN — Méta-GGA": "r²SCAN — Meta-GGA",
    "ωB97X — Séparation de portée": "ωB97X — Range separation",
    "Seuil de population": "Population threshold", "Sphères": "Spheres",
    "Style de rendu": "Rendering style",
    "Supprimer un atome ou une liaison": "Delete an atom or a bond",
    "Sélectionner une zone (double-clic = toute la molécule)":
        "Select an area (double-click = the whole molecule)",
    "Taille de la sphère armillaire": "Armillary sphere size", "Température": "Temperature",
    "Très colorée": "Very colourful",
    "Umbrella sampling (fenêtres le long d'une coordonnée)":
        "Umbrella sampling (windows along a coordinate)",
    "la même molécule sur plusieurs métalloprotéines":
        "the same molecule against several metalloproteins",
    "la même molécule sur plusieurs protéines, d'affilée":
        "the same molecule against several proteins, in a row",
    "le moteur de référence, rapide et bien validé":
        "the reference engine, fast and well validated",
    "ligand co-cristallisé et RMSD, avec le terme métal":
        "co-crystallised ligand and RMSD, with the metal term",
    "mêmes réglages fins, avec le terme métal": "the same fine settings, with the metal term",
    "on redocke le ligand co-cristallisé et on mesure le RMSD":
        "the co-crystallised ligand is redocked and the RMSD measured",
    "pH de protonation": "Protonation pH",
    "smina (métalloprotéines) — dock poussé": "smina (metalloproteins) — thorough docking",
    "smina (métalloprotéines) — dock simple": "smina (metalloproteins) — simple docking",
    "smina (métalloprotéines) — redocking (RMSD)": "smina (metalloproteins) — redocking (RMSD)",
    "smina (métalloprotéines) — une molécule sur plusieurs cibles":
        "smina (metalloproteins) — one molecule against several targets",
    "un PDB (ou un code) + la molécule de l'éditeur":
        "a PDB (or a code) + the editor's molecule",
    "un PDB + la molécule, boîte centrée sur le métal":
        "a PDB + the molecule, box centred on the metal",
    "van der Waals (bordure de poche)": "van der Waals (pocket rim)",
    "Électron célibataire (radical)": "Unpaired electron (radical)",
    "Équilibrage par fenêtre": "Equilibration per window",
    "── Méta-GGA ──": "── Meta-GGA ──", "── Spécialisées ──": "── Specialised ──",
    "── Séparation de portée ──": "── Range separation ──",
})
MORCEAUX.update({"Éther diéthylique": "Diethyl ether", "Méta-GGA": "Meta-GGA",
                 "Séparation de portée": "Range separation",
                 "Spécialisées": "Specialised", "Hybrides": "Hybrids",
                 "Double hybrides": "Double hybrids", "Semi-empirique": "Semi-empirical"})
_reclasser()

FR_EN.update({
    "<b>Analyse topologique de la densité (QTAIM)</b> — points critiques de ρ, classés par les "
    "signes des valeurs propres de sa hessienne.":
        "<b>Topological analysis of the density (QTAIM)</b> — critical points of ρ, classified by "
        "the signs of its Hessian's eigenvalues.",
    "<b>Convergence SCF resserrée</b><br>Critère de convergence plus sévère. À activer pour les "
    "fréquences, la RMN et tout ce qui dérive l'énergie : une SCF relâchée produit des dérivées "
    "bruitées.":
        "<b>Tighter SCF convergence</b><br>A stricter convergence criterion. Turn it on for "
        "frequencies, NMR and anything that differentiates the energy: a loose SCF produces noisy "
        "derivatives.",
    "<b>Convergence géométrique resserrée</b><br>Seuils de gradient et de déplacement plus sévères. "
    "Indispensable avant des fréquences propres sur une molécule souple.":
        "<b>Tighter geometric convergence</b><br>Stricter gradient and displacement thresholds. "
        "Indispensable before clean frequencies on a floppy molecule.",
    "<b>Déplacements chimiques (GIAO)</b><br>Écrans RMN ¹H et ¹³C par la méthode GIAO. Demande une "
    "géométrie optimisée pour avoir un sens, et une base correcte : avec une base minimale les "
    "valeurs sont fantaisistes.":
        "<b>Chemical shifts (GIAO)</b><br>¹H and ¹³C NMR shieldings by the GIAO method. Needs an "
        "optimised geometry to mean anything, and a decent basis set: with a minimal basis the "
        "values are nonsense.",
    "<b>Fonctions de Fukui</b> par trois états de charge sur la même géométrie. Vert : région "
    "positive, le site réactif. Rouge foncé : région négative.<br><span style='color:#FFB74D'>"
    "Demande un niveau PySCF. En GFN-xtb, l'onglet « Charges / Fukui » donne les indices condensés "
    "par atome.</span>":
        "<b>Fukui functions</b> from three charge states on the same geometry. Green: positive "
        "region, the reactive site. Dark red: negative region.<br><span style='color:#FFB74D'>"
        "Requires a PySCF level. With GFN-xtb, the “Charges / Fukui” tab gives the condensed "
        "per-atom indices.</span>",
    "<b>Fonctions de Fukui</b><br>Trois calculs (N, N+1, N−1) pour situer les sites nucléophiles et "
    "électrophiles. En semi-empirique on obtient les indices condensés par atome, en DFT les lobes "
    "volumiques.":
        "<b>Fukui functions</b><br>Three calculations (N, N+1, N−1) to locate the nucleophilic and "
        "electrophilic sites. Semi-empirical gives the condensed per-atom indices, DFT the "
        "volumetric lobes.",
    "<b>Fréquences de vibration</b><br>Dérivées secondes : spectre infrarouge, énergie de point zéro, "
    "et vérification de la nature du point trouvé (aucune fréquence imaginaire pour un minimum, une "
    "seule pour un état de transition).":
        "<b>Vibrational frequencies</b><br>Second derivatives: infrared spectrum, zero-point "
        "energy, and a check on the nature of the point found (no imaginary frequency for a "
        "minimum, exactly one for a transition state).",
    "<b>Grille d'intégration fine</b><br>Grille DFT plus dense. Nécessaire pour les méta-GGA (SCAN, "
    "r²SCAN, M06-2X), dont les énergies oscillent sur une grille standard.":
        "<b>Fine integration grid</b><br>A denser DFT grid. Required for meta-GGAs (SCAN, r²SCAN, "
        "M06-2X), whose energies wobble on a standard grid.",
    "<b>Optimisation d'état de transition</b><br>Monte vers le point selle au lieu de descendre. "
    "Demande une géométrie de départ déjà proche du col, et doit TOUJOURS être suivie de Freq : un "
    "vrai état de transition a exactement une fréquence imaginaire.":
        "<b>Transition-state optimisation</b><br>Climbs towards the saddle point instead of going "
        "down. Needs a starting geometry already close to the col, and must ALWAYS be followed by "
        "Freq: a true transition state has exactly one imaginary frequency.",
    "<b>Optimisation de géométrie</b><br>Descend jusqu'au minimum le plus proche. À faire avant "
    "toute propriété qui se veut comparable à l'expérience.":
        "<b>Geometry optimisation</b><br>Goes down to the nearest minimum. To be done before any "
        "property meant to be comparable with experiment.",
    "<b>Point simple</b><br>Énergie à la géométrie actuelle, sans rien déplacer. Le calcul le plus "
    "court.":
        "<b>Single point</b><br>Energy at the current geometry, moving nothing. The shortest "
        "calculation.",
    "<b>Potentiel électrostatique</b> peint sur la surface d'isodensité. Rouge : potentiel négatif, "
    "riche en électrons — attaqué par un électrophile. Bleu : potentiel positif.":
        "<b>Electrostatic potential</b> painted on the isodensity surface. Red: negative potential, "
        "electron-rich — attacked by an electrophile. Blue: positive potential.",
    "<b>Potentiel électrostatique</b><br>Carte du potentiel sur la surface d'isodensité : où la "
    "molécule est riche et où elle est pauvre en électrons. Indisponible en semi-empirique.":
        "<b>Electrostatic potential</b><br>A map of the potential on the isodensity surface: where "
        "the molecule is electron-rich and where it is electron-poor. Not available in "
        "semi-empirical.",
    "<b>États excités (TD-DFT)</b><br>Énergies et forces d'oscillateur des premières transitions : "
    "spectre UV-visible. Préférez une fonctionnelle à séparation de portée (CAM-B3LYP) : B3LYP "
    "s'effondre sur les états à transfert de charge.":
        "<b>Excited states (TD-DFT)</b><br>Energies and oscillator strengths of the first "
        "transitions: the UV-visible spectrum. Prefer a range-separated functional (CAM-B3LYP): "
        "B3LYP collapses on charge-transfer states.",
})
_reclasser()

FR_EN.update({
    "Amplitude de l'animation (déplacement maximal d'un atome, en 1/100 Å) : réduis-la si le "
    "mouvement semble exagéré":
        "Animation amplitude (largest displacement of an atom, in 1/100 Å): reduce it if the motion "
        "looks exaggerated",
    "Aucun calcul dans le vide : si tu ne choisis rien, le milieu est l'<b>air</b> (ε = 1,00059). "
    "C'est numériquement très proche de la phase gaz, mais l'état du système est alors écrit noir "
    "sur blanc dans le compte rendu et dans le Mat & Meth.":
        "No calculation in vacuum: if you choose nothing, the medium is <b>air</b> (ε = 1.00059). "
        "Numerically that is very close to the gas phase, but the state of the system is then "
        "written down plainly in the report and in the Materials and Methods.",
    "Borne de l'échelle en kcal/mol, symétrique autour de zéro. 0 = calculée sur la surface "
    "elle-même (centiles 1 et 99).":
        "Scale bound in kcal/mol, symmetric about zero. 0 = computed on the surface itself "
        "(1st and 99th percentiles).",
    "Ces décalages sont des valeurs <b>choisies par défaut dans Lilian</b>, pas des paramètres "
    "publiés : en continuum, un proton échangeable est mal décrit faute de liaison hydrogène "
    "explicite. Ajuste-les sur tes propres composés, ou décoche la case et ajoute un solvant "
    "explicite dans ton modèle.":
        "These offsets are values <b>chosen as defaults in Lilian</b>, not published parameters: in "
        "a continuum, an exchangeable proton is poorly described for want of an explicit hydrogen "
        "bond. Adjust them on your own compounds, or untick the box and add an explicit solvent to "
        "your model.",
    "Chaque option est activable. L'enchaînement complet : conformères → poids de Boltzmann → "
    "écrans GIAO → référence TMS calculée au même niveau → δ.":
        "Every option can be switched on. The full chain: conformers → Boltzmann weights → GIAO "
        "shieldings → TMS reference computed at the same level → δ.",
    "Cible en ruban : glisser pour tourner, molette pour zoomer. La pose choisie apparaît en bâtons "
    "jaunes.":
        "Target as a ribbon: drag to rotate, wheel to zoom. The chosen pose appears as yellow "
        "sticks.",
    "Code PDB (téléchargé depuis RCSB) ou chemin d'un fichier .pdb local. Plusieurs cibles : "
    "AB1C; 2FAS; E1FS":
        "PDB code (downloaded from RCSB) or the path of a local .pdb file. Several targets: "
        "AB1C; 2FAS; E1FS",
    "Code de reproductibilité de ce docking : centre de la boîte, empreinte du ligand de départ, et "
    "tous les réglages":
        "Reproducibility code for this docking: box centre, fingerprint of the starting ligand, and "
        "every setting",
    "Config : afficher R/S et E/Z, et les liaisons devant/derrière issues de la 3D":
        "Config: show R/S and E/Z, and the front/back bonds taken from the 3D",
    "Copie les déplacements avec le numéro d'atome, en colonnes séparées par des tabulations — "
    "collable directement dans un tableur":
        "Copies the displacements with the atom number, in tab-separated columns — pasteable "
        "straight into a spreadsheet",
    "Couleurs, style de rendu, tableau périodique, hydrogènes, configuration R/S–E/Z, sphère "
    "armillaire, export d'image, diagnostic":
        "Colours, rendering style, periodic table, hydrogens, R/S–E/Z configuration, armillary "
        "sphere, image export, diagnosis",
    "Deux scans enchaînés, le second partant de la géométrie d'arrivée du premier. Un seul calcul, "
    "un seul graphe, une seule animation.":
        "Two scans in a row, the second starting from the first one's final geometry. One "
        "calculation, one plot, one animation.",
    "Docking puis analyse topologique de la densité sur un modèle réduit du site : conformères, "
    "région QM figée, descripteurs par point critique.":
        "Docking, then topological analysis of the density on a reduced model of the site: "
        "conformers, fixed QM region, descriptors per critical point.",
    "Décocher pour garder exactement les atomes posés (HO⁻, radicaux, intermédiaires de réaction).":
        "Untick to keep exactly the atoms placed (HO⁻, radicals, reaction intermediates).",
    "Déforme la géométrie le long du mode imaginaire le plus bas puis relance « optimisation + "
    "fréquences » en tight":
        "Distorts the geometry along the lowest imaginary mode, then reruns “optimisation + "
        "frequencies” in tight mode",
    "Enregistre un seul fichier .pdb contenant la protéine préparée ET la meilleure pose du ligand : "
    "utilisable tel quel dans un autre logiciel, ou comme point de départ d'une dynamique "
    "moléculaire":
        "Writes a single .pdb file containing the prepared protein AND the ligand's best pose: "
        "usable as is in another program, or as the starting point of a molecular dynamics run",
    "Enregistrer le tableau des poses (scores, RMSD, interactions) en CSV, ouvrable dans un tableur":
        "Save the pose table (scores, RMSD, interactions) as CSV, openable in a spreadsheet",
    "Estimer le pKa : clique sur un atome (ou sur un H si les H explicites sont affichés)":
        "Estimate the pKa: click an atom (or a hydrogen if explicit hydrogens are shown)",
    "Exhaustiveness : 8 par défaut ; jusqu'à 100 pour un échantillonnage plus poussé (plus lent)":
        "Exhaustiveness: 8 by default; up to 100 for a more thorough search (slower)",
    "Finesse de la grille, mesurée sur l'orbitale frontière de CO₂ : « rapide » ≈ 12 000 triangles, "
    "« normale » ≈ 41 000, « fine » ≈ 113 000. Le temps d'affichage suit à peu près ce nombre, donc "
    "« fine » est faite pour une image à exporter, pas pour tourner la molécule à la main.":
        "Grid fineness, measured on the frontier orbital of CO₂: “fast” ≈ 12,000 triangles, "
        "“normal” ≈ 41,000, “fine” ≈ 113,000. Display time follows that number closely, so “fine” "
        "is meant for an image to export, not for turning the molecule by hand.",
    "Glisser pour régler la taille des blocs — double-clic pour revenir à la disposition de départ":
        "Drag to set the size of the panes — double-click to return to the starting layout",
    "Isovaleur de densité sur laquelle le potentiel est peint. 0,002 e/bohr³ correspond à peu près à "
    "la surface de van der Waals : c'est la valeur d'usage.":
        "Density isovalue on which the potential is painted. 0.002 e/bohr³ corresponds roughly to "
        "the van der Waals surface: that is the customary value.",
    "La forme de la boîte ne change pas la physique : elle change le nombre de molécules d'eau "
    "nécessaires pour entourer le soluté de la même épaisseur de solvant. Moins d'eau, moins de "
    "calcul à chaque pas.":
        "The box shape does not change the physics: it changes how many water molecules are needed "
        "to surround the solute with the same thickness of solvent. Less water, less work at every "
        "step.",
    "Lance d'abord un calcul : l'analyse part du fichier d'orbitales qu'il produit, quel que soit le "
    "moteur.":
        "Run a calculation first: the analysis starts from the orbital file it produces, whatever "
        "the engine.",
    "Lance un calcul (xtb « Orbitales », ou n'importe quel niveau PySCF) : les orbitales "
    "apparaissent ici et les lobes se dessinent en 3D.":
        "Run a calculation (xtb “Orbitals”, or any PySCF level): the orbitals appear here and the "
        "lobes are drawn in 3D.",
    "Le code contient la graine, la boîte, le pH, les métaux gardés et tout le reste : en le "
    "reprenant, le calcul est strictement reproductible.":
        "The code contains the seed, the box, the pH, the metals kept and everything else: loading "
        "it back makes the calculation strictly reproducible.",
    "Le ligand est paramétré par <b>OpenFF</b> (SMIRNOFF) via OpenFF Interchange. GAFF n'est pas "
    "proposé : il exige AmberTools, qui n'a aucun binaire Windows. La MD de la structure "
    "<b>seule</b> (protéine, acides nucléiques, lipides, polysaccharides) n'a besoin de rien de "
    "tout cela.":
        "The ligand is parameterised by <b>OpenFF</b> (SMIRNOFF) through OpenFF Interchange. GAFF "
        "is not offered: it requires AmberTools, which has no Windows binary. Dynamics of the "
        "structure <b>alone</b> (protein, nucleic acids, lipids, polysaccharides) needs none of "
        "this.",
    "Le recouvrement des histogrammes voisins est vérifié et affiché : un PMF calculé sur des "
    "fenêtres qui ne se recouvrent pas n'a pas de sens, et Lilian le dit au lieu de le cacher.":
        "The overlap of neighbouring histograms is checked and shown: a PMF computed on windows "
        "that do not overlap means nothing, and Lilian says so rather than hiding it.",
    "Les résultats (spectre IR, orbitales, charges, scan) apparaîtront ici une fois le calcul "
    "terminé.":
        "The results (IR spectrum, orbitals, charges, scan) will appear here once the calculation "
        "is finished.",
    "Matrice des RMSD entre les poses : dit si le moteur a trouvé un seul mode de liaison ou "
    "plusieurs":
        "Matrix of RMSDs between the poses: says whether the engine found a single binding mode or "
        "several",
})
MORCEAUX.update({
    "hybride classique + D3(BJ), petite base ; bon compromis pour commencer":
        "classic hybrid + D3(BJ), small basis; a good compromise to start with",
    "hybride classique + D3(BJ), base triple-zêta ; la référence courante en chimie organique":
        "classic hybrid + D3(BJ), triple-zeta basis; the current workhorse in organic chemistry",
    "référence « étalon or » ; très petites molécules seulement":
        "“gold standard” reference; very small molecules only",
    "Hartree–Fock, petite base ; très rapide, aucune corrélation, aucune dispersion":
        "Hartree–Fock, small basis; very fast, no correlation, no dispersion",
    "méta-hybride ; cinétique et non-covalent. Pas de dispersion ajoutée : M06-2X en contient déjà "
    "une partie":
        "meta-hybrid; kinetics and non-covalent. No dispersion added: M06-2X already contains some",
    "corrélation post-HF ; coût bien plus élevé, dispersion incluse par la méthode":
        "post-HF correlation; much higher cost, dispersion included by the method",
    "Orbitales moléculaires": "Molecular orbitals", "Carte ESP": "ESP map",
    "Spectre IR": "IR spectrum", "Spectre RMN": "NMR spectrum",
    "Spectre UV-visible": "UV-visible spectrum", "Charges atomiques": "Atomic charges",
    "Géométrie optimisée": "Optimised geometry", "points critiques": "critical points",
     
    "Décocher pour revenir au rendu logiciel. État": "Untick to return to software rendering. State",
     "contexte OpenGL refusé par le système":
        "OpenGL context refused by the system",
})
_reclasser()

FR_EN.update({
    "Modèle 3D .glb (s'ouvre dans PowerPoint, Word, l'explorateur Windows) ou image PNG 600 dpi.":
        "3D model .glb (opens in PowerPoint, Word, Windows Explorer) or a 600 dpi PNG image.",
    "Nombre de bandes de couleur. Le moteur 3D accepte une couleur par maillage : le dégradé est "
    "obtenu en découpant la surface en bandes.":
        "Number of colour bands. The 3D engine takes one colour per mesh: the gradient is obtained "
        "by cutting the surface into bands.",
    "Ouvre une fenêtre plein écran où l'on lance une étape à la fois : préparation, minimisation, "
    "chauffage NVT, équilibrage NPT, production, MM-GBSA. Chaque étape reprend l'état laissé par la "
    "précédente, ce qui permet de vérifier avant de continuer.":
        "Opens a full-screen window where one step is run at a time: preparation, minimisation, NVT "
        "heating, NPT equilibration, production, MM-GBSA. Each step picks up the state left by the "
        "previous one, which lets you check before carrying on.",
    "Page HTML autonome : courbes survolables, résumé chiffré, réglages et méthode. Elle s'ouvre "
    "dans n'importe quel navigateur, sans Lilian.":
        "A self-contained HTML page: hoverable curves, a numeric summary, the settings and the "
        "method. It opens in any browser, without Lilian.",
    "Permet de dessiner par défaut des distances normales pour des liaisons. Désactiver permet plus "
    "de liberté, au risque d'obtenir des structures moins belles (n'affecte pas la 3D).":
        "Draws bonds at normal distances by default. Switching it off gives more freedom, at the "
        "risk of less tidy structures (does not affect the 3D).",
    "Pose « −47,2 » et « +58,9 » aux deux endroits qui portent ces valeurs. À décocher pour une "
    "image sans texte.":
        "Places “−47.2” and “+58.9” at the two spots that carry those values. Untick for an image "
        "without text.",
    "Reconstruit les hydrogènes portés par les carbones, absents du fichier de docking (le format "
    "PDBQT ne garde que les H polaires). Décocher allège le diagramme.":
        "Rebuilds the hydrogens carried by carbons, missing from the docking file (the PDBQT format "
        "keeps only polar hydrogens). Unticking lightens the diagram.",
    "Repart de l'image juste avant le sommet et refait 50 images jusqu'à celle juste après : le "
    "maximum est alors connu au millième d'ångström.":
        "Restarts from the image just before the summit and redoes 50 images up to the one just "
        "after: the maximum is then known to the thousandth of an ångström.",
    "Structures biologiques : acides aminés, lipides, acides nucléiques, sucres, hormones, "
    "vitamines, médicaments — avec les configurateurs de peptide, d'acide gras, de séquence et de "
    "sucre":
        "Biological structures: amino acids, lipids, nucleic acids, sugars, hormones, vitamins, "
        "drugs — with the peptide, fatty-acid, sequence and sugar builders",
    "Tableau des poses à gauche, diagramme des interactions à droite : un clic sur une pose met les "
    "deux à jour":
        "Pose table on the left, interaction diagram on the right: clicking a pose updates both",
    "Verrouiller la structure : plus aucune modification (après une optimisation, elle se verrouille "
    "seule)":
        "Lock the structure: no further change (after an optimisation it locks itself)",
    "fichier .pdb — protéine, acides nucléiques, lipides, polysaccharides… (laisser vide = ligand "
    "seul en solution)":
        ".pdb file — protein, nucleic acids, lipids, polysaccharides… (leave empty = ligand alone "
        "in solution)",
    "fourche de Vina, pour les métalloprotéines : terme de coordination explicite":
        "a fork of Vina, for metalloproteins: an explicit coordination term",
    "f⁻ : où la molécule donne un électron, donc où un électrophile attaque. f⁺ : où elle en accepte "
    "un, donc où un nucléophile attaque. f⁰ : moyenne des deux, attaque radicalaire.":
        "f⁻: where the molecule gives an electron, hence where an electrophile attacks. f⁺: where "
        "it accepts one, hence where a nucleophile attacks. f⁰: the mean of the two, radical "
        "attack.",
    "minimisation, chauffage, équilibrage NVT puis NPT, production : trajectoire, énergie, RMSD, "
    "RMSF":
        "minimisation, heating, NVT then NPT equilibration, production: trajectory, energy, RMSD, "
        "RMSF",
    "on choisit ce qu'on garde de la structure : eaux, métaux, cofacteurs, chaînes":
        "you choose what to keep of the structure: waters, metals, cofactors, chains",
    "smina lit directement le .pdb et le .sdf (pas de conversion PDBQT, pas de Meeko). La boîte est "
    "centrée sur le métal conservé. <b>Le poids est un choix de Lilian, pas un paramètre "
    "publié</b> : le tableau affiche à côté le score de la fonction de base seule, pour que tu "
    "voies ce que le terme a changé.":
        "smina reads the .pdb and the .sdf directly (no PDBQT conversion, no Meeko). The box is "
        "centred on the metal kept. <b>The weight is a choice made by Lilian, not a published "
        "parameter</b>: the table shows the plain scoring function's score beside it, so you can "
        "see what the term changed.",
    "Écrit chaque déplacement à côté de son atome dans la vue 3D. Les valeurs disparaissent aussi "
    "quand on referme ce panneau.":
        "Writes each displacement beside its atom in the 3D view. The values also disappear when "
        "this panel is closed.",
    "Élément utilisé par l'outil Dessiner. Le tableau périodique complet est en bas de cette liste.":
        "Element used by the Draw tool. The full periodic table is at the bottom of this list.",
    "Scan relaxé : commence par <b>choisir les deux atomes</b> dont la distance va varier (bouton "
    "ci-dessous, ou « Extras → Scan relaxé »).":
        "Relaxed scan: start by <b>choosing the two atoms</b> whose distance will vary (button "
        "below, or “Extras → Relaxed scan”).",
})
MORCEAUX.update({
    "GGA + dispersion D3(BJ) ; rapide, géométries correctes":
        "GGA + D3(BJ) dispersion; fast, sound geometries",
    "hybride + D3(BJ) ; bon pour les énergies et pour les écrans RMN":
        "hybrid + D3(BJ); good for energies and for NMR shieldings",
    "méta-hybride + D3(BJ) ; utile pour les complexes de métaux de transition":
        "meta-hybrid + D3(BJ); useful for transition-metal complexes",
    "GGA + D3(BJ) ; souvent employée pour l'adsorption et les liaisons hydrogène":
        "GGA + D3(BJ); often used for adsorption and hydrogen bonds",
    "séparation de portée + D3(BJ) ajoutée (ωB97X-D d'origine, à dispersion D2, n'existe pas dans "
    "PySCF)":
        "range separation + added D3(BJ) (the original ωB97X-D, with D2 dispersion, does not exist "
        "in PySCF)",
    "idem en triple-zêta ; très bon pour les interactions faibles":
        "the same in triple-zeta; very good for weak interactions",
    "Points sur la plus grande dimension — le pas en découle, et il est le même dans les trois "
    "directions.":
        "Points along the largest dimension — the step follows from it, and it is the same in all "
        "three directions.",
    "Repères : 40 ≈ brouillon (quelques seconds), 56 ≈ correct, 64 ≈ défaut, 80 ≈ figure soignée, "
    "au-delà c'est du luxe.":
        "Rough guide: 40 ≈ draft (a few seconds), 56 ≈ decent, 64 ≈ default, 80 ≈ a careful figure, "
        "beyond that is luxury.",
    "Le coût est CUBIQUE : passer de 64 à 128 multiplie le nombre de points par huit, donc le temps "
    "aussi. C'est le potentiel électrostatique qui coûte, pas la densité. À régler AVANT de lancer "
    "le calcul.":
        "The cost is CUBIC: going from 64 to 128 multiplies the number of points by eight, and so "
        "the time. It is the electrostatic potential that costs, not the density. To be set BEFORE "
        "running the calculation.",
})
_reclasser()

MORCEAUX.update({
    "méta-GGA moderne + D3(BJ). Ce n'est PAS r²SCAN-3c : la correction gCP de la famille « 3c » est "
    "indisponible":
        "a modern meta-GGA + D3(BJ). This is NOT r²SCAN-3c: the “3c” family's gCP correction is "
        "unavailable",
    "Residues retirés": "Residues removed",
})
_reclasser()

FR_EN.update({"Residues retirés": "Residues removed"})
MORCEAUX.update({
    "Repères : 40 ≈ brouillon (quelques seconds), 56 ≈ correct, 64 ≈ défaut, 80 ≈ figure soignée, "
    "au-delà c'est du luxe.":
        "Rough guide: 40 ≈ draft (a few seconds), 56 ≈ decent, 64 ≈ default, 80 ≈ a careful "
        "figure, beyond that is luxury.",
})
_reclasser()

#: Un bouton par élément de la palette de dessin.
FR_EN.update({"Dessiner avec %s" % e: "Draw with %s" % e for e in (
    "H", "B", "C", "N", "O", "F", "Si", "P", "S", "Cl", "Br", "I", "Li", "Na", "K", "Mg", "Ca",
    "Fe", "Cu", "Zn", "Mn", "Co", "Ni", "Al", "Se", "As", "Sn", "Pt", "Pd", "Au", "Ag", "Hg")})
_reclasser()

FR_EN.update({
    "<b>Sans titre</b>": "<b>Untitled</b>", "Sans titre": "Untitled",
    "Atome": "Atom", "Noyau": "Nucleus", "Équivalents": "Equivalent",
    "Cible(s)": "Target(s)", "Cible": "Target", "Cibles": "Targets",
    "Plusieurs cibles": "Several targets", "Graine": "Seed",
    "Courbes": "Curves", "Rapport": "Report", "Tableau en CSV": "Table as CSV",
    "aucune structure choisie": "no structure chosen",
    "Spectre": "Spectrum", "Charge": "Charge", "Session 1": "Session 1",
    "Exhaust.": "Exhaust.", "Poses": "Poses",
    "Aucune protéine chargée.": "No protein loaded.",
    "Lance un docking : la cible s'affiche ici.": "Run a docking: the target appears here.",
})
#: Les étiquettes de session suivent le motif « Session <n> » : on traduit le mot, pas le numéro.
MORCEAUX.update({
    "Sans titre": "Untitled", "Lancer :": "Run:",
    "aucune structure choisie": "no structure chosen",
    "Vous pourrez ensuite voir": "You will then be able to see",
    "Molécule vide": "Empty molecule", "outil Dessiner (crayon)": "Draw tool (pencil)",
    "puis clique": "then click",
})
_reclasser()

FR_EN.update({
    # ---------------------------------------------------------------- onglet Files
    "Fichier": "File", "Ce que c'est": "What it is", "Taille": "Size",
    "À quoi ça sert": "What it is for",
    "Enregistrer le fichier choisi…": "Save the selected file…",
    "Tout enregistrer (.zip)…": "Save everything (.zip)…",
    "Ouvrir le dossier": "Open the folder", "Files…": "Files…",
    "Tout ce que ce calcul a produit. Les fichiers sont déjà sur le disque : cette liste sert à les "
    "retrouver, à savoir ce que chacun contient, et à les emporter ailleurs pour refaire ou vérifier "
    "le calcul.":
        "Everything this calculation produced. The files are already on disk: this list is there to "
        "find them, to know what each one holds, and to take them elsewhere to repeat or check the "
        "calculation.",
    "Ce calcul n'a pas de dossier de travail sur le disque.":
        "This calculation has no working folder on disk.",
    "Choisis d'abord un fichier dans la liste.": "Pick a file in the list first.",
    "Une archive contenant l'ensemble du dossier de ce calcul.":
        "An archive holding this calculation's whole folder.",
    "Résumé du calcul": "Calculation summary",
    "Fonction d'onde (Molden)": "Wave function (Molden)",
    "Fonction d'onde (ORCA)": "Wave function (ORCA)",
    "Fonction d'onde (formatted checkpoint)": "Wave function (formatted checkpoint)",
    "Géométrie de départ": "Starting geometry", "Géométrie finale": "Final geometry",
    "Géométrie finale (xtb)": "Final geometry (xtb)",
    "Structure 3D (SDF)": "3D structure (SDF)", "Structure 3D (MOL2)": "3D structure (MOL2)",
    "Structure pour le docking (PDBQT)": "Docking structure (PDBQT)",
    "Récepteur préparé": "Prepared receptor", "Complexe protéine + pose": "Protein + pose complex",
    "Structure (PDB)": "Structure (PDB)", "Système OpenMM": "OpenMM system",
    "Trajectoire": "Trajectory", "Tableau de valeurs": "Table of values",
    "Journal du moteur": "Engine log", "Sortie du moteur": "Engine output",
    "Résultat complet (JSON)": "Full result (JSON)", "Figure": "Figure",
    "Modèle 3D": "3D model", "Grille volumique": "Volumetric grid",
    "Entrée du moteur": "Engine input", "Coordonnées (XYZ)": "Coordinates (XYZ)",
    # ---------------------------------------------------------------- renommage, repli, capture
    "Renommer le résultat": "Rename the result", "Rouvrir le résultat": "Reopen the result",
    "Nom :": "Name:", "Supprimer ce résultat de la liste ?": "Remove this result from the list?",
    "Replier le panneau : il ne reste qu'une bande, et la flèche inverse le rouvre tel qu'il était.":
        "Collapse the panel: only a strip is left, and the opposite arrow reopens it as it was.",
    "Rouvrir le panneau": "Reopen the panel", "Détacher le panneau": "Detach the panel",
    "Fermer le panneau": "Close the panel",
    "Capture d'écran haute qualité (P)": "High-quality screenshot (P)",
    "Choisis un rectangle : l'image est redessinée à 600 dpi, enregistrée en PNG et copiée dans le "
    "presse-papiers. Raccourci : la touche P.":
        "Pick a rectangle: the image is redrawn at 600 dpi, saved as a PNG and copied to the "
        "clipboard. Shortcut: the P key.",
    "Clique un coin, puis le coin opposé.\nÉchap annule.":
        "Click one corner, then the opposite one.\nEsc cancels.",
    "Capture 600 dpi": "600 dpi screenshot", "Capture": "Screenshot",
    # ---------------------------------------------------------------- scan et fiches
    "Enregistrer les valeurs (.csv)": "Save the values (.csv)",
    "Enregistrer le graphe (PNG 600 dpi)": "Save the plot (600 dpi PNG)",
    "Distance, énergie relative et nombre de fréquences imaginaires de chaque image, séparés par "
    "des points-virgules.":
        "Distance, relative energy and number of imaginary frequencies for each image, "
        "semicolon-separated.",
    "Le graphe seul, sans le point qui suit l'animation : il n'a pas sa place dans une figure.":
        "The plot alone, without the marker that follows the animation: it has no place in a figure.",
    "Valeurs du scan": "Scan values", "Graphe du scan": "Scan plot",
    "Fiche": "Sheet", "Langue": "Language", "Largeur": "Width",
    "Download PDF": "Download PDF",
    "Enregistre le fichier PDF là où tu veux.": "Saves the PDF file wherever you want.",
    "Ouvrir dans le lecteur du système": "Open in the system reader",
    "Aucune fiche n'accompagne cette installation": "No sheet ships with this installation",
})
_reclasser()

# ===================================================================================================
#  Les panneaux
# ===================================================================================================
# Le dictionnaire ci-dessus couvrait la fenêtre principale, parce que le test ne regardait qu'elle.
# `traduction_panneaux` apporte les textes de chaque panneau — dock QTAIM/MM, calcul quantique,
# docking, dynamique, criblage, dessin 2D, Info — relevés en ouvrant chacun d'eux.
from lilian import traduction_panneaux as _panneaux  # noqa: E402

for _groupe in _panneaux.TOUS:
    FR_EN.update(_groupe)
# Les morceaux : pour les phrases fabriquées à l'exécution, dont le texte entier ne peut pas figurer
# dans un dictionnaire (« 6 résidu(s) », la liste des moteurs manquants).
MORCEAUX.update(_panneaux.MORCEAUX_PANNEAUX)
MORCEAUX.update(_panneaux.MORCEAUX_JOURNAUX)
from lilian.traduction_moteurs import MORCEAUX_MOTEURS  # noqa: E402
MORCEAUX.update(MORCEAUX_MOTEURS)


def _ajouter_formes_rognees() -> int:
    """Enregistre AUSSI chaque entrée sans les espaces qui l'entourent.

    Une clé comme « \n--- résumé ---\n » ou «  ; échec :  » porte sa mise en page dans la chaîne
    même. Le même texte, écrit ailleurs sans ces espaces, ne correspondait alors à rien et restait
    français — ce qui est d'autant plus déroutant qu'il est traduit juste à côté.

    On n'ôte RIEN : les deux formes cohabitent, et la forme exacte reste prioritaire puisqu'elle
    est trouvée la première. Ajouter la forme rognée ne coûte qu'une entrée de plus.
    """
    ajouts = {}
    for fr, en in FR_EN.items():
        f2, e2 = fr.strip(), en.strip()
        if f2 and f2 != fr and f2 not in FR_EN:
            ajouts[f2] = e2
    FR_EN.update(ajouts)
    return len(ajouts)


_N_ROGNEES = _ajouter_formes_rognees()
_reclasser()
