# -*- coding: utf-8 -*-
"""Garde-fou de suite : la langue de l'interface revient au français à la fin de chaque fichier.

POURQUOI CE FICHIER EXISTE. Un test qui passe seul et échoue dans la suite est le plus coûteux de
tous : il fait douter du code, pas du voisinage. Celui-ci est arrivé — un contrôle du criblage
attendait « Masse molaire » et lisait « Molecular weight » — parce que charger l'outil
`tools/francais_non_traduits.py` dans le processus passe l'interface en anglais pour comparer
chaque texte à sa traduction, et qu'un outil n'a aucune raison de remettre les choses en place.

Remettre la langue test par test marchait, jusqu'au prochain oubli. Le faire ICI est la seule
forme qui ne dépende pas de la vigilance : tout test, écrit aujourd'hui ou dans six mois, rend
l'interface au français en sortant, qu'il ait réussi, échoué, ou levé au milieu.
"""
import pytest


@pytest.fixture(scope="session")
def _langue_de_depart():
    """La langue AVANT que quoi que ce soit n'ait tourné.

    Rendre à chaque test la langue qu'il a TROUVÉE ne suffit pas : un test qui hérite déjà de
    l'anglais rend l'anglais, et la fuite se propage intacte jusqu'au bout de la suite. Le seul
    repère sûr est celui d'avant le premier test.
    """
    try:
        import lilian.i18n as i18n
        return i18n.lang()
    except Exception:                       # pragma: no cover - paquet absent
        return None


@pytest.fixture(scope="module", autouse=True)
def _langue_rendue_au_francais(_langue_de_depart):
    """Par MODULE, et non par test.

    Plusieurs fichiers passent légitimement l'interface en anglais pour tout un groupe de
    contrôles — c'est leur sujet — et la leur reprendre entre deux méthodes les casserait. La
    fuite, elle, traverse les fichiers : la rendre à la frontière d'un module la contient sans
    gêner personne.
    """
    yield
    if _langue_de_depart is None:
        return
    import lilian.i18n as i18n
    if i18n.lang() != _langue_de_depart:
        i18n.set_lang(_langue_de_depart)
