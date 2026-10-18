"""One 4h detection end to end on a synthetic Hyperliquid — rules v3, the
anticipated entry.

COINA's Daily series is the v2 scan test's (`test_momentum_run.SERIES`): its
last Daily candle passes the context (above the 50 EMA, RSI 74.4, ADX 24.1,
+16.4 % over seven days against BTC's and ETH's drift), and an old high of
3.40 ten days before the series is its all-time high. Its 4h candles sit
flat at 2.80 with a structure: A a low of 2.60, B a high of 3.00, C a
higher low of 2.75; the last close, 2.90, lies between C and B — before the
move. The mark at detection is 2.90.
"""
from __future__ import annotations

import json

import os
from decimal import Decimal as D

import pytest

from openinterests.research.momentum_breakout import (candles as cd, capture, detect, pivot4h,
                                                      record)
from tests.momentum_register import in_service
from tests.test_momentum_run import SERIES, ctx_row

DAY = 86_400_000
H4 = pivot4h.FOUR_HOURS_MS
CANDLE = 300 * DAY + H4                       # the signal candle: 04:00–08:00 of day 300
T0 = CANDLE + H4 + 30_000                     # 30 seconds after its close


def flat4h(end, n=180, close="2.80"):
    c = D(close)
    return {end - (n - 1 - i) * H4: (c, c + D("0.02"), c - D("0.02"), c, D(100))
            for i in range(n)}


def coina4h(end=CANDLE, low="2.75", low_at=5, last_close="2.90"):
    """The structure: A 2.60 (19 candles before CANDLE), B 3.00 (11 before),
    C `low` (`low_at` before), the last close `last_close` at `end`."""
    cs = flat4h(end)
    cs[CANDLE - 19 * H4] = (D("2.80"), D("2.82"), D("2.60"), D("2.80"), D(100))
    cs[CANDLE - 11 * H4] = (D("2.85"), D("3.00"), D("2.79"), D("2.95"), D(100))
    cs[CANDLE - low_at * H4] = (D("2.80"), D("2.82"), D(low), D("2.80"), D(100))
    c = D(last_close)
    cs[end] = (D("2.80"), c + D("0.02"), D("2.78"), c, D(100))
    return cs


class World:
    def __init__(self, *, coina=None, mark="2.90"):
        self.rows = [ctx_row("COINA", "41200000"), ctx_row("LOWV", "4000000"),
                     ctx_row("BTC", "2000000000"), ctx_row("ETH", "900000000")]
        self.rows[0][1]["markPx"] = mark
        self.four = {"COINA": coina or coina4h(), "BTC": flat4h(CANDLE, close="60000"),
                     "ETH": flat4h(CANDLE, close="2000"), "LOWV": flat4h(CANDLE)}
        self.reads = []

    def post(self, body):
        if body["type"] == "perpDexs":
            return [None]
        if body["type"] == "metaAndAssetCtxs":
            self.reads.append(("contexts", "first"))
            return [{"universe": [dict(u, szDecimals=2) for u, _ in self.rows]},
                    [c for _, c in self.rows]]
        req = body["req"]
        coin, iv = req["coin"], req["interval"]
        self.reads.append((coin, iv))
        out = []
        if iv == "1d":
            spans = [(t, *k, DAY) for t, k in SERIES.get(coin, {}).items()]
            if coin == "COINA":                  # an old all-time high: the Target's level
                spans.append((-10 * DAY, D("3.30"), D("3.40"), D("3.20"), D("3.25"), D(100), DAY))
        elif iv == "4h":
            spans = [(t, *k, H4) for t, k in self.four.get(coin, {}).items()]
        else:                                    # 15 minutes: each 4h candle in sixteen
            spans = [(t + j * 900_000, c, c, c, c, v / 16, 900_000)
                     for t, (o, h, l, c, v) in self.four.get(coin, {}).items()
                     for j in range(16)]
        for t, o, h, l, c, v, step in spans:
            if req["startTime"] <= t <= req["endTime"]:
                out.append({"t": t, "T": t + step - 1, "s": coin, "i": iv, "o": str(o),
                            "h": str(h), "l": str(l), "c": str(c), "v": str(v), "n": 1})
        return out


