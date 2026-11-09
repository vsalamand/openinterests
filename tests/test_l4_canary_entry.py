"""LES LECTEURS TOTAUX DU CANARY — `docs/history/tranches/2026-09-17-lire-le-plan-la-marque-et-la-fiche.md`.

Chaque scène vérifie qu'une réponse, quelle qu'en soit la forme, donne une
valeur exploitable OU une cause nommée — et jamais une exception.
"""
from __future__ import annotations

import pytest

from openinterests.research.machine.l4 import canary_entry as E
from openinterests.research.machine.l4 import canary_plan as CP

DEBUT = 1789639200.0 + 60                      # 2026-09-17T10:01:00Z
COMPTE = "0x" + "1" * 40
LU = "2026-09-17T10:00:00Z"


def _plan(approver="policy:" + "a" * 64):
    return CP.construire(
        run="r1", network="testnet", account=COMPTE, instrument="ETH",
        sz_decimals=4,
        mark={"value": 2000.0, "read_at": LU, "source": "metaAndAssetCtxs"},
        taker_fee={"value": 0.00045, "read_at": LU, "source": "barème"},
        approver=approver)


def _au_taux(pct):
    plan = _plan()
    return {**plan, "stop": {**plan["stop"], "pct": pct}}


@pytest.mark.parametrize("reponse,attendu,cause", [
    ([{"universe": [{"name": "ETH", "szDecimals": 4}]},
      [{"markPx": "2000.0", "funding": "0.00001"}]],
     {"mark_px": 2000.0, "sz_decimals": 4, "funding": "0.00001"}, ""),
    ([{"universe": [{"name": "BTC", "szDecimals": 5},
                    {"name": "ETH", "szDecimals": 4}]},
      [{"markPx": "117000.0", "funding": "9"},
       {"markPx": "2000.0", "funding": "0.00002"}]],
     {"mark_px": 2000.0, "sz_decimals": 4, "funding": "0.00002"}, ""),
    ([{"universe": [{"name": "BTC", "szDecimals": 5}]},
      [{"markPx": "117000.0"}]], None, "aucune marque lisible pour ETH"),
    ("illisible", None, "aucune marque lisible pour ETH"),
    ([{"universe": {"name": "ETH"}}, [{"markPx": "1"}]], None,
     "aucune marque lisible pour ETH"),
])
def test_the_mark_is_read_for_this_coin_only(reponse, attendu, cause):
    """Le funding est celui de CET instrument, à son rang dans l'univers."""
    class T:
        def _info(self, body):
            assert body == {"type": "metaAndAssetCtxs"}
            return reponse
    lu, rendue = E.lire_marque(T(), "ETH")
    assert (lu, rendue) == (attendu, cause)


def test_a_broken_transport_is_a_named_cause_not_an_exception():
    class Coupe:
        def _info(self, body):
            raise RuntimeError("coupure")
    lu, cause = E.lire_marque(Coupe(), "ETH")
    assert lu is None
    assert cause == "metaAndAssetCtxs : RuntimeError: coupure"


def test_the_funding_is_read_at_the_rank_of_its_own_instrument():
    """Une entrée non-dict AVANT l'instrument décalait le rang : le funding
    rendu était celui du voisin, sans cause et sans exception."""
    class T:
        def _info(self, body):
            return [{"universe": ["bruit", {"name": "ETH", "szDecimals": 4}]},
                    [{"markPx": "9", "funding": "celui du voisin"},
                     {"markPx": "2000.0", "funding": "celui d'ETH"}]]
    lu, cause = E.lire_marque(T(), "ETH")
    assert (lu, cause) == ({"mark_px": 2000.0, "sz_decimals": 4,
                            "funding": "celui d'ETH"}, "")


def test_a_structural_surprise_never_escapes_the_mark_reader():
    """Une entrée non-dict à côté de l'entrée valide faisait lever une
    `AttributeError` : elle rend désormais une cause nommée."""
    class T:
        def _info(self, body):
            return [{"universe": ["ETH", {"name": "ETH", "szDecimals": 4}]},
                    [{}, {"markPx": "2000.0"}]]
    lu, cause = E.lire_marque(T(), "ETH")
    assert lu == {"mark_px": 2000.0, "sz_decimals": 4, "funding": None}
    assert cause == ""

    class Piege(dict):
        def get(self, clef, defaut=None):
            raise KeyError("univers piégé")

    class U:
        def _info(self, body):
            return [{"universe": [Piege(), {"name": "ETH", "szDecimals": 4}]},
                    [{}, {"markPx": "2000.0"}]]
    lu, cause = E.lire_marque(U(), "ETH")
    assert lu is None
    assert cause.startswith("réponse metaAndAssetCtxs mal formée — KeyError")


