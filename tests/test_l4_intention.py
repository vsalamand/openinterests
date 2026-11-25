"""LA FICHE D'INTENTION — forme close, prix représentable, hash canonique.

`MACHINE-V2.md` §2quinquies.2 ; brief
`docs/history/tranches/2026-09-12-l4a1-t1a-fiche-fermee.md`.

Aucun double, aucune E/S : ce module est une fonction de valeurs vers des
valeurs, et chaque propriété se tue par un cas de valeur.
"""
from __future__ import annotations

import copy
from decimal import Decimal

import pytest

from openinterests.execution.l4 import intention as I

#: LA DÉFINITION DE RÉFÉRENCE, unique : deux fiches de référence
#: divergeraient. Aucun test ne la reçoit directement — la fixture
#: `fiche` en rend une INSTANCE NEUVE, et c'est ce qui manquait.
#:
#: Une campagne de mutations l'a montré : avec une constante partagée, le
#: test « sceller ne mute pas sa source » ne tombait que s'il passait EN
#: PREMIER. Un test précédent avait déjà écrit le hash dans la constante,
#: donc son `avant` capturait une fiche déjà mutée, et l'égalité tenait.
#: Un test qui ne prouve sa propriété que dans un ordre donné ne la prouve
#: pas.
REFERENCE = {
    "account": "0x" + "c2" * 20,
    "cloid": "0x" + "a8" * 16,
    "coin": "BTC",
    "exposure_after": "estimation : 10.05 USDC",
    "expected_return": "NON DÉFINI",
    "fees": "2 × taker 0,045 % au barème du 2026-08-31",
    "funded_capital": 50.0,
    "funding": "taux lu 0,0012 %/h, daté 2026-09-12T07:00:00Z",
    "hash": "",
    "intention_id": "canary-testnet-2026-09-12-01-1",
    "limit_px": 2512.5,
    "network": "testnet",
    "not_after": "2026-09-12T08:10:00Z",
    "not_before": "2026-09-12T08:00:00Z",
    "notional_estimate": 10.05,
    "objective": "AUCUN OBJECTIF FIXE",
    "order_type": "limit_ioc",
    "quantity": 0.004,
    "reason": "étape du plan : ouverture du canary",
    "risk_to_stop": "0.20 USDC — au déclenchement, prix de fill non garanti",
    "side": "buy",
    "stop_rule": "2 % du prix exécuté, dimensionné sur la position relue",
    "unbounded_residual": "LONG à L = 1 : borné par le notionnel",
}


@pytest.fixture
def fiche():
    """Une instance NEUVE de la fiche de référence, à chaque test.

    `deepcopy` et pas `dict(...)` : la copie superficielle suffirait
    aujourd'hui — toutes les valeurs sont scalaires — mais elle lierait
    l'isolation à cette propriété-là, qu'un champ imbriqué romprait sans
    que rien ne le dise.
    """
    return copy.deepcopy(REFERENCE)


# ============================================================================
# LA LISTE BLANCHE
# ============================================================================

def test_a_conforming_sheet_is_refused_for_nothing(fiche):
    """Le contrôle ne vaut que s'il laisse passer ce qui est conforme."""
    assert I.validate(fiche) == ()


def test_a_field_outside_the_whitelist_is_refused_by_name(fiche):
    """« Tout champ hors liste est un refus » (§2quinquies.2). Un champ de
    trop est une autorité que personne n'a relue."""
    refus = I.validate({**fiche, "leverage": 3})
    assert refus == ("champ hors liste blanche : 'leverage'",)


def test_the_maximum_loss_field_does_not_exist_in_the_schema(fiche):
    """§2quinquies.2 l'EXCLUT expressément — ce n'est pas un oubli qu'un
    lecteur bienveillant pourrait combler."""
    assert "max_loss" not in I.FIELDS
    assert not [n for n in I.FIELDS if "loss" in n or "perte" in n]
    assert I.validate({**fiche, "max_loss": 5.0}) == (
        "champ hors liste blanche : 'max_loss'",)


def test_a_missing_field_is_a_distinct_refusal(fiche):
    """DEUX REFUS, PAS UN. Un champ de trop et un champ manquant ne se
    corrigent pas du même geste ; les fondre ferait deviner lequel."""
    sans = {k: v for k, v in fiche.items() if k != "stop_rule"}
    assert I.validate(sans) == ("champ absent de la fiche : 'stop_rule'",)


def test_both_refusals_coexist_without_masking_each_other(fiche):
    trop = {**fiche, "leverage": 3}
    del trop["coin"]
    assert I.validate(trop) == ("champ hors liste blanche : 'leverage'",
                                "champ absent de la fiche : 'coin'")


def test_something_that_is_not_an_object_is_not_a_sheet():
    assert I.validate(["coin"])[0].startswith("la fiche n'est pas un objet")


# ============================================================================
# LE PRIX REPRÉSENTABLE
# ============================================================================

def test_an_integer_price_of_six_figures_stays_whole():
    """UN ENTIER PASSE TOUJOURS (règle de Hyperliquid) : au-delà de cinq chiffres significatifs, un prix entier n'est
    pas arrondi à la dizaine — BTC au-dessus de 100 000. Le cas « 2500.06 » ci-dessous n'a que quatre chiffres
    entiers : la campagne sur 3034d953 a laissé survivre « un entier cesse d'être admis » (`max(…, 0)` retiré)."""
    assert I.representable_price(104523.4, side="buy", sz_decimals=5, ecart=Decimal(0)) == 104523
    assert I.representable_price(104523.4, side="sell", sz_decimals=5, ecart=Decimal(0)) == 104524