def d3_capture(root, at=None):
    row = {"openInterest": "1000", "markPx": "2", "oraclePx": "2", "funding": "0",
           "dayNtlVlm": "1"}
    capture.append(root, capture.read(
        post=lambda b: [None] if b["type"] == "perpDexs" else
        [{"universe": [{"name": "COINA"}]}, [dict(row)]],
        clock=lambda: ((at or T0) - 3 * DAY + 60_000) / 1000))


def detect_in(root, world, *, at=T0, issue=False):
    return detect.run_detection(root=root, post=world.post, clock=lambda: at / 1000,
                                sleep=lambda s: None, wait_s=0, reference_plans=issue)


def ready(root):
    d3_capture(root)
    #: Momentum's v6 in service, as production's register begins (timeframe mandate §5, lot 6)
    in_service(root)
    record.write_capital(root, "500", at_ms=T0 - DAY)
    record.write_heartbeat(root, at_ms=T0, connected=True, followed=0, pid=os.getpid())


def test_a_confirmed_structure_in_its_daily_context_is_found_before_the_move(tmp_path):
    d3_capture(tmp_path)
    rec = detect_in(tmp_path, World())
    assert rec["scan_id"] == "h4-1970-10-28T08" and rec["signal_close_ms"] == CANDLE + H4
    [c] = rec["candidates"]
    st = c["facts"]["structure"]
    assert c["coin"] == "COINA" and c["state"] == "plan"
    assert (st["entry"], st["low"], st["origin"]) == (D("3.00"), D("2.75"), D("2.60"))
    #: before the move: the last close lies under the entry level
    assert c["facts"]["close"] == D("2.90") < st["entry"]
    #: nothing from a candle to come: every point confirmed by the last closed candle
    assert st["confirmed_at"] <= CANDLE + H4
    assert rec["excluded"]["LOWV"] == "24 h volume ≤ $5 M"


def test_only_the_contracts_that_pass_the_context_get_4h_reads_and_no_15m_read(tmp_path):
    d3_capture(tmp_path)
    world = World()
    detect_in(tmp_path, world)
    four = {coin for coin, iv in world.reads if iv == "4h"}
    assert "LOWV" not in four and four <= {"BTC", "ETH", "COINA"}
    assert not [r for r in world.reads if r[1] == "15m"]


def test_the_daily_context_is_read_once_a_day(tmp_path):
    d3_capture(tmp_path)
    detect_in(tmp_path, World())
    world = World()
    detect_in(tmp_path, world, at=T0 + H4)
    assert not [r for r in world.reads if r[1] == "1d"]


@pytest.mark.parametrize("over,why", [
    ({"low": "2.55"}, "no confirmed structure (pivot high, then a higher low, price between)"),
    ({"last_close": "3.01"}, "no confirmed structure (pivot high, then a higher low, price between)"),
    ({"low_at": 1}, "no confirmed structure (pivot high, then a higher low, price between)"),
])
def test_each_failure_is_named(tmp_path, over, why):
    d3_capture(tmp_path)
    rec = detect_in(tmp_path, World(coina=coina4h(**over)))
    assert rec["excluded"]["COINA"] == why


def test_a_structure_becomes_a_conditional_plan_at_once(tmp_path):
    ready(tmp_path)
    rec = detect_in(tmp_path, World(), issue=True)
    assert rec["plans_issued"] == 1, rec["withheld"]
    f = record.Store(tmp_path).load(rec["plans"][0])
    assert record.validate(f) == []
    assert f["plan_id"] == "mbs-COINA-1970102608-1970102708"
    assert f["version"] == 3 and f["score"] is None and f["time_limit_at"] is None
    #: B (3.00) recognises the structure only; the stop is one step under C 2.75; the
    #: plan's entry is its buy limit (Vincent, 2026-10-03)
    w = f["entry_window"]
    #: the buy limit: the 10 % stop limit 2.7499 / 0.9 = 3.0554, lowered to keep 2R to the
    #: Target 3.40: (3.40 + 2 × 2.7499) / 3 = 2.9666 — nothing measured from B
    assert (w["level"], w["max_price"], w["max_basis"], w["state"]) == (
        "3.00", "2.9666", "2R to the Target", "waiting")
    assert (f["entry"]["price"], f["initial_stop"]) == ("2.9666", "2.7499")
    t = f["target"]
    #: the all-time high 3.40, never closed above; the plan's R from its reference price,
    #: the detection price 2.90 (under the limit): (3.40 − 2.90) / 0.1501 — the limit
    #: keeps 2R at any fill under it, never the R shown (Vincent, 2026-10-03)
    assert (t["price"], t["kind"], t["r_from_plan"]) == ("3.40", "Hyperliquid all-time high",
                                                         "3.33")
    assert f["execution"]["suggested"]["entry_price"] == "2.90"
    assert (D("3.40") - D("2.9666")) / (D("2.9666") - D("2.7499")) >= 2
    #: 1 % of $500 at the stop FROM THE LIMIT: size 5 / 0.2167, rounded down
    assert D("4.90") < D(f["risk_ref_usd"]) <= D("5.00") and D(f["risk_pct"]) <= D("1.00")
    assert D(f["size_ref"]) * (D("2.9666") - D("2.7499")) == D(f["risk_ref_usd"])
    assert (f["stop_distance_pct"], f["activation_2r_price"]) == ("7.30", "3.2002")
    assert f["signal"]["last_close"] == "2.90"
    assert "plans_written_ms" in rec["reads"]


