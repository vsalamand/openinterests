"""One 4h detection end to end on a synthetic Hyperliquid — rules v3.

COINA's Daily series is the v2 scan test's (`test_momentum_run.SERIES`): its
last Daily candle passes the context (above the 50 EMA, RSI 74.4, ADX 24.1,
+16.4 % over seven days against BTC's and ETH's drift). Its 4h candles sit
flat at 2.80 with one pivot high of 2.90, then the signal candle closes at
3.00 on three times the volume. The mark at detection is 3.00.
"""
from __future__ import annotations

import os
from decimal import Decimal as D

import pytest

from openinterests.research.momentum_breakout import (candles as cd, capture, detect, pivot4h,
                                                      record)
from tests.test_momentum_run import SERIES, ctx_row

DAY = 86_400_000
H4 = pivot4h.FOUR_HOURS_MS
CANDLE = 300 * DAY + H4                       # the signal candle: 04:00–08:00 of day 300
T0 = CANDLE + H4 + 30_000                     # 30 seconds after its close


def flat4h(end, n=180, close="2.80"):
    c = D(close)
    return {end - (n - 1 - i) * H4: (c, c + D("0.02"), c - D("0.02"), c, D(100))
            for i in range(n)}


def coina4h(end=CANDLE, **signal):
    cs = flat4h(end)
    cs[end - 5 * H4] = (D("2.82"), D("2.90"), D("2.79"), D("2.85"), D(100))   # the pivot
    o, h, l, c, v = (signal.get(x, d) for x, d in
                     (("o", "2.85"), ("h", "3.02"), ("l", "2.84"), ("c", "3.00"), ("v", "300")))
    cs[end] = (D(o), D(h), D(l), D(c), D(v))
    return cs


class World:
    def __init__(self, *, coina=None, mark="3.0"):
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


def d3_capture(root):
    row = {"openInterest": "1000", "markPx": "2", "oraclePx": "2", "funding": "0",
           "dayNtlVlm": "1"}
    capture.append(root, capture.read(
        post=lambda b: [None] if b["type"] == "perpDexs" else
        [{"universe": [{"name": "COINA"}]}, [dict(row)]],
        clock=lambda: (T0 - 3 * DAY + 60_000) / 1000))


def detect_in(root, world, *, at=T0, issue=False):
    return detect.run_detection(root=root, post=world.post, clock=lambda: at / 1000,
                                sleep=lambda s: None, wait_s=0, issue_plans=issue)


def ready(root):
    d3_capture(root)
    record.write_capital(root, "500", at_ms=T0 - DAY)
    record.write_heartbeat(root, at_ms=T0, connected=True, followed=0, pid=os.getpid())


def test_a_4h_close_above_the_pivot_in_its_daily_context_is_a_signal(tmp_path):
    d3_capture(tmp_path)
    rec = detect_in(tmp_path, World())
    assert rec["scan_id"] == "h4-1970-10-28T08" and rec["signal_close_ms"] == CANDLE + H4
    [c] = rec["candidates"]
    assert c["coin"] == "COINA" and c["state"] == "plan"
    assert c["signal"]["level"] == D("2.90") and c["signal"]["close"] == D("3.00")
    assert rec["excluded"]["LOWV"] == "24 h volume ≤ $5 M"
    assert rec["excluded"]["BTC"] and rec["excluded"]["ETH"]
    assert c["volume_bounds"][0] >= D("1.8")


def test_only_the_contracts_that_pass_the_context_get_4h_reads(tmp_path):
    d3_capture(tmp_path)
    world = World()
    rec = detect_in(tmp_path, world)
    four = {coin for coin, iv in world.reads if iv == "4h"}
    assert "LOWV" not in four and four <= {"BTC", "ETH", "COINA"}
    assert rec["reads"]["four_hour_reads"] == len(
        [c for c, why in rec["excluded"].items() if why in ("no confirmed 4h pivot high",)]) + 1
    assert {coin for coin, iv in world.reads if iv == "15m"} == {"COINA"}


def test_the_daily_context_is_read_once_a_day(tmp_path):
    d3_capture(tmp_path)
    detect_in(tmp_path, World())
    world = World()
    detect_in(tmp_path, world, at=T0 + H4)
    assert not [r for r in world.reads if r[1] == "1d"]


@pytest.mark.parametrize("signal,why", [
    ({"c": "2.88", "h": "2.89", "o": "2.81", "l": "2.80"}, "no 4h close above the pivot"),
    ({"v": "120"}, "volume below 1.8×"),
    ({"o": "2.95", "h": "3.20", "l": "2.84"}, "breakout not clean"),
])
def test_each_failure_is_named(tmp_path, signal, why):
    d3_capture(tmp_path)
    rec = detect_in(tmp_path, World(coina=coina4h(**signal)))
    assert rec["excluded"]["COINA"] == why


def test_a_signal_becomes_a_rules_v3_plan_at_once(tmp_path):
    ready(tmp_path)
    rec = detect_in(tmp_path, World(), issue=True)
    assert rec["plans_issued"] == 1, rec["withheld"]
    f = record.Store(tmp_path).load(rec["plans"][0])
    assert record.validate(f) == []
    assert f["version"] == 3 and f["score"] is None and f["time_limit_at"] is None
    assert f["initial_stop"] == "2.8399"                 # one step under the 4h low 2.84
    assert f["signal"]["level"] == "2.90" and f["signal"]["close_at"] == record.iso(CANDLE + H4)
    assert f["signal_expires_at"] == record.iso(CANDLE + H4 + 48 * 3600 * 1000)
    w = f["entry_window"]
    #: entry 3.0, R 0.1601: + 0.5 R = 3.08005; 10 % stop limit 2.8399 / 0.9 = 3.15544…
    assert (w["max_price"], w["max_basis"], w["state"]) == ("3.0800", "plan price + 0.5 R", "open")
    assert D(f["risk_ref_usd"]) <= D("3.75")
    assert "plans_written_ms" in rec["reads"]
    #: The nearest level above the 4h candle's high 3.02: the old high 3.40,
    #: (3.40 − 3.0) / 0.1601 = 2.50 R from the plan price; a third sold there.
    t = f["target"]
    assert (t["price"], t["kind"], t["r_from_plan"], t["share"]) == \
        ("3.40", "Hyperliquid all-time high", "2.50", "1/3")


def test_a_signal_without_a_defensible_target_stays_a_candidate(tmp_path, monkeypatch):
    ready(tmp_path)
    world = World()
    real = world.post

    def no_old_high(body):
        out = real(body)
        return [k for k in out if k["t"] >= 0] if body.get("req", {}).get("interval") == "1d" \
            else out
    rec = detect.run_detection(root=tmp_path, post=no_old_high, clock=lambda: T0 / 1000,
                               sleep=lambda s: None, wait_s=0, issue_plans=True)
    assert rec["plans_issued"] == 0
    assert rec["withheld"]["COINA"].startswith("no defensible Target")
    assert [c["coin"] for c in rec["candidates"]] == ["COINA"]


def test_a_price_back_at_the_pivot_at_detection_gives_no_plan(tmp_path):
    ready(tmp_path)
    rec = detect_in(tmp_path, World(mark="2.90"), issue=True)
    assert rec["plans_issued"] == 0
    assert rec["withheld"] == {"COINA": "breakout no longer holds at detection"}


def test_no_plan_without_the_follow(tmp_path):
    d3_capture(tmp_path)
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
    assert list((tmp_path / "plans").glob("mbs-h4-1970-10-28T08-COINA.json"))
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
