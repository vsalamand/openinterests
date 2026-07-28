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


def test_below_value_first_reclaim_becomes_the_up_trigger():
    struct = {"spot_usd": 63366, "pdl": 63100,
              "vp_week": {"poc": 64700, "val": 64000, "vah": 65900},
              "vp_comp30": {"poc": 62400, "val": 62000, "vah": 66500}}
    options = {"flip_usd": 62400}
    orderbook = {"top_bid_wall_price": 63400, "top_ask_wall_price": 63900}
    lv = build_levels(struct, options, orderbook)
    assert lv["bull_trigger_usd"] == 64000   # the VAL reclaim, not the +4% VAH
    assert lv["bear_trigger_usd"] == 63100   # nearest shelf below spot (pdl)


def test_below_value_ignores_shelves_hugging_spot():
    struct = {"spot_usd": 63366,
              "vp_week": {"val": 64000, "vah": 65900},
              "vp_comp30": {"val": 62000}}
    orderbook = {"top_bid_wall_price": 63360}  # 0.01% below spot: noise
    lv = build_levels(struct, None, orderbook)
    assert lv["bear_trigger_usd"] == 62000


def test_above_value_first_giveback_becomes_the_down_trigger():
    struct = {"spot_usd": 66500, "pdh": 66900,
              "vp_week": {"val": 64000, "vah": 65900},
              "vp_comp30": {"vah": 67200}}
    lv = build_levels(struct)
    assert lv["bear_trigger_usd"] == 65900   # holding the VAH from above
    assert lv["bull_trigger_usd"] == 66900   # nearest shelf above (pdh)


def test_inside_value_keeps_vah_val_pair():
    lv = build_levels(STRUCT)
    assert lv["bull_trigger_usd"] == 65400 and lv["bear_trigger_usd"] == 63400