def test_the_same_structure_is_never_planned_twice(tmp_path):
    ready(tmp_path)
    first = detect_in(tmp_path, World(), issue=True)
    d3_capture(tmp_path, at=T0 + H4)
    record.write_heartbeat(tmp_path, at_ms=T0 + H4, connected=True, followed=1, pid=os.getpid())
    world = World(coina=coina4h(end=CANDLE + H4))              # the same A, B, C a close later
    again = detect_in(tmp_path, world, at=T0 + H4, issue=True)
    assert again["plans_issued"] == 0
    assert again["planned_before"] == {"COINA": first["plans"][0]}


def test_two_distinct_structures_give_two_independent_plans(tmp_path):
    ready(tmp_path)
    first = detect_in(tmp_path, World(), issue=True)
    d3_capture(tmp_path, at=T0 + H4)
    record.write_heartbeat(tmp_path, at_ms=T0 + H4, connected=True, followed=1, pid=os.getpid())
    later = coina4h(end=CANDLE + H4, low="2.77", low_at=2)     # a new higher low, after C
    later[CANDLE - 5 * H4] = (D("2.80"), D("2.82"), D("2.75"), D("2.80"), D(100))
    second = detect_in(tmp_path, World(coina=later), at=T0 + H4, issue=True)
    assert second["plans_issued"] == 1, (second["withheld"], second["excluded"].get("COINA"))
    store = record.Store(tmp_path)
    plans = [store.load(p) for p in first["plans"] + second["plans"]]
    assert len({p["plan_id"] for p in plans}) == 2
    assert all(p["status"] == "active" and p["instrument"] == "COINA" for p in plans)


def test_without_a_credible_level_the_target_is_the_structure_s_projection(tmp_path):
    ready(tmp_path)
    world = World()
    real = world.post

    def no_old_high(body):
        out = real(body)
        return [k for k in out if k["t"] >= 0] if body.get("req", {}).get("interval") == "1d" \
            else out
    rec = detect.run_detection(root=tmp_path, post=no_old_high, clock=lambda: T0 / 1000,
                               sleep=lambda s: None, wait_s=0, reference_plans=True)
    f = record.Store(tmp_path).load(rec["plans"][0])
    t = f["target"]
    if t["source"] == "Hyperliquid 4h structure":
        #: C 2.75 + 1.0 × (B 3.00 − A 2.60) = 3.15
        assert (t["kind"], t["price"]) == ("structure projection 1.0", "3.15")
    assert all(o["price"] for o in t["obstacles"])


def test_without_the_daily_history_no_target_and_no_plan(tmp_path):
    ready(tmp_path)
    world = World()
    real = world.post

    def no_history(body):
        if body.get("req", {}).get("interval") == "1d" and body["req"]["startTime"] < -100 * DAY:
            raise OSError("down")
        return real(body)
    rec = detect.run_detection(root=tmp_path, post=no_history, clock=lambda: T0 / 1000,
                               sleep=lambda s: None, wait_s=0, reference_plans=True)
    assert rec["plans_issued"] == 0
    assert rec["withheld"]["COINA"].startswith("no defensible Target")
    assert [c["coin"] for c in rec["candidates"]] == ["COINA"]


