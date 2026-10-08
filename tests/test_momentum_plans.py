"""Plans issued from a scan — mandate §2, §3, §5.

Written before the module; every number derived by hand on the review's
Coin A: entry (the scan's mark) 3.500; breakout candle low 3.1801; the stop
one price step (five significant figures, here 0.0001) below it: 3.1800;
reference capital $10 000 → 0.75 % = $75; size 75 / 0.32 = 234.375,
rounded DOWN to the asset's 2 size decimals: 234.37; risk at the stop
234.37 × 0.32 = 74.9984 (never above 75); +2 R 3.500 + 0.64 = 4.140; stop
distance 0.32 / 3.5 = 9.14 %. The breakout day opens 2026-10-01 00:00 UTC,
closes 2026-10-02 00:00 UTC; the signal expires 48 hours later.
"""
from __future__ import annotations

import copy
from decimal import Decimal as D

import pytest

from openinterests.research.momentum_breakout import plans, record as rec

DAY = 86_400_000
BREAKOUT_DAY = rec.ms("2026-10-01T00:00:00.000Z")
SCAN_MS = rec.ms("2026-10-02T00:00:31.000Z")


def candidate(coin="COINA", rank=1, low="3.1801", mark="3.500"):
    return {"coin": coin, "rank": rank, "state": "plan", "asset_id": "coin-a",
            "day_notional": "41200000", "market_cap": "612000000", "price_gap": "0",
            "mark": mark, "funding": "0.00004",
            "daily": {"close": "3.49", "open": "3.245", "high": "3.53", "low": low,
                      "breakout_day_ms": BREAKOUT_DAY,
                      "change_24h": "0.124", "change_7d": "0.279", "high_20": "3.36",
                      "breakout": True, "body": "0.71", "upper_wick": "0.12", "ema_50": "2.9",
                      "rsi_14": "66", "adx_14": "29"},
            "oi_now": "1061", "oi_d3": "1000", "oi_d3_at_ms": SCAN_MS - 3 * DAY,
            "volume_bounds": ["2.2", "2.4"],
            "score": {"total": "54.1", "total_unrounded": "54.05", "comparator": "BTC",
                      "factors": {"relative_volume": "10.4167", "cleanliness": "8.75",
                                  "outperformance": "20", "adx": "5.8333",
                                  "open_interest": "3.05", "funding": "6"},
                      "relative_volume_estimate": {"value": "2.3", "kind": "estimate",
                                                   "low": "2.2", "high": "2.4"}}}


def scan(*cands):
    return {"scan_id": "asia-2026-10-02", "session": "asia",
            "label": "Asia open · Fri 2 Oct, 09:00 Tokyo (02:00 Paris)",
            "decision_ms": SCAN_MS, "candidates": list(cands), "excluded": {}, "counts": {},
            "reads": {"asset_contexts_ms": SCAN_MS}}


CAPITAL = {"reference_usd": "10000", "set_at": "2026-10-01T12:00:00.000Z"}
SZ = {"COINA": 2, "COINB": 0, "COINC": 1}


def issue(tmp_path, record, capital=CAPITAL):
    return plans.issue(record, store=rec.Store(tmp_path), capital=capital, sz_decimals=SZ)


def test_the_plan_of_the_reviews_coin_a(tmp_path):
    out = issue(tmp_path, scan(candidate()))
    [f] = out["issued"]
    assert rec.validate(f) == []
    assert f["plan_id"] == "mbs-asia-2026-10-02-COINA"
    assert f["entry"] == {"mode": "confirmed", "price": "3.500",
                          "at": "2026-10-02T00:00:31.000Z", "recomputed": False}
    assert f["initial_stop"] == "3.1800"
    assert f["size_ref"] == "234.37"
    assert D(f["risk_ref_usd"]) == D("74.9984")
    assert D(f["risk_ref_usd"]) <= D("75")
    assert f["risk_pct"] == "0.75"
    assert f["activation_2r_price"] == "4.1400"
    assert f["stop_distance_pct"] == "9.14"
    assert f["signal_expires_at"] == "2026-10-04T00:00:00.000Z"
    assert f["time_limit_at"] == "2026-10-16T00:00:31.000Z"
    assert f["execution"]["suggested"] == {"at": "2026-10-02T00:00:31.000Z",
                                           "entry_price": "3.500", "size": "234.37"}
    assert f["decision"]["choice"] == "pending" and f["status"] == "active"
    assert f["result"]["state"] == "open"
    assert rec.Store(tmp_path).load(f["plan_id"]) == f


