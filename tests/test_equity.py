"""LA COURBE DE CAPITAL FICTIF (Vincent, 2026-08-15 : « 1% du courant »).

Ce qui est asséré ici est ce qui distingue cette version de la taille
fixe : la position rétrécit après une perte, le compte ne peut pas
atteindre zéro, et le point d'arrivée ne dépend PAS de l'ordre — seul
le creux en dépend.
"""
from __future__ import annotations

import pytest

from openinterests import equity


def _rows(*rs):
    return [{"r": r, "res_ts": f"2026-08-{10 + i:02d}T00:00:00Z"}
            for i, r in enumerate(rs)]


def test_one_R_is_one_percent_of_what_is_left_not_of_the_start():
    """LE CŒUR DE LA DÉCISION. Après trente pertes on est à 7 397 $, et
    1R n'y vaut plus 100 $ mais 74 $ — alors qu'en taille fixe on
    risquerait toujours 100 $, soit 1,35 % d'un capital plus petit :
    plus de risque au moment le plus faible."""
    c = equity.curve(_rows(*([-1.0] * 30)))
    assert abs(c["end"] - 10000 * 0.99 ** 30) < 1e-6
    assert 7390 < c["end"] < 7400
    assert 73 < equity.unit_value(c["end"]) < 75


def test_thirty_lost_then_thirty_won_does_not_come_back_to_even():
    """L'exemple donné à Vincent, vérifié : même nombre de gains et de
    pertes, et on finit EN DESSOUS. En taille fixe on serait exactement
    revenu à 10 000 $."""
    c = equity.curve(_rows(*([-1.0] * 30 + [1.0] * 30)))
    assert c["end"] < 10000
    assert abs(c["end"] - 10000 * 0.99 ** 30 * 1.01 ** 30) < 1e-6
    assert 9960 < c["end"] < 9980


def test_the_account_can_never_reach_zero():
    """0,99 multiplié par lui-même indéfiniment n'atteint jamais 0 : la
    ruine cesse d'être un état atteignable, elle devient une asymptote.
    C'est la propriété que la taille fixe n'a pas."""
    c = equity.curve(_rows(*([-1.0] * 2000)))
    assert c["end"] > 0
    assert c["end"] < 1.0          # ruineux, mais jamais nul


def test_the_endpoint_ignores_the_order_and_the_drawdown_follows_clustering():
    """DEUX CORRECTIONS, dont une que ce test m'a faite.

    La première, dite à Vincent : j'avais annoncé que convertir le R en
    euros « exige de rejouer la séquence dans l'ordre ». Faux pour le
    point d'arrivée — `start × ∏(1+0,01·r)` est un PRODUIT, donc
    commutatif.

    La seconde, trouvée en écrivant l'assertion : ce n'est pas l'ORDRE
    qui creuse, c'est le REGROUPEMENT. Pertes d'abord ou gains d'abord
    donnent le MÊME creux, parce que c'est la même série consécutive de
    pertes vue depuis un sommet différent. Ce qui change le creux, c'est
    d'alterner au lieu d'enchaîner.
    """
    gains_first = equity.curve(_rows(*([1.0] * 10 + [-1.0] * 10)))
    losses_first = equity.curve(_rows(*([-1.0] * 10 + [1.0] * 10)))
    assert abs(gains_first["end"] - losses_first["end"]) < 1e-9
    # même creux : la même série de pertes enchaînées
    assert abs(gains_first["max_drawdown_pct"]
               - losses_first["max_drawdown_pct"]) < 1e-9
    # alterné : même point d'arrivée, creux bien plus faible
    alternating = equity.curve(_rows(*([-1.0, 1.0] * 10)))
    assert abs(alternating["end"] - losses_first["end"]) < 1e-9
    assert alternating["max_drawdown_pct"] > losses_first["max_drawdown_pct"]
    assert alternating["max_drawdown_pct"] > -2.0


def test_a_corrupt_R_is_refused_by_the_primitive():
    """Un R en dessous de −100 signifierait une carte perdant cent fois
    son propre risque : ce n'est pas un mauvais trade, c'est une donnée
    corrompue, et la traiter comme un résultat afficherait un capital
    négatif présenté comme un fait."""
    with pytest.raises(ValueError, match="corrompue"):
        equity.factor(-150.0)


def test_one_corrupt_row_does_not_take_the_whole_curve_down():
    """CONSTAT [Q2] DU GATE QA : la courbe propageait l'erreur jusqu'au
    rendu, donc une seule carte fautive effaçait la page entière — on
    perdait aussi les trente autres, correctes. Sautée, mais JAMAIS en
    silence : le compte revient dans le résultat."""
    c = equity.curve(_rows(-1.0, -150.0, 1.0))
    assert c["n"] == 2, "la ligne corrompue a été comptée"
    assert c["skipped"] == [-150.0]
    assert abs(c["end"] - 10000 * 0.99 * 1.01) < 1e-6


def test_an_empty_journal_is_the_starting_capital_and_not_zero():
    c = equity.curve([])
    assert c["end"] == equity.START_EQUITY and c["n"] == 0
    assert c["max_drawdown_pct"] == 0.0