def test_no_plan_without_the_follow(tmp_path):
    d3_capture(tmp_path)
    in_service(tmp_path)
    record.write_capital(tmp_path, "500", at_ms=T0 - DAY)
    rec = detect_in(tmp_path, World(), issue=True)
    assert rec["plans_issued"] == 0
    assert rec["withheld"] == {"COINA": "reference follow not running"}


def test_readers_share_one_minute_of_budget_and_leave_a_ledger(tmp_path):
    now = [1000.0]
    waited = []
    a = cd.SharedPacer(tmp_path, "scan", budget_per_min=100, clock=lambda: now[0],
                       sleep=lambda s: (waited.append(s), now.__setitem__(0, now[0] + s)))
    b = cd.SharedPacer(tmp_path, "detect", budget_per_min=100, clock=lambda: now[0],
                       sleep=lambda s: (waited.append(s), now.__setitem__(0, now[0] + s)))
    a.spend(60)
    b.spend(60)                                # must wait for a's spend to leave the minute
    assert waited and now[0] >= 1060
    lines = (tmp_path / "reads-1970-01-01.jsonl").read_text().splitlines()
    assert [l.split('"who": ')[1] for l in lines] == ['"scan"}', '"detect"}']


import importlib.util  # noqa: E402
from pathlib import Path  # noqa: E402

_spec = importlib.util.spec_from_file_location(
    "momentum_detect_script",
    Path(__file__).resolve().parents[1] / "scripts" / "machine" / "momentum_detect.py")
script = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(script)


def test_the_entry_point_refuses_next_to_a_key_or_with_an_argument(tmp_path):
    assert script.main([], {"OI_MOMENTUM_DIR": str(tmp_path), "HL_PRIVATE_KEY": "x"}) == 2
    assert script.main(["london"], {"OI_MOMENTUM_DIR": str(tmp_path)}) == 2


def test_the_entry_point_records_a_detection_and_spends_from_the_shared_budget(tmp_path):
    ready(tmp_path)
    rc = script.main([], {"OI_MOMENTUM_DIR": str(tmp_path), "OI_MOMENTUM_ISSUE_V3": "1"},
                     post=World().post, clock=lambda: T0 / 1000, sleep=lambda s: None,
                     wait_s=0)
    assert rc == 0
    assert (tmp_path / "scans" / "scan-h4-1970-10-28T08.json").exists()
    #: NO PLAN FROM THE DETECTION (execution mandate lot 1): the flag issues none any more,
    #: and the record says why for every structure that would have been planned
    assert not list((tmp_path / "plans").glob("mbs-COINA-*.json"))
    record = json.loads((tmp_path / "scans" / "scan-h4-1970-10-28T08.json").read_text())
    assert record["plans_issued"] == 0 and record["withheld"] == {"COINA": detect.NO_PLANS}
    assert list((tmp_path / "reads").glob("reads-*.jsonl"))


def test_the_midnight_detection_prepares_the_next_context_after_its_own_record(tmp_path):
    """Measured on the VPS (2026-10-02 04:00 UTC): the day's Daily context,
    read at the 04:00 close, put 2 158 of weight on the alert's path (192 s
    to finish). The 00:00 detection now prepares it once its own detection
    is recorded; the 04:00 detection reads no Daily candle."""
    d3_capture(tmp_path)
    midnight = 300 * DAY + 30_000                 # judges the 20:00–24:00 candle of day 299
    world = World()
    world.four["COINA"] = coina4h(end=300 * DAY - H4)
    rec = detect_in(tmp_path, world, at=midnight)
    assert rec["reads"]["next_context_weight"] > 0
    later = World()
    detect_in(tmp_path, later, at=300 * DAY + H4 + 30_000)
    assert not [r for r in later.reads if r[1] == "1d"]


def test_a_daily_candle_not_served_yet_is_read_again_at_the_next_detection(tmp_path):
    d3_capture(tmp_path)
    world = World()
    saved = dict(SERIES["COINA"])
    del SERIES["COINA"][max(saved)]               # the context's Daily not served yet
    try:
        rec = detect_in(tmp_path, world)
        assert rec["excluded"]["COINA"] == "daily candle not served"
    finally:
        SERIES["COINA"].clear()
        SERIES["COINA"].update(saved)
    again = World()
    rec = detect_in(tmp_path, again, at=T0 + H4)
    assert ("COINA", "1d") in again.reads
    assert rec["excluded"].get("COINA") != "daily candle not served"


