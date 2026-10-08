"""THE CAPTURE WINDOWS (Strategy Builder v2 mandate §3): open interest against 1h and 4h
before, and the hourly funding averaged over the 24 hours before, read from the 5-minute
captures — written here in their real file format, the expected values derived by hand.
A missing capture is undecidable, said why; nothing is read when no criterion needs it."""
from __future__ import annotations

import gzip
import json
from decimal import Decimal as D

from openinterests.research.momentum_breakout import capture
from openinterests.research.strategies import evaluate as ev
from openinterests.research.strategies import momentum, preview

T = 1791374400000 + 9_000                    # 2026-10-07 12:00:09 UTC
STEP, HOUR = 300_000, 3_600_000


def write(root, coin_values):
    """One capture every 5 minutes over the 26 hours before T; `coin_values(t)` → the coin's
    five fields, or None for no line."""
    days = {}
    for i in range(26 * 12 + 1):
        t = T - i * STEP
        ctx = {c: v for c, v in coin_values(t).items() if v is not None}
        days.setdefault(capture._day(t), []).append({"t_ms": t, "ctx": ctx})
    for day, caps in days.items():
        (root / f"{capture.PREFIX}{day}{capture.SUFFIX}").write_bytes(
            gzip.compress("".join(json.dumps(c) + "\n" for c in sorted(caps, key=lambda c: c["t_ms"])).encode()))


def values(t):
    k = (T - t) // STEP                          # 0 at T, rising into the past
    avax = [str(1_000_000 - k * 100), "11", "11", str(D("0.00001") + D(k % 12) * D("0.000001")), "9e7"]
    sui = None if HOUR * 5 <= T - t < HOUR * 6 else [str(5_000 + k), "1.1", "1.1", "0.0000125", "2e7"]
    return {"AVAX": avax, "SUI": sui}


def reading(root, coin, **over):
    oi_now = values(T)[coin][0]
    return ev.Reading(coin=coin, signal_candle_ms=T // ev.H4 * ev.H4 - ev.H4, at_ms=T,
                      ctx={"oi_now": oi_now, "day_notional": "9e7", "funding": "0.00001", "mark": "11"}, **over)


def test_open_interest_against_1h_and_4h_before(tmp_path):
    write(tmp_path, values)
    for w, hours in (("1h", 1), ("4h", 4)):
        past = capture.open_interest_at(tmp_path, "AVAX", T - hours * HOUR)
        assert past == (D(1_000_000 - hours * 12 * 100), T - hours * HOUR)
        v = ev.judge({"element": "m.oi_change", "comparison": "rising", "values": [], "params": {"window": w}},
                     reading(tmp_path, "AVAX", oi_past={w: past}))
        assert (v.state, v.value, v.at_ms) == (ev.PASS, f"1000000 vs {1_000_000 - hours * 1200}", T - hours * HOUR)
        f = ev.judge({"element": "m.oi_change", "comparison": "falling", "values": [], "params": {"window": w}},
                     reading(tmp_path, "AVAX", oi_past={w: past}))
        assert (f.state, f.reason) == (ev.FAIL, f"open interest not falling over {w}")
    same = {"1h": (D(1_000_000), T - HOUR)}                            # unchanged: neither rising nor falling
    for cmp in ("rising", "falling"):
        assert ev.judge({"element": "m.oi_change", "comparison": cmp, "values": [], "params": {"window": "1h"}},
                        reading(tmp_path, "AVAX", oi_past=same)).state == ev.FAIL
    gone = ev.judge({"element": "m.oi_change", "comparison": "rising", "values": [], "params": {"window": "4h"}},
                    reading(tmp_path, "AVAX", oi_past={"4h": None}))
    assert (gone.state, gone.reason) == (ev.UNDECIDABLE, "no capture 4h before")


def test_the_24h_funding_average_needs_every_hour(tmp_path):
    write(tmp_path, values)
    got = preview.funding_averages(tmp_path, ["AVAX", "SUI", "DOGE"], T)
    caps = [T - i * STEP for i in range(24 * 12 + 1)]                   # inside [T − 24 h, T]
    hand = sum(D("0.00001") + D(((T - t) // STEP) % 12) * D("0.000001") for t in caps) / len(caps)
    assert got["AVAX"] == (hand, len(caps))
    assert got["SUI"] == got["DOGE"] == "captures missing in the last 24 h"
    r = reading(tmp_path, "AVAX", funding_24h=got["AVAX"])
    below = ev.judge({"element": "m.funding", "comparison": "below", "values": ["0.0001"], "params": {"window": "24h avg"}}, r)
    above = ev.judge({"element": "m.funding", "comparison": "above", "values": ["0.0001"], "params": {"window": "24h avg"}}, r)
    assert (below.state, D(below.value), above.state, above.reason) == (ev.PASS, hand, ev.FAIL, "24 h average funding out of band")
    miss = ev.judge({"element": "m.funding", "comparison": "below", "values": ["0.0001"], "params": {"window": "24h avg"}},
                    reading(tmp_path, "SUI", funding_24h=got["SUI"]))
    assert (miss.state, miss.reason) == (ev.UNDECIDABLE, "captures missing in the last 24 h")


def test_the_preview_reads_the_captures_only_for_what_a_criterion_needs(tmp_path):
    write(tmp_path, values)
    d = momentum.version(4)
    oi = {**d, "selection": dict(d["selection"], criteria=[
        {"element": "m.oi_change", "comparison": "rising", "values": [], "params": {"window": "1h"}},
        {"element": "m.funding", "comparison": "below", "values": ["0.0001"], "params": {"window": "24h avg"}}])}
    assert preview.capture_needs(oi) == ({"1h"}, True) and preview.capture_needs(d) == (set(), False)

    def contexts(pacer=None, sizes=False):
        return {"t_ms": T, "ctx": {"AVAX": tuple(values(T)["AVAX"])}, "sizes": {}}
    read = lambda *a, **k: []                                            # noqa: E731
    rs, _, _ = preview.readings(["AVAX"], root=tmp_path, now_ms=T, read=read, contexts=contexts,
                                oi_windows={"1h", "4h"}, funding_24h=True)
    r = rs["AVAX"]
    assert r.oi_past == {"1h": (D(1_000_000 - 1200), T - HOUR), "4h": (D(1_000_000 - 4800), T - 4 * HOUR)}
    assert r.funding_24h[1] == 24 * 12 + 1
    rs, _, _ = preview.readings(["AVAX"], root=tmp_path, now_ms=T, read=read, contexts=contexts)
    assert rs["AVAX"].oi_past is None and rs["AVAX"].funding_24h is None
