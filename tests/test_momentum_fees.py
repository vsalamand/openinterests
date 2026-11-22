"""Reference fees of a plan — Vincent, 2026-09-30.

Written before the module. The reference plan keeps its convention: one
entry and one exit at the TAKER rate of the first market, 0.045 %, whatever
the discounts of any account. Only a deployed contract whose fees differ is
corrected, with Hyperliquid's official formula (trading/fees, `feeRates`):

    scaleIfHip3 = deployerFeeScale + 1   if deployerFeeScale < 1
                = deployerFeeScale × 2    otherwise
    growthModeScale = 0.1 if growth mode, else 1
    taker = 0.045 % × scaleIfHip3 × growthModeScale  (× the aligned-quote factor)

The aligned-quote factor depends on whether the market's collateral is an
« aligned quote token », which Hyperliquid's public API does not publish:
a deployed contract's reference fee is therefore not confirmed, and its R is
never final.
"""
from __future__ import annotations

from decimal import Decimal as D

import pytest

from openinterests.orders import fees


def test_the_first_market_keeps_the_taker_convention_and_is_confirmed():
    f = fees.reference_fee("BTC", {})
    assert f == {"taker_rate": "0.00045", "basis": "first market: taker 0.045 %",
                 "confirmed": True}


@pytest.mark.parametrize("scale,growth,rate", [
    ("1.0", True, "0.00009"),      # 0.045 % × 2 × 0.1  — xyz:TSLA on 2026-09-30
    ("1.0", False, "0.0009"),      # 0.045 % × 2
    ("0.5", False, "0.000675"),    # 0.045 % × 1.5      — a para contract
    ("0", False, "0.00045"),       # no deployer share: the first market's rate
    ("3.0", False, "0.0027"),      # 0.045 % × 6, the documented maximum share
])
def test_a_deployed_contract_follows_the_official_formula(scale, growth, rate):
    f = fees.reference_fee("xyz:TSLA", {"deployer_fee_scale": scale, "growth_mode": growth})
    assert D(f["taker_rate"]) == D(rate)
    assert f["confirmed"] is False
    assert scale in f["basis"]


def test_a_deployed_contract_without_its_fee_scale_is_not_guessed():
    f = fees.reference_fee("xyz:NEW", {"deployer_fee_scale": None, "growth_mode": False})
    assert f["confirmed"] is False and "not published" in f["basis"]


def test_the_missing_datum_is_named():
    assert "aligned quote token" in fees.UNCONFIRMED and "public API" in fees.UNCONFIRMED


# The follow applies the plan's frozen rate; an unconfirmed rate is never final.

import copy  # noqa: E402
import json  # noqa: E402
from pathlib import Path  # noqa: E402

from openinterests.ideas import follow  # noqa: E402
from openinterests.orders import record  # noqa: E402

EXAMPLE = json.loads((Path(__file__).parent / "fixtures" / "momentum" /
                      "plan_example.json").read_text())


def exited(fiche, price="4.020"):
    """The review's Coin A exited at 4.020 one hour after entry, no funding hour."""
    leg = follow.reference_leg(fiche)
    leg.exit = {"reason": "trailing stop", "at_ms": leg.entry_ms + 30 * 60_000,
                "price": D(price)}
    return leg.result({})


def test_the_first_market_example_is_final_at_the_taker_convention():
    # gross 0.52 × 234.37 = 121.8724; fees 0.00045 × 234.37 × (3.5 + 4.02) = 0.793108
    # net 121.079292 / 74.9984 = 1.6144 R
    r = exited(copy.deepcopy(EXAMPLE))
    assert r["state"] == "final"
    assert D(r["fees_usd"]) == D("0.793108")
    assert D(r["final_r_net"]) == D("1.6144")


def test_a_deployed_contract_example_is_provisional_with_its_own_rate():
    # xyz, fee scale 1.0, growth mode: 0.045 % × 2 × 0.1 = 0.009 %
    # fees 0.00009 × 234.37 × 7.52 = 0.158622; net 121.713778 / 74.9984 = 1.6229 R
    f = copy.deepcopy(EXAMPLE)
    f["identity"] = {"market": "xyz", "contract": "xyz:COINA"}
    f["instrument"] = "xyz:COINA"
    f["reference_fee"] = fees.reference_fee("xyz:COINA", {"deployer_fee_scale": "1.0",
                                                          "growth_mode": True})
    assert record.validate(f) == []
    r = exited(f)
    assert r["state"] == "provisional" and fees.UNCONFIRMED in r["missing"]
    assert D(r["fees_usd"]) == D("0.158622")
    assert D(r["final_r_net"]) == D("1.6229")