def test_without_a_reference_capital_no_priced_plan_is_issued(tmp_path):
    out = issue(tmp_path, scan(candidate()), capital=None)
    assert out["issued"] == []
    assert out["withheld"] == {"COINA": "no reference capital"}
    assert rec.Store(tmp_path).all() == []


def test_a_stop_beyond_ten_percent_rejects_the_plan(tmp_path):
    # entry 3.500, low 3.1499 → stop 3.1498, distance 0.3502 / 3.5 = 10.006 %
    out = issue(tmp_path, scan(candidate(low="3.1499")))
    assert out["issued"] == [] and out["withheld"] == {"COINA": "stop beyond 10 %"}


def test_a_stop_at_exactly_ten_percent_is_kept(tmp_path):
    # entry 3.500, stop 3.15 exactly (low 3.1501): distance 10 %, not beyond
    assert issue(tmp_path, scan(candidate(low="3.1501")))["issued"]


def test_the_size_is_rounded_down_to_the_assets_size_decimals(tmp_path):
    # COINB, 0 size decimals: 75 / 0.32 = 234.375 → 234; risk 74.88
    f = issue(tmp_path, scan(candidate(coin="COINB")))["issued"][0]
    assert f["size_ref"] == "234" and D(f["risk_ref_usd"]) == D("74.88")


def test_the_price_step_follows_five_significant_figures(tmp_path):
    # mark 0.35000, low 0.31801 → step 0.00001 → stop 0.31800
    f = issue(tmp_path, scan(candidate(coin="COINC", low="0.31801", mark="0.35000")))["issued"][0]
    assert f["initial_stop"] == "0.31800"


def test_every_plan_state_candidate_becomes_a_plan_seven_included(tmp_path):
    """Vincent, 2026-10-08: no cap — `rank` marks every one a plan, `issue` issues all."""
    from openinterests.research.momentum_breakout import scan as sc
    cands = [dict(candidate(coin=c), day_notional=D(1), score=dict(candidate(coin=c).get("score") or {}, total_unrounded=D(10 - i)))
             for i, c in enumerate(["A1", "A2", "A3", "A4", "A5", "A6", "A7"])]
    out = plans.issue(scan(*sc.rank(cands)), store=rec.Store(tmp_path), capital=CAPITAL,
                      sz_decimals={c["coin"]: 2 for c in cands})
    assert [f["instrument"] for f in out["issued"]] == ["A1", "A2", "A3", "A4", "A5", "A6", "A7"]


def test_a_record_from_before_8_oct_keeps_its_ranked_beyond_candidates_unissued(tmp_path):
    cands = [dict(candidate(coin=c, rank=i + 1), state="plan" if i < 6 else "candidate")
             for i, c in enumerate(["A1", "A2", "A3", "A4", "A5", "A6", "A7"])]
    out = plans.issue(scan(*cands), store=rec.Store(tmp_path), capital=CAPITAL,
                      sz_decimals={c["coin"]: 2 for c in cands})
    assert [f["instrument"] for f in out["issued"]] == ["A1", "A2", "A3", "A4", "A5", "A6"]


def test_no_new_plan_while_one_is_active_on_the_instrument(tmp_path):
    issue(tmp_path, scan(candidate()))
    later = copy.deepcopy(scan(candidate()))
    later["scan_id"], later["decision_ms"] = "london-2026-10-02", SCAN_MS + 7 * 3600_000
    out = issue(tmp_path, later)
    assert out["issued"] == [] and out["withheld"] == {"COINA": "plan already active"}


def stopped(tmp_path, exit_at, reason="initial stop"):
    store = rec.Store(tmp_path)
    f = issue(tmp_path, scan(candidate()))["issued"][0]

    def close(x):
        x["status"] = "closed"
        x["result"] = dict(x["result"], state="final",
                           exit={"reason": reason, "at": exit_at, "price": "3.17"})
        return x
    store.update(f["plan_id"], close)


def later_scan(days):
    s = scan(candidate())
    s["scan_id"] = f"asia-later-{days}"
    s["decision_ms"] = SCAN_MS + days * DAY
    return s


def test_not_again_during_fourteen_days_after_a_stop(tmp_path):
    stopped(tmp_path, "2026-10-03T00:00:00.000Z")
    assert issue(tmp_path, later_scan(13))["withheld"] == {"COINA": "stopped within 14 days"}
    assert issue(tmp_path, later_scan(16))["issued"]