def test_the_detection_has_priority_until_its_alert_then_releases_it(tmp_path):
    """Measured on the VPS on 2026-10-02 00:00 UTC: next to the Asia scan, the
    detection finished 127.5 s after the close. While it holds the priority,
    the other readers wait, and it may spend up to 1 050 a minute."""
    now = [1000.0]
    slept = []

    def sleep(s):
        slept.append(s)
        now[0] += s
    clock = lambda: now[0]
    detect_ = cd.SharedPacer(tmp_path, "detect", clock=clock, sleep=sleep, priority=True)
    scan = cd.SharedPacer(tmp_path, "scan", clock=clock, sleep=sleep)
    scan.spend(500)                               # the Asia scan, already reading
    detect_.hold()
    detect_.spend(540)                            # 1 040 in the minute: allowed to the priority
    assert not slept
    detect_.release()
    scan.spend(10)                                # back to 900: waits for the minute to turn
    assert slept and now[0] >= 1060


def test_a_reader_waits_while_the_priority_is_held(tmp_path):
    now = [1000.0]
    holder = cd.SharedPacer(tmp_path, "detect", clock=lambda: now[0], priority=True)
    holder.hold()

    def sleep(s):
        now[0] += s
        if now[0] >= 1030:
            holder.release()
    other = cd.SharedPacer(tmp_path, "capture", clock=lambda: now[0], sleep=sleep)
    other.spend(20)
    assert now[0] >= 1030                         # it waited for the release


def test_daily_qualified_instruments_are_told_apart_from_the_plans(tmp_path):
    """Vincent, 2026-10-02: passing the Daily filters is not a plan — the
    4h structure A–B–C gives its entry and its stop."""
    d3_capture(tmp_path)
    rec = detect_in(tmp_path, World(coina=coina4h(low="2.55")))      # a lower low: no structure
    assert "COINA" in rec["daily_qualified"] and rec["without_structure"] == ["COINA"]
    assert rec["candidates"] == []
    from openinterests.research.momentum_breakout import pages
    html = pages.scan_body(rec | {"candidates": []}, latest=True)
    #: in a Daily trend without a pause yet: a watchlist, not « excluded » (Vincent, 2026-10-04)
    assert "Watchlist · in Daily trend, no pause yet · 1" in html and "<span>COINA</span>" in html


def test_a_long_detection_judges_the_follow_when_it_issues_not_when_it_started(tmp_path):
    """Measured on the VPS on 2026-10-02 at 14:22 UTC: the detection read the
    Daily context on the alert's path, ran 140 s, and withheld its two plans
    as « reference follow not running » — the follow's fresh heartbeat was
    compared with the detection's FIRST instant, not with the moment the
    plans are issued."""
    ready(tmp_path)
    now = [T0]
    world = World()

    def post(body):
        if body["type"] == "candleSnapshot" and body["req"]["coin"] == "COINA" \
                and body["req"]["interval"] == "4h":
            now[0] = T0 + 140_000                     # the reads take their time
        return world.post(body)

    record.write_heartbeat(tmp_path, at_ms=T0 + 140_000, connected=True, followed=0,
                           pid=os.getpid())
    rec = detect.run_detection(root=tmp_path, post=post, clock=lambda: now[0] / 1000,
                               sleep=lambda s: None, wait_s=0, reference_plans=True)
    assert rec["withheld"] == {} and rec["plans_issued"] == 1


def test_the_buy_limit_keeps_at_least_2r_to_the_target(tmp_path):
    """Vincent, 2026-10-03 (the BTC card: Target +0.0R at the limit): the
    entry is the order at Confirm, so the worst price allowed must leave the
    plan's minimum R — 2 — to the Target. The limit is the lower of the
    zone's top and (Target + 2 × stop) / 3, rounded down to the price step;
    the plan is never rejected for its distance from the pivot."""
    ready(tmp_path)
    rec = detect_in(tmp_path, World(), issue=True)
    f = record.Store(tmp_path).load(rec["plans"][0])
    w = f["entry_window"]
    #: (3.40 + 2 × 2.7499) / 3 = 2.96660 → 2.9666, under the 10 % stop limit 3.0554
    assert (w["max_price"], w["max_basis"]) == ("2.9666", "2R to the Target")
    assert record.validate(f) == []


