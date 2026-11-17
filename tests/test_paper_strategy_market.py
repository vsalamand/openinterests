"""EMA PARITY, CLOSED CANDLES ONLY, AND THE FOUR PUBLIC READS ON REAL ANSWERS.

The market reads are tested against answers recorded unmodified from the
public Hyperliquid API (`tests/fixtures/paper/hl-public-reads.json`), never
against an invented shape: a permissive double already cost this project two
testnet campaigns.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from openinterests.research.paper import model
from openinterests.simulation import strategy_ema
from openinterests.market.hl_info import Market, Unavailable
from openinterests.research.paper.model import D, HOUR_S, LONG, SHORT

RACINE = Path(__file__).resolve().parents[1]
LECTURES = json.loads((RACINE / "tests/fixtures/paper/hl-public-reads.json").read_text())
LU_A = LECTURES["read_at_s"]


def rejoue(nom):
    """A `post` that answers ONLY the recorded request, with the recorded answer."""
    attendu = LECTURES[nom]

    def post(corps):
        if corps.get("type") != attendu["request"]["type"]:
            raise AssertionError(f"unexpected request {corps!r}")
        return attendu["answer"]
    return post


def fixture_candles():
    lu = Market(post=rejoue("candleSnapshot")).candles(LU_A)
    return {t: tuple(D(x) for x in (o, h, l, c)) for t, o, h, l, c, _v in lu["closed"]}


# -- the strategy ------------------------------------------------------------

def ema_float(closes, n):
    alpha = 2 / (n + 1)
    valeur = sum(closes[:n]) / n
    for c in closes[n:]:
        valeur = alpha * c + (1 - alpha) * valeur
    return valeur


def test_ema_parity_on_real_candles():
    """The Decimal EMA of the strategy against an independent float EMA."""
    candles = fixture_candles()
    decision = max(candles) + HOUR_S
    verdict = strategy_ema.decide(candles, decision)
    assert verdict["status"] == "ok"
    fenetre = [float(candles[decision - HOUR_S * k][3]) for k in range(200, 0, -1)]
    for cle, n in (("ema_fast", 20), ("ema_slow", 50)):
        assert abs(float(verdict[cle]) - ema_float(fenetre, n)) < 1e-6 * ema_float(fenetre, n)
    d_float = ema_float(fenetre, 20) - ema_float(fenetre, 50)
    assert (float(verdict["d"]) > 0) == (d_float > 0)


def plat_puis(dernier, *, fin):
    return {fin - HOUR_S * k: (D(100),) * 3 + (D(dernier),) for k in range(200, 0, -1)}


def test_a_cross_from_zero_is_a_cross():
    """d_{t−1} = 0 (flat EMAs), then a jump: ≤ 0 then > 0 is LONG; the
    mirror is SHORT; a flat series is no action."""
    fin = 1_790_000_000 - 1_790_000_000 % HOUR_S
    haut = plat_puis(100, fin=fin)
    haut[fin - HOUR_S] = (D(100),) * 3 + (D(200),)
    assert strategy_ema.decide(haut, fin)["side"] == LONG
    bas = plat_puis(100, fin=fin)
    bas[fin - HOUR_S] = (D(100),) * 3 + (D(50),)
    assert strategy_ema.decide(bas, fin)["side"] == SHORT
    assert strategy_ema.decide(plat_puis(100, fin=fin), fin)["side"] is None


def test_a_candle_not_closed_at_the_decision_is_refused():
    fin = 1_790_000_000 - 1_790_000_000 % HOUR_S
    candles = plat_puis(100, fin=fin)
    candles[fin] = (D(100),) * 4                      # closes at fin + 1 h
    with pytest.raises(ValueError, match="not closed"):
        strategy_ema.decide(candles, fin)


def test_a_window_with_a_gap_decides_nothing():
    fin = 1_790_000_000 - 1_790_000_000 % HOUR_S
    candles = plat_puis(100, fin=fin)
    del candles[fin - 50 * HOUR_S]
    assert strategy_ema.decide(candles, fin)["status"] == "missing"
    candles = plat_puis(100, fin=fin)
    del candles[fin - HOUR_S]
    assert strategy_ema.decide(candles, fin)["why"] == "last closed candle absent"


# -- the four public reads, on real recorded answers ------------------------

def test_candles_keep_only_closed_ones_and_the_open_in_progress():
    lu = Market(post=rejoue("candleSnapshot")).candles(LU_A)
    brut = LECTURES["candleSnapshot"]["answer"]
    assert len(lu["closed"]) == len(brut) - 1
    assert all(t + HOUR_S <= LU_A for t, *_ in lu["closed"])
    assert lu["current_open"] == [brut[-1]["t"] // 1000, brut[-1]["o"]]
    assert (lu["t_read"], lu["source"]) == (LU_A, "candleSnapshot")


def test_a_candle_with_an_inconsistent_close_stamp_is_unavailable():
    brut = [dict(b) for b in LECTURES["candleSnapshot"]["answer"]]
    brut[3]["T"] += 1
    with pytest.raises(Unavailable, match="close stamp"):
        Market(post=lambda _c: brut).candles(LU_A)


def test_funding_by_hour_from_the_real_answer():
    lu = Market(post=rejoue("fundingHistory"), clock=lambda: LU_A).funding(LU_A - 48 * 3600)
    reel = LECTURES["fundingHistory"]["answer"]
    assert len(lu["rates"]) == len(reel)
    heure, taux = lu["rates"][-1]
    assert heure % HOUR_S == 0 and taux == str(D(reel[-1]["fundingRate"]))


def test_mid_from_the_real_answer():
    lu = Market(post=rejoue("allMids"), clock=lambda: LU_A).mid()
    assert lu == {"price": str(D(LECTURES["allMids"]["answer"]["BTC"])),
                  "t_read": LU_A, "source": "allMids"}


def test_fees_read_user_cross_rate_with_address_hour_and_source():
    adresse = LECTURES["userFees"]["request"]["user"]
    lu = Market(post=rejoue("userFees"), clock=lambda: LU_A).fees(adresse)
    assert lu == {"rate": "0.00045", "address": adresse, "t_read": LU_A,
                  "source": "userFees.userCrossRate"}


def test_fees_without_user_cross_rate_are_unavailable_never_a_default():
    sans = {k: v for k, v in LECTURES["userFees"]["answer"].items()
            if k != "userCrossRate"}
    with pytest.raises(Unavailable, match="userCrossRate"):
        Market(post=lambda _c: sans).fees("0xabc")


def test_a_network_failure_is_unavailable():
    def panne(_c):
        raise OSError("down")
    with pytest.raises(Unavailable, match="OSError"):
        Market(post=panne).mid()


# -- the pre-registered driver ------------------------------------------------

def test_driver_is_the_preregistered_one_and_matches_the_code():
    contrat = (RACINE / "docs/machine/MVP1-PAPER-CONTRACT.md").read_text()
    for version in (1, model.VERSION):
        brut = model.driver_path(version).read_bytes()
        assert hashlib.sha256(brut).hexdigest() in contrat
    brut = model.driver_path().read_bytes()
    driver = json.loads(brut)
    assert (driver["strategy_id"], driver["version"], driver["exploratory"],
            driver["edge_claimed"]) == (model.STRATEGY, model.VERSION, True, False)
    assert D(driver["target"]["r"]) == model.TARGET_R == D("2")
    assert driver["supersedes"] == "driver-ema-v1"
    assert (driver["signal"]["ema_fast"], driver["signal"]["ema_slow"],
            driver["signal"]["window"]) == (model.EMA_FAST, model.EMA_SLOW, model.WINDOW)
    assert D(driver["entry"]["slippage"]) == model.ENTRY_SLIP == D("0.0004")
    assert D(driver["stop"]["slippage"]) == model.STOP_SLIP == D("0.001")
    assert D(driver["risk"]["r_usd"]) == model.RISK_USD
    assert D(driver["risk"]["stop_distance"]) == model.STOP_PCT
    assert (driver["approval"]["window_s"], driver["approval"]["confirm_s"]) == (
        model.APPROVAL_WINDOW_S, model.CONFIRM_S)
    assert len(model.model_version(brut)) == 64


def test_the_frozen_v1_identity_is_the_one_its_file_gives():
    """The archived version keeps the identity its trades were simulated
    under: same file hash, same model version, no target."""
    assert model.driver(1) == model.DRIVER_V1
    assert model.DRIVER_V1["target_r"] is None
    assert model.driver(1)["model_version"] != model.driver()["model_version"]
    assert model.driver()["target_r"] == "2"


def test_identities_round_trip():
    ident = model.intention_id(47, 1_790_078_460)
    assert ident == "paper-ema-47-20260922T1201Z"
    assert model.signal_number(ident) == 47 and model.label(47) == "#47"
    assert model.signal_number("canary-mn2-1") is None