# --- la fiche, le taux, le rang, l'écrivain

def test_the_fiche_is_the_plan_and_a_dated_mark():
    fiche, cause = E.fiche_du_canary(
        _plan(), {"mark_px": 2000.0, "sz_decimals": 4, "funding": "0.0000125"},
        sequence=2, instant=DEBUT)
    assert cause == ""
    assert (fiche["intention_id"], fiche["limit_px"], fiche["quantity"]) == (
        "canary-r1-2", 2010.0, 0.005)
    assert (fiche["not_before"], fiche["not_after"]) == (
        "2026-09-17T10:01:00Z", "2026-09-17T10:11:00Z")
    assert fiche["cloid"] == E.client_id("canary-r1", "ETH", 2, "open")
    assert fiche["funded_capital"] == 21 and fiche["side"] == "buy"
    assert fiche["funding"].startswith("0.0000125 par heure")
    frais = 2 * 0.00045 * 0.005 * 2010.0
    assert fiche["fees"].startswith(f"{frais} (2 × taker 0.00045, lu le {LU}")
    assert fiche["risk_to_stop"].startswith(
        f"{(2010.0 - 1969.8) * 0.005 + frais} (estimation")
    assert fiche["hash"] == E.sealed({**fiche, "hash": ""})["hash"]


@pytest.mark.parametrize("pct,stop", [("0.02", 1969.8), ("0.05", 1909.5)])
def test_the_fiche_announces_the_plan_rate(pct, stop):
    """Une seule source : changer le taux du plan change la règle ET le
    risque annoncés — la protection le soumettra par la même lecture."""
    fiche, _ = E.fiche_du_canary(_au_taux(pct),
                                 {"mark_px": 2000.0, "sz_decimals": 4},
                                 sequence=1, instant=DEBUT)
    assert fiche["stop_rule"] == f"{pct} du prix exécuté, position relue"
    assert E.representable_price(2010.0, side="sell", sz_decimals=4,
                                 ecart=E.Decimal(pct)) == stop
    assert fiche["risk_to_stop"].startswith(
        f"{(2010.0 - stop) * 0.005 + 2 * 0.00045 * 0.005 * 2010.0} (")


@pytest.mark.parametrize("pct,stop", [("0.02", 1969.8), ("0.05", 1909.5)])
def test_the_fiche_announces_the_plan_rate(pct, stop):
    """Une seule source : changer le taux du plan change la règle ET le
    risque annoncés — la protection le soumettra par la même lecture."""
    fiche, _ = E.fiche_du_canary(_au_taux(pct),
                                 {"mark_px": 2000.0, "sz_decimals": 4},
                                 sequence=1, instant=DEBUT)
    assert fiche["stop_rule"] == f"{pct} du prix exécuté, position relue"
    assert E.representable_price(2010.0, side="sell", sz_decimals=4,
                                 ecart=E.Decimal(pct)) == stop
    assert fiche["risk_to_stop"].startswith(
        f"{(2010.0 - stop) * 0.005 + 2 * 0.00045 * 0.005 * 2010.0} (")


@pytest.mark.parametrize("pct,cause", [
    ("x", "taux de stop illisible — "),
    (None, "taux de stop illisible — "),
    ("0", "taux de stop 0 hors de ]0, 1["),
    ("1", "taux de stop 1 hors de ]0, 1["),
    ("NaN", "taux de stop NaN hors de ]0, 1["),
    ("-0.02", "taux de stop -0.02 hors de ]0, 1["),
])
def test_an_unusable_stop_rate_is_a_named_cause(pct, cause):
    taux, rendue = E.taux_stop(_au_taux(pct))
    assert taux is None and rendue.startswith(cause)


def test_an_unrepresentable_price_gives_a_named_cause():
    fiche, cause = E.fiche_du_canary(_plan(), {"mark_px": 1e-9,
                                               "sz_decimals": 4},
                                     sequence=1, instant=DEBUT)
    assert fiche is None
    assert cause.endswith("aucun prix représentable")


def test_an_unusable_rate_gives_the_fiche_the_rate_cause():
    """La fiche TRANSMET la cause du taux, elle n'en fabrique pas une."""
    fiche, cause = E.fiche_du_canary(_au_taux("x"), {"mark_px": 2000.0,
                                                     "sz_decimals": 4},
                                     sequence=1, instant=DEBUT)
    assert fiche is None
    assert cause == E.taux_stop(_au_taux("x"))[1]
