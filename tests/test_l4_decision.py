"""VÉRIFIER UNE DÉCISION — hors ligne.

Brief `docs/history/tranches/2026-09-13-l4a1-validation-decisions.md`.

Aucun double : ce sont des fonctions de valeurs vers des valeurs, et
chaque propriété se tue par un cas de valeur.
"""
from __future__ import annotations

import copy

import pytest

from openinterests.research.machine.l4 import decision as D

#: LA DÉFINITION DE RÉFÉRENCE, unique. Aucun test ne la reçoit : la
#: fixture en rend une instance NEUVE. Une constante partagée a déjà laissé
#: un test ne tomber que s'il passait en premier.
REFERENCE = {
    "event": "approuvée",
    "intention_id": "canary-testnet-2026-09-13-01-1",
    "nonce": "n-0001",
    "not_before": "2026-09-13T08:00:00Z",
    "not_after": "2026-09-13T08:10:00Z",
    "sha": "a" * 64,
}


@pytest.fixture
def decision():
    return copy.deepcopy(REFERENCE)


# ============================================================================
# LES CHAMPS OBLIGATOIRES
# ============================================================================

def test_a_conforming_decision_is_refused_for_nothing(decision):
    """Le contrôle ne vaut que s'il laisse passer ce qui est valide."""
    assert D.manquants(decision, D.DECISION) == []
    assert D.manquants(decision, D.PUBLIABLE) == []


@pytest.mark.parametrize("absent", D.DECISION)
def test_each_field_required_to_decide_is_named_when_absent(decision, absent):
    """Un appelant qui reçoit « il manque quelque chose » corrige au
    hasard ; celui qui reçoit le nom corrige ce qu'il faut."""
    del decision[absent]
    assert D.manquants(decision, D.DECISION) == [absent]


@pytest.mark.parametrize("absent", D.PUBLIABLE)
def test_each_field_required_to_publish_is_named_when_absent(decision, absent):
    """`sha` EN PLUS DES QUATRE AUTRES. Le contrôle posé sur la portée de
    la décision ne couvrait pas celle de la publication, et la publication
    mourait un champ plus loin sur un `KeyError` nu."""
    del decision[absent]
    assert D.manquants(decision, D.PUBLIABLE) == [absent]


def test_several_absences_are_all_reported(decision):
    """TOUTES, pas seulement la première : corriger une absence ne doit pas
    obliger à relancer pour découvrir la suivante."""
    del decision["nonce"]
    del decision["not_after"]
    assert D.manquants(decision, D.PUBLIABLE) == ["nonce", "not_after"]


def test_an_extra_field_is_not_a_refusal(decision):
    """DÉCISION EXPLICITE, PAS UN EFFET DE BORD.

    §2quinquies.2 pose une liste blanche exacte — « tout champ hors liste
    est un refus » — pour LA FICHE D'INTENTION, et pour elle seule. Rien
    n'étend cette contrainte à la décision : l'ajouter ici emprunterait une
    règle normative à un autre objet.
    """
    surcharge = {**decision, "commentaire": "approuvé par Vincent",
                 "telegram_message_id": 4242}
    assert D.manquants(surcharge, D.DECISION) == []
    assert D.manquants(surcharge, D.PUBLIABLE) == []


#: LE CONTRAT, ÉCRIT EN TOUTES LETTRES ET INDÉPENDAMMENT DU MODULE.
#: Le dériver des constantes qu'on veut vérifier reviendrait à les
#: comparer à elles-mêmes : toute altération les changerait des deux
#: côtés, et l'assertion tiendrait quand même.
REQUIS_POUR_DECIDER = ("intention_id", "nonce", "not_before", "not_after")
REQUIS_POUR_PUBLIER = ("intention_id", "nonce", "not_before", "not_after",
                       "sha")


def test_deciding_requires_exactly_the_four_declared_fields():
    assert set(D.DECISION) == set(REQUIS_POUR_DECIDER)


def test_publishing_requires_every_field_deciding_requires_and_sha():
    """PUBLIER EXIGE TOUT CE QUE DÉCIDER EXIGE, PLUS `sha`.

    C'est le CONTENU du contrat qui compte, pas la façon dont les tuples
    sont écrits : `DECISION + ("sha",)` et le littéral équivalent sont le
    même objet pour tout appelant, et aucun comportement ne les distingue.

    Un champ que décider exige et que publier oublierait laisserait passer
    une décision incomplète jusqu'à la synchronisation.
    """
    assert set(D.PUBLIABLE) == set(REQUIS_POUR_PUBLIER)
    assert set(REQUIS_POUR_DECIDER) < set(D.PUBLIABLE)


@pytest.mark.parametrize("absent", REQUIS_POUR_PUBLIER)
def test_publishing_reports_any_of_those_fields_when_it_is_absent(decision,
                                                                  absent):
    """LA PREUVE PAR L'EFFET, sur un cas explicite.

    Si `PUBLIABLE` perdait l'un de ces champs, son absence dans une
    décision cesserait d'être rendue — et c'est cela, une portée qui se
    désolidarise de l'autre.
    """
    del decision[absent]
    assert D.manquants(decision, D.PUBLIABLE) == [absent]


@pytest.mark.parametrize("pas_un_objet", [None, [], "approuvée", 42, ()])
def test_something_that_is_not_an_object_lacks_every_field(pas_un_objet):
    """« Je ne sais pas lire ceci » n'est pas « il n'y manque rien »."""
    assert D.manquants(pas_un_objet, D.PUBLIABLE) == list(D.PUBLIABLE)


# ============================================================================
# LA FENÊTRE
# ============================================================================

@pytest.mark.parametrize("quand,attendu", [
    ("2026-09-13T07:59:59Z", False),   # avant
    ("2026-09-13T08:00:00Z", True),    # sur la borne basse, INCLUSE
    ("2026-09-13T08:05:00Z", True),    # dedans
    ("2026-09-13T08:10:00Z", True),    # sur la borne haute, INCLUSE
    ("2026-09-13T08:10:01Z", False),   # après
])
def test_the_window_holds_at_both_bounds(decision, quand, attendu):
    """LES DEUX BORNES SONT INCLUSES. Une borne incluse ou exclue par
    accident change qui peut publier, et à une seconde près."""
    assert D.dans_la_fenetre(decision, quand) is attendu


@pytest.mark.parametrize("absent", ["not_before", "not_after"])
def test_a_window_missing_a_bound_is_never_open(decision, absent):
    """Hors fenêtre est le sens sûr de l'ignorance : inventer un verdict
    laisserait publier sur une fenêtre qu'on n'a pas su lire."""
    del decision[absent]
    assert D.dans_la_fenetre(decision, "2026-09-13T08:05:00Z") is False


def test_bounds_that_cannot_be_compared_are_never_open(decision):
    """Des bornes de types incomparables ne rendent pas un verdict
    plausible : elles rendent `False`."""
    decision["not_before"] = 0
    assert D.dans_la_fenetre(decision, "2026-09-13T08:05:00Z") is False


def test_no_clock_is_ever_read(decision):
    """LE TEMPS EST FOURNI. Le même appel, avec le même instant, rend
    toujours le même verdict — une preuve qui dépend de l'heure à laquelle
    elle tourne n'en est pas une."""
    quand = "2026-09-13T08:05:00Z"
    assert [D.dans_la_fenetre(decision, quand) for _ in range(3)] == [True] * 3
    source = __import__("pathlib").Path(D.__file__).read_text(encoding="utf-8")
    for horloge in ("datetime", "time.time", "time.monotonic", "now("):
        assert horloge not in source, f"{horloge} : ce module lirait l'heure"
