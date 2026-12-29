"""Le marqueur qui distingue une ligne d'avancement d'une ligne de journal.

POURQUOI UN MARQUEUR ET NON UNE RECONNAISSANCE PAR LES MOTS. Un calcul long écrit deux sortes de
lignes : celles qui rapportent un ÉVÉNEMENT — un démarrage, un avertissement, un échec — qu'il
faut garder et pouvoir relire, et celles qui disent SEULEMENT où l'on en est, qui n'ont d'intérêt
que tant qu'elles sont la dernière. Mélangées dans la même console, les secondes noient les
premières : trois cents « 32 % » poussent hors de vue la seule ligne qui explique un arrêt.

Les séparer demande de les reconnaître. Les reconnaître à leurs mots — « gradients », « % » —
reviendrait à les reconnaître dans chaque langue, donc à casser la détection le jour où le message
est traduit. Un marqueur n'est pas de la langue : il survit à la traduction, et il reste vrai si la
phrase change.

Le caractère choisi ne peut pas apparaître dans un message : c'est une commande de contrôle, pas
un signe d'écriture.
"""
from __future__ import annotations

#: Préfixe d'une ligne qui ne dit QUE l'avancement.
#
# Les programmes moteurs tournent isolés et n'importent rien de Lilian : ils redéclarent cette
# constante dans leur propre source. Un test compare les deux, car deux définitions qui se
# séparent en silence valent moins qu'une seule qui manque bruyamment.
MARQUE_AVANCEMENT = "\x01AV\x01"


def est_un_avancement(ligne: str) -> bool:
    """Cette ligne ne dit-elle que l'avancement ?"""
    return str(ligne).startswith(MARQUE_AVANCEMENT)


def sans_marque(ligne: str) -> str:
    """La ligne débarrassée de son marqueur, prête à être traduite et affichée."""
    s = str(ligne)
    return s[len(MARQUE_AVANCEMENT):] if s.startswith(MARQUE_AVANCEMENT) else s