def test_a_buy_rounds_down_and_stays_inside_the_bound():
    """L'ARRONDI A UN SENS. La borne est marque × 1,005 ; arrondir au plus
    proche la franchirait d'un pas, au moment où la fiche promet une
    borne."""
    borne = Decimal("2500.06") * Decimal("1.005")
    px = I.representable_price(2500.06, side="buy", sz_decimals=4)
    assert px == 2512.5
    assert Decimal(str(px)) <= borne


def test_a_sell_rounds_up_and_stays_inside_the_bound():
    """Branche DISTINCTE de l'achat : la borne est un plancher, et
    l'arrondi va vers le haut pour rester au-dessus."""
    borne = Decimal("2500.06") * Decimal("0.995")
    px = I.representable_price(2500.06, side="sell", sz_decimals=4)
    assert px == 2487.6
    assert Decimal(str(px)) >= borne


def test_the_two_precision_constraints_compose():
    """Le budget de décimales est le plus SERRÉ des deux : cinq chiffres
    significatifs, et `6 − szDecimals`."""
    # szDecimals bas : ce sont les cinq chiffres significatifs qui mordent
    assert I.representable_price(2500.0, side="buy", sz_decimals=0) == 2512.5
    # szDecimals haut : c'est le budget de décimales qui mord
    assert I.representable_price(2500.0, side="buy", sz_decimals=5) == 2512.5
    assert I.representable_price(2500.0, side="buy", sz_decimals=6) == 2512.0


def test_an_integer_is_always_admitted():
    """« Un entier toujours admis » — même au-delà de cinq chiffres
    significatifs, qui ne peuvent pas le contraindre."""
    assert I.representable_price(100000, side="buy", sz_decimals=0) == 100500.0


@pytest.mark.parametrize("mark", [float("nan"), float("inf"), 0, -1.0,
                                  "2500", True, None])
def test_an_unusable_mark_price_yields_nothing(mark):
    """Une valeur qu'on ne sait pas lire ne devient pas un prix plausible
    — c'est la règle du dépôt, et elle vaut ici comme ailleurs."""
    assert I.representable_price(mark, side="buy", sz_decimals=4) is None


@pytest.mark.parametrize("sz", [-1, 7, 4.0, True, None, "4"])
def test_unusable_size_decimals_yield_nothing(sz):
    """BRANCHE DISTINCTE du prix : la précision admise dépend de
    `szDecimals`, et la deviner produirait un prix que l'exchange
    refuserait."""
    assert I.representable_price(2500.0, side="buy", sz_decimals=sz) is None


@pytest.mark.parametrize("side", ["long", "BUY", "", None])
def test_an_unknown_side_yields_nothing(side):
    assert I.representable_price(2500.0, side=side, sz_decimals=4) is None


def test_a_price_that_cannot_be_represented_at_all_yields_nothing():
    """Un prix sous l'unité quand aucune décimale n'est admise ne se
    représente pas : le dire vaut mieux que rendre zéro."""
    assert I.representable_price(0.123456, side="buy", sz_decimals=6) is None


# ============================================================================
# LE HASH CANONIQUE
# ============================================================================

def test_the_hash_ignores_the_hash_field(fiche):
    """Sans cette exclusion, une fiche ne peut pas porter son propre hash,
    et l'approbation ne se lie à rien."""
    vide = {**fiche, "hash": ""}
    rempli = {**fiche, "hash": "f" * 64}
    assert I.canonical_hash(vide) == I.canonical_hash(rempli)


def test_any_other_field_changes_the_hash(fiche):
    """« Tout champ changé rend un autre hash, donc une autre intention »
    (§2quinquies.1)."""
    assert I.canonical_hash(fiche) != I.canonical_hash({**fiche,
                                                        "quantity": 0.005})


def test_the_hash_does_not_depend_on_key_order(fiche):
    envers = dict(reversed(list(fiche.items())))
    assert I.canonical_hash(envers) == I.canonical_hash(fiche)


def test_sealing_is_stable_and_recomputes_no_price(fiche):
    """Sceller deux fois rend le même hash ET le même prix : le prix a été
    rendu représentable à la proposition, et le refaire donnerait deux prix
    pour une décision."""
    une = I.sealed(fiche)
    deux = I.sealed(une)
    assert une["hash"] == deux["hash"]
    assert une["limit_px"] == deux["limit_px"] == fiche["limit_px"]
    assert une["hash"] == I.canonical_hash(fiche)


def test_sealing_a_non_conforming_sheet_raises(fiche):
    """Un refus de forme n'est pas une fiche dégradée : c'est l'absence de
    fiche."""
    with pytest.raises(ValueError, match="hors liste blanche"):
        I.sealed({**fiche, "leverage": 3})


def test_sealing_does_not_mutate_its_argument(fiche):
    """La fiche d'entrée reste ce qu'elle était : un scellage qui modifie
    sa source ferait deux vérités d'une."""
    avant = dict(fiche)
    I.sealed(fiche)
    assert fiche == avant
