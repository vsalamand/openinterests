from __future__ import annotations
from openinterests.data.levels import build_levels, build_derived, build_referentiels


STRUCT = {"spot_usd": 64146, "day_low": 63843,
          "vp_week": {"poc": 64100, "val": 63400, "vah": 65400},
          "last_4h_closes": [64200, 64227, 64121]}


def test_levels_from_structure():
    lv = build_levels(STRUCT)
    assert lv["bull_trigger_usd"] == 65400      # weekly VAH
    assert lv["bear_trigger_usd"] == 63400      # weekly VAL
    assert lv["best_4h_candle_close"] == 64227  # max of last_4h_closes
    assert lv["spot_buy_confirm_btc"] == 1000


def test_derived_arithmetic():
    lv = build_levels(STRUCT)
    d = build_derived(STRUCT, lv)
    assert d["dist_up_pct"] == round((65400 - 64146) / 64146 * 100, 1)
    assert d["dist_up_usd"] == 65400 - 64146
    assert d["dist_dn_pct"] == round((64146 - 63400) / 64146 * 100, 1)
    assert d["dip_to_trigger_usd"] == 63843 - 63400   # day_low vs bear trigger
    assert "rounding_rule" in d


def test_referentiels_keys_match_lint_phrases():
    r = build_referentiels({"cohort_7d": {"btc": 27519}}, {"cvd_24h_btc": -1115})
    assert set(r) >= {"this week", "all week", "this morning"}
    assert "27,519" in r["this week"] or "27519" in r["this week"]
