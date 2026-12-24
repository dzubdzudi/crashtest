"""Fabrique un PDB protéine + ligand, pour éprouver la voie « QTAIM/MM seul ».

Un fichier écrit à la main plutôt qu'un cristal téléchargé : les tests doivent tourner
sans réseau, et surtout on veut POUVOIR CHOISIR ce qui manque — les hydrogènes du
récepteur, ceux du ligand — puisque c'est exactement ce que la préparation doit
rattraper.
"""
import sys
import numpy as np
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1]))
from lilian.chem import rdkit_bridge as rb

LIGNE = ("%-6s%5d %-4s%1s%-3s %1s%4s%1s   %8.3f%8.3f%8.3f%6.2f%6.2f          %2s")


def ligne(rec, serial, name, resn, chain, resi, x, y, z, el):
    return LIGNE % (rec, serial, name, "", resn, chain, str(resi), "", x, y, z, 1.0, 20.0, el)


def complexe(avec_h_prot=False, avec_h_lig=True, ligand_smiles="CC(=O)Oc1ccccc1C(=O)O"):
    """Un petit site de trois résidus autour d'une aspirine placée à côté."""
    lig = rb.from_smiles(ligand_smiles)
    rb.embed_3d_from_2d(lig)
    if not avec_h_lig:
        garde = [i for i, a in enumerate(lig.atoms) if a.el != "H"]
        els = [lig.atoms[i].el for i in garde]
        P = np.array([[lig.atoms[i].x, lig.atoms[i].y, lig.atoms[i].z] for i in garde])
    else:
        els = [a.el for a in lig.atoms]
        P = np.array([[a.x, a.y, a.z] for a in lig.atoms])
    P = P - P.mean(0)

    lignes, n = [], 0
    # Trois résidus disposés autour du ligand, à 4 Å environ.
    residus = [("SER", "A", 195, [("N", "N"), ("CA", "C"), ("C", "C"), ("O", "O"), ("OG", "O")]),
               ("HIS", "A", 57, [("N", "N"), ("CA", "C"), ("C", "C"), ("O", "O"), ("NE2", "N")]),
               ("ASP", "A", 102, [("N", "N"), ("CA", "C"), ("C", "C"), ("O", "O"), ("OD1", "O")])]
    for k, (resn, ch, resi, noms) in enumerate(residus):
        ang = 2 * np.pi * k / len(residus)
        centre = np.array([4.2 * np.cos(ang), 4.2 * np.sin(ang), 1.5])
        for j, (nom, el) in enumerate(noms):
            n += 1
            d = centre + np.array([0.0, 0.0, 0.0]) + 1.35 * np.array(
                [np.cos(j * 1.2), np.sin(j * 1.2), 0.3 * j])
            lignes.append(ligne("ATOM", n, nom, resn, ch, resi, d[0], d[1], d[2], el))
            if avec_h_prot and el in ("N", "O"):
                n += 1
                h = d + np.array([0.0, 0.0, 1.0])
                lignes.append(ligne("ATOM", n, "H", resn, ch, resi, h[0], h[1], h[2], "H"))
    # Une eau, pour éprouver le filtre des hétéro-composants.
    n += 1
    lignes.append(ligne("HETATM", n, "O", "HOH", "A", 300, 7.0, 7.0, 7.0, "O"))
    # Le ligand.
    for el, (x, y, z) in zip(els, P):
        n += 1
        lignes.append(ligne("HETATM", n, el, "LIG", "A", 400, x, y, z, el))
    return "\n".join(lignes) + "\nEND\n", els, P
