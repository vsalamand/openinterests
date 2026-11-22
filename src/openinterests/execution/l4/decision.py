"""VÉRIFIER UNE DÉCISION — hors ligne, et rien de plus.

`MACHINE-V2.md` §2quinquies.4–5 ; brief
`docs/tranches/2026-09-13-l4a1-validation-decisions.md`.

Ce module ne publie rien, ne lit aucun journal, n'ouvre aucun socket et
**ne regarde aucune horloge** : le temps lui est FOURNI. Une preuve qui
dépend de l'instant où elle tourne n'en est pas une.

« OBLIGATOIRE » N'EST PAS « FERMÉ »
-------------------------------------
`DECISION` et `PUBLIABLE` listent des champs **obligatoires** : leur
absence est un refus. Ce ne sont **pas** des listes blanches exclusives, et
un champ supplémentaire ne provoque aucun refus.

§2quinquies.2 pose bien une liste blanche exacte — « tout champ hors liste
est un refus » — mais **pour la fiche d'intention**, et pour elle seule.
Rien n'étend cette contrainte à la décision ; l'importer ici serait
emprunter une règle normative à un autre objet.
"""
from __future__ import annotations

#: Les champs qu'une décision doit porter pour être DÉCIDÉE — écrite au
#: registre par le récepteur.
DECISION = ("intention_id", "nonce", "not_before", "not_after")

#: … et pour être PUBLIÉE. `sha` est l'empreinte que l'écriture de la
#: décision produit : il n'existe donc pas avant elle. Un contrôle posé
#: sur la seule première portée ne couvre pas la seconde — c'est ce qui a
#: fait mourir une publication un champ plus loin, sur un `KeyError` nu.
#:
#: UNE SEULE DÉFINITION, DÉRIVÉE : deux tuples écrits côte à côte
#: divergeraient le jour où l'un changerait.
PUBLIABLE = DECISION + ("sha",)


def manquants(decision, champs) -> list:
    """Les champs absents, NOMMÉS, dans l'ordre de `champs`.

    Tous, pas seulement le premier : corriger une absence ne doit pas
    obliger à relancer pour découvrir la suivante.

    Ce qui n'est pas un objet rend la liste entière — « je ne sais pas lire
    ceci » n'est pas « il n'y manque rien ».
    """
    if not isinstance(decision, dict):
        return list(champs)
    return [c for c in champs if c not in decision]


def dans_la_fenetre(decision, maintenant) -> bool:
    """La décision est-elle dans sa fenêtre à l'instant FOURNI ?

    Le temps est un argument, jamais une lecture : un module qui lirait
    l'horloge ne se testerait qu'en attendant.

    Les deux bornes sont INCLUSES. Une comparaison qui ne se fait pas —
    bornes absentes ou de types incomparables — rend `False` : hors fenêtre
    est le sens sûr de l'ignorance, et inventer un verdict laisserait
    publier sur une fenêtre qu'on n'a pas su lire.
    """
    if manquants(decision, ("not_before", "not_after")):
        return False
    try:
        return decision["not_before"] <= maintenant <= decision["not_after"]
    except TypeError:
        return False
