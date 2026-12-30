"""Lecture/écriture XYZ minimale (sans dépendance)."""
from typing import List, Tuple

def _tr(s):
    """Traduit un MODÈLE de texte avant que ses valeurs n'y entrent."""
    from lilian.traduction import tr_texte
    return tr_texte(str(s)) if s else s


Atom = Tuple[str, float, float, float]


def parse_xyz(text: str) -> List[Atom]:
    lines = [l for l in text.replace("\r", "").split("\n")]
    if len(lines) < 3:
        raise ValueError("XYZ trop court")
    n = int(lines[0].strip())
    atoms: List[Atom] = []
    for l in lines[2:2 + n]:
        p = l.split()
        if not p:
            # Un en-tête qui annonce plus d'atomes qu'il n'en suit tombait sur « Ligne XYZ
            # invalide : '' » — la ligne vide de fin de fichier. Le défaut n'est pas la ligne, c'est
            # le compte : le dire exactement évite de chercher une faute de frappe inexistante.
            raise ValueError("Nombre d'atomes incohérent : %d annoncé(s), %d trouvé(s)"
                             % (n, len(atoms)))
        if len(p) < 4:
            raise ValueError(_tr("Ligne XYZ invalide : %r") % (l,))
        atoms.append((p[0].capitalize(), float(p[1]), float(p[2]), float(p[3])))
    if len(atoms) != n:
        raise ValueError("Nombre d'atomes incohérent")
    return atoms


def parse_xyz_souple(text: str) -> List[Atom]:
    """Lit un bloc de coordonnées AVEC OU SANS son en-tête.

    Le format .xyz impose deux lignes avant les atomes : leur nombre, puis un commentaire. Quand on
    recopie des coordonnées à la main — depuis un article, une autre fenêtre, un fichier de sortie —
    ces deux lignes n'ont aucune raison d'être là, et les redemander revient à faire saisir ce qui se
    compte tout seul. Un en-tête présent est donc respecté ; absent, il est déduit.

    Le nombre d'atomes annoncé reste vérifié lorsqu'il est fourni : s'il est là, c'est une
    information, et une information fausse doit être signalée plutôt que passée sous silence.
    """
    lignes = [l for l in text.replace("\r", "").split("\n") if l.strip()]
    if not lignes:
        raise ValueError("Aucune coordonnée")

    def _atome(l):
        p = l.split()
        if len(p) < 4:
            return None
        try:
            return (p[0].capitalize(), float(p[1]), float(p[2]), float(p[3]))
        except ValueError:
            return None

    tete = lignes[0].strip()
    if tete.isdigit() and len(lignes) >= 2 and _atome(lignes[1]) is None:
        # en-tête complet : on garde la lecture stricte, qui contrôle le compte annoncé
        return parse_xyz(text if text.endswith("\n") else text + "\n")

    atoms: List[Atom] = []
    for l in lignes:
        a = _atome(l)
        if a is None:
            raise ValueError("Ligne XYZ invalide : %r" % l)
        atoms.append(a)
    if not atoms:
        raise ValueError("Aucune coordonnée")
    return atoms


def write_xyz(atoms: List[Atom], comment: str = "") -> str:
    out = [str(len(atoms)), comment]
    out += [f"{e:<2s} {x:14.8f} {y:14.8f} {z:14.8f}" for e, x, y, z in atoms]
    return "\n".join(out) + "\n"