def test_an_exit_at_the_time_limit_does_not_block_a_new_plan(tmp_path):
    stopped(tmp_path, "2026-10-16T00:00:31.000Z", reason="14-day limit")
    assert issue(tmp_path, later_scan(15))["issued"]


def test_issuing_the_same_scan_twice_issues_nothing_new(tmp_path):
    issue(tmp_path, scan(candidate()))
    assert issue(tmp_path, scan(candidate()))["issued"] == []
    assert len(rec.Store(tmp_path).all()) == 1


def test_the_fiche_records_its_filters_with_sources_and_read_times(tmp_path):
    f = issue(tmp_path, scan(candidate()))["issued"][0]
    names = [x["name"] for x in f["filters"]]
    assert names[:3] == ["24 h volume", "24 h change", "7-day change"]
    assert "market cap" not in names
    assert all(x["read_at"] == "2026-10-02T00:00:31.000Z" or x["name"] == "open interest"
               for x in f["filters"])



def test_the_relative_strength_row_records_the_gaps_when_the_scan_has_them(tmp_path):
    """Vincent, 2026-10-01: the card shows the outperformance over 24 h and
    7 days; a scan recorded before has the comparator alone."""
    rows = {x["name"]: x["value"] for x in issue(tmp_path / "a", scan(dict(
        candidate(), outperformance=["0.081", "0.21"])))["issued"][0]["filters"]}
    assert rows["relative strength"] == "beats BTC by 0.081 over 24 h and 0.21 over 7 days"
    rows = {x["name"]: x["value"] for x in issue(tmp_path / "b", scan(candidate()))[
        "issued"][0]["filters"]}
    assert rows["relative strength"] == "beats BTC"


def test_the_entry_is_the_mark_read_when_the_fiche_is_written(tmp_path):
    """The follow counts the entry as its first observation: an entry dated at
    the scan's read, 70 seconds before the fiche exists, would open with a
    silence over 10 s and leave every plan incomplete. The entry is the mark
    read again at issuance."""
    at = SCAN_MS + 70_000
    out = plans.issue(scan(candidate()), store=rec.Store(tmp_path), capital=CAPITAL,
                      sz_decimals=SZ, entries={"COINA": ("3.512", at)})
    f = out["issued"][0]
    assert f["entry"] == {"mode": "confirmed", "price": "3.512", "at": rec.iso(at),
                          "recomputed": False}
    assert f["execution"]["suggested"] == {"at": rec.iso(at), "entry_price": "3.512",
                                           "size": f["size_ref"]}
    assert f["time_limit_at"] == rec.iso(at + 14 * DAY)
    assert f["scan_at"] == rec.iso(SCAN_MS)


def test_without_a_fresh_mark_the_plan_is_withheld(tmp_path):
    out = plans.issue(scan(candidate()), store=rec.Store(tmp_path), capital=CAPITAL,
                      sz_decimals=SZ, entries={})
    assert out["withheld"] == {"COINA": "no mark at issuance"}



def test_a_plan_keeps_its_exact_contract_and_its_rules_version(tmp_path):
    f = issue(tmp_path, scan(candidate()))["issued"][0]
    assert f["identity"] == {"market": "first", "contract": "COINA"}
    assert f["version"] == 2 and f["schema"] == "momentum-breakout-plan/3"
    c = candidate(coin="xyz:COINA")
    c["market"] = "xyz"
    g = plans.issue(scan(c), store=rec.Store(tmp_path / "x"), capital=CAPITAL,
                    sz_decimals={"xyz:COINA": 2})["issued"][0]
    assert g["identity"] == {"market": "xyz", "contract": "xyz:COINA"}


def test_each_plan_freezes_its_reference_fee(tmp_path):
    f = issue(tmp_path, scan(candidate()))["issued"][0]
    assert f["reference_fee"] == {"taker_rate": "0.00045", "basis": "first market: taker 0.045 %",
                                  "confirmed": True}
    c = candidate(coin="xyz:COINA")
    c["market"] = "xyz"
    g = plans.issue(scan(c), store=rec.Store(tmp_path / "x"), capital=CAPITAL,
                    sz_decimals={"xyz:COINA": 2},
                    fee_params={"xyz:COINA": {"deployer_fee_scale": "1.0",
                                              "growth_mode": True}})["issued"][0]
    assert D(g["reference_fee"]["taker_rate"]) == D("0.00009")
    assert g["reference_fee"]["confirmed"] is False
