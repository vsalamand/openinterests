"""Intraday-2.2 selection layer (docs/INTRADAY-2.2-SELECTION.md).

Vincent arbitrated "Go sur les 3" 2026-08-09: the confluence score
(comex amendment #6, six frozen axes) and the null arm (amendment #3)
that the forward lab's raw/selected/null triples are built from.
"""
from __future__ import annotations

from openinterests.intraday.selection22 import (
    AXES, confluence_score, null_entry, price_null_entry,
)

D = 1786406400  # 2026-08-11T00:00Z, a Tuesday


def _perp_window(sell=True):
    # tb=0 -> all-sell delta; tb=v -> all-buy delta.
    return [{"t": D + i * 300, "v": 100, "tb": 0 if sell else 100}
            for i in range(12)]


def _spot_window(sell=True):
    return [{"t": D + i * 300, "v": 100, "tb": 0 if sell else 100}
            for i in range(12)]


def _ranging_state():
    return {"regime": "ranging", "pdh": 70200.0, "pdl": 69000.0,
            "asia": (70100.0, 69900.0), "london": (70050.0, 69950.0),
            "prior_profile": {"poc": 68690.0, "vah": 69700.0, "val": 68300.0}}


def test_all_six_axes_agree_selects_a_long_fade_at_a_capitulation():
    setup = {"direction": "long", "entry": 68700.0}
    # A LONG fade wants: ranging regime, entry AT structure, elevated
    # funding/OI or extreme L/S, perp CVD negative (sell pressure it is
    # fading), and spot NOT confirming the perp-driven sell (divergence).
    r = confluence_score(setup, _ranging_state(),
                         window_candles_perp=_perp_window(sell=True),
                         window_candles_spot=_spot_window(sell=False),
                         funding_pctile=85.0, oi_pctile=40.0, ls_pctile=90.0)
    assert set(r["axes"]) == set(AXES)
    assert r["n_judged"] == 6
    assert r["n_agree"] == 6
    assert r["selected"] is True


def test_a_trending_setup_with_no_structure_reference_is_not_selected():
    setup = {"direction": "long", "entry": 68700.0}
    r = confluence_score(setup, {"regime": "trending"})
    assert r["axes"]["regime"]["agrees"] is False
    assert r["axes"]["structure"]["agrees"] is None    # no levels at all
    assert r["n_judged"] == 1                          # only regime judged
    assert r["selected"] is False


def test_missing_axes_never_count_as_a_vote_either_way():
    setup = {"direction": "short", "entry": 68700.0}
    r = confluence_score(setup, {"regime": "ranging"})
    # regime agrees (True), structure/funding_oi/ls/perp_cvd/cvd_divergence
    # all unjudgeable (no state fields / no candle windows supplied).
    assert r["n_judged"] == 1
    assert r["n_agree"] == 1
    assert r["selected"] is False       # 1 < SELECT_MIN_AGREE


def test_perp_cvd_and_divergence_read_the_pre_signal_window_causally():
    setup = {"direction": "short", "entry": 68700.0}
    # A short fade wants perp CVD POSITIVE (buy pressure it fades) and
    # spot diverging from it.
    r = confluence_score(setup, {"regime": "ranging"},
                         window_candles_perp=_perp_window(sell=False),
                         window_candles_spot=_spot_window(sell=True))
    assert r["axes"]["perp_cvd"]["agrees"] is True
    assert r["axes"]["cvd_divergence"]["agrees"] is True
    # Same perp direction on both venues -> no divergence.
    r2 = confluence_score(setup, {"regime": "ranging"},
                          window_candles_perp=_perp_window(sell=False),
                          window_candles_spot=_spot_window(sell=False))
    assert r2["axes"]["cvd_divergence"]["agrees"] is False


# ------------------------------------------------------------- null arm

def _ref_setup():
    return {"entry": 68700.0, "stop": 68287.8, "ts": D + 39000,
            "rr_gross": 1.27, "expiry_ts": D + 39000 + 8 * 3600}


def test_null_entry_is_deterministic_and_asset_specific():
    n1 = null_entry(D, "BTC", "capitulation_fade", _ref_setup())
    n2 = null_entry(D, "BTC", "capitulation_fade", _ref_setup())
    n3 = null_entry(D, "ETH", "capitulation_fade", _ref_setup())
    assert n1 == n2                        # reproducible, not `random`
    assert n1["ts"] != n3["ts"] or n1["direction"] != n3["direction"]


def test_null_entry_lands_in_window_on_a_5m_boundary_and_copies_geometry():
    ref = _ref_setup()
    n = null_entry(D, "BTC", "sweep_reclaim_v22", ref)
    t = n["ts"] - D
    assert 7 * 3600 <= t < 21 * 3600
    assert t % 300 == 0
    assert n["rr_gross"] == ref["rr_gross"]
    assert n["expiry_ts"] - n["ts"] == ref["expiry_ts"] - ref["ts"]
    assert n["family"] == "sweep_reclaim_v22_null"
    assert n["arm"] == "null"


def test_price_null_entry_resolves_from_a_matching_candle_or_drops_the_slot():
    n = null_entry(D, "BTC", "capitulation_fade", _ref_setup())
    candle = {"t": n["ts"], "o": 100.0, "h": 105.0, "l": 95.0, "c": 102.0,
             "v": 10.0, "tb": 5.0}
    priced = price_null_entry(n, [candle])
    assert priced["entry"] == 102.0
    risk = abs(priced["entry"] - priced["stop"])
    assert abs(abs(priced["target"] - priced["entry"]) / risk
              - n["rr_gross"]) < 0.02   # rounding to cents at ~$100 prices
    # No candle at the drawn timestamp: the slot is dropped, not shifted.
    assert price_null_entry(n, []) is None