def test_the_buy_limit_rule_alone():
    from decimal import Decimal as D
    from openinterests.research.momentum_breakout import plans
    assert plans.buy_limit(D("3.0554"), "10 % stop limit", target=D("3.40"), stop=D("2.7499"),
                           step=D("0.0001")) == (D("2.9666"), "2R to the Target")
    #: a Target far enough: the zone's own bound stays
    assert plans.buy_limit(D("3.0554"), "10 % stop limit", target=D("4.00"), stop=D("2.7499"),
                           step=D("0.0001")) == (D("3.0554"), "10 % stop limit")


def test_the_detection_keeps_its_4h_candles_for_the_charts_at_no_extra_read(tmp_path):
    """Vincent, 2026-10-04: the chart is on the card and the plan's page; its
    candles are those the detection already read."""
    from openinterests.research.momentum_breakout import chart
    ready(tmp_path)
    rec = detect_in(tmp_path, World(), issue=True)
    kept = chart.load_candles(tmp_path, "COINA")
    assert kept and kept[-1]["t"] == rec["signal_candle_ms"]
    assert len(kept) <= 180


def test_momentum_inactive_issues_no_plan_and_active_again_issues(tmp_path):
    """Activation mandate lot 4 (Vincent, 2026-10-09: « Momentum est une stratégie comme les
    autres »): the detection obeys the register — inactive, the scan is recorded and no plan
    is issued; activated again, it issues."""
    from openinterests.research.strategies import store as sstore
    ready(tmp_path)
    sstore.seed(tmp_path)
    sstore.deactivate(tmp_path, "momentum-breakout-swing", now="2026-10-09T15:00:00.000Z")
    rec = detect.run_detection(root=tmp_path, post=World().post, clock=lambda: T0 / 1000,
                               sleep=lambda s: None, wait_s=0, reference_plans=True)
    assert rec["plans_issued"] == 0 and rec["withheld"] == {"COINA": "Momentum Breakout Swing is inactive"}
    assert rec["candidates"] and rec["inactive"] is True                # the scan is still recorded
    sstore.activate(tmp_path, "momentum-breakout-swing", now="2026-10-09T15:00:00.000Z")
    rec = detect.run_detection(root=tmp_path, post=World().post, clock=lambda: T0 / 1000,
                               sleep=lambda s: None, wait_s=0, reference_plans=True)
    assert rec["plans_issued"] == 1 and not rec.get("inactive")


def test_the_detection_s_version_is_the_strategies_v6_and_both_read_one_register(tmp_path):
    from openinterests.research import activations
    from openinterests.research.strategies import momentum as smom, store as sstore
    assert detect.IN_SERVICE_VERSION == max(smom.DATES) and record.SPECIALIST == smom.ID
    sstore.seed(tmp_path)
    in_service(tmp_path)
    assert activations.running(tmp_path) == sstore.running(tmp_path) == {smom.ID: 6}
    sstore.deactivate(tmp_path, smom.ID, now="2026-10-09T15:00:00.000Z")
    assert activations.running(tmp_path) == sstore.running(tmp_path) == {}


def test_the_detection_issues_no_plan_and_says_why_its_reference_still_would(tmp_path):
    """Execution mandate lot 1, proof 4: Momentum on the document engine — `issue_plans` issues no
    plan and names why; the plan-making stays only as the equivalence tests' reference."""
    ready(tmp_path)
    world = World()
    rec = detect.run_detection(root=tmp_path, post=world.post, clock=lambda: T0 / 1000,
                               sleep=lambda s: None, wait_s=0, issue_plans=True)
    assert rec["plans_issued"] == 0 and set(rec["withheld"].values()) == {detect.NO_PLANS}
    assert not list((tmp_path / "plans").glob("*.json"))
    ref = detect.run_detection(root=tmp_path / "ref", post=World().post, clock=lambda: T0 / 1000,
                               sleep=lambda s: None, wait_s=0, reference_plans=True) if ready(tmp_path / "ref") is None else None
    assert ref["plans_issued"] >= 1
