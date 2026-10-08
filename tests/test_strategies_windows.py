"""THE WINDOWS (Strategy Builder v2 mandate §3): the price change over 1h, 4h and 30 days,
the volume over 1h, 4h and 7 days (volume × close, an estimate) and its change against the
window before, and the relative strength over 24 h and 4h — each recomputed here by hand
from the raw candles of the fixture, never through the code under test."""
from __future__ import annotations

from decimal import Decimal as D

import pytest

from openinterests.research.strategies import evaluate as ev
from openinterests.research.strategies import momentum, preview
from tests.test_strategies_timeframes import F, _k, reading

READ, SIGNAL, DAY, H4 = F["read_ms"], F["signal_ms"], 86_400_000, 14_400_000


def closed(coin, iv):
    """The raw candles closed as the evaluator closes them, as floats-free Decimals."""
    step = {"1h": 3_600_000, "4h": H4, "12h": 43_200_000, "1d": DAY}[iv]
    rows = [_k(r) for r in F["raw"][coin][iv]]
    end = READ if iv in ("1h", "12h") else SIGNAL + (H4 if iv == "4h" else 0)
    return [k for k in rows if (k["t"] + step <= end if iv != "4h" else k["t"] <= SIGNAL)]


def judge(e, w, cmp="above", values=("0",), coin="AVAX", **over):
    return ev.judge({"element": e, "comparison": cmp, "values": list(values), "params": {"window": w}}, reading(coin, **over))


@pytest.mark.parametrize("w, iv, n", [("1h", "1h", 1), ("4h", "4h", 1), ("30d", "1d", 30)])
def test_the_price_change_over_a_window(w, iv, n):
    cs = closed("AVAX", iv)
    v = judge("m.change", w, "at_least", ["-1"])
    assert (D(v.value), v.state) == (cs[-1]["c"] / cs[-1 - n]["c"] - 1, ev.PASS)


@pytest.mark.parametrize("w, iv, n", [("1h", "1h", 1), ("4h", "4h", 1), ("7d", "1d", 7)])
def test_the_volume_over_a_window_is_volume_times_close(w, iv, n):
    cs = closed("TAO", iv)
    v = judge("m.volume", w, "below", ["1"], coin="TAO")
    assert (D(v.value), v.state, v.reason) == (sum(k["v"] * k["c"] for k in cs[-n:]), ev.FAIL, f"{w} volume out of band")


@pytest.mark.parametrize("w, iv, n", [("1h", "1h", 1), ("4h", "4h", 1), ("12h", "12h", 1), ("24h", "1d", 1)])
def test_the_volume_change_against_the_window_before(w, iv, n):
    cs = closed("BTC", iv)
    vol = lambda ks: sum(k["v"] * k["c"] for k in ks)                  # noqa: E731
    v = judge("m.volume_change", w, "above", ["-1"], coin="BTC")
    assert D(v.value) == vol(cs[-n:]) / vol(cs[-2 * n:-n]) - 1


def test_the_relative_strength_over_24h_and_4h():
    d, f = closed("AVAX", "1d"), closed("AVAX", "4h")
    mine24, mine4 = d[-1]["c"] / d[-2]["c"] - 1, f[-1]["c"] / f[-2]["c"] - 1
    v = judge("m.relative_strength", "24h", "outperforms", [], comparators={"BTC": (mine24 - 1, D(9)), "ETH": (mine24 + 1, D(-9))})
    assert (v.state, v.value) == (ev.PASS, "BTC")
    v = judge("m.relative_strength", "4h", "outperforms", [], comparators_4h={"BTC": mine4, "ETH": mine4 + 1})
    assert (v.state, v.reason) == (ev.FAIL, "no 4h outperformance")
    assert judge("m.relative_strength", "4h", "outperforms", []).reason == "comparator candle not served"
    btc = judge("m.relative_strength", "4h", "outperforms", [], coin="BTC", comparators_4h={"BTC": D(-1), "ETH": D(-1)})
    assert btc.value == "ETH"                                           # BTC is compared with ETH only


def test_too_little_history_or_no_volume_is_undecidable():
    r = reading("AVAX")
    enough, short = {**r.candles, "1h": r.candles["1h"][-50:]}, {**r.candles, "1h": r.candles["1h"][-49:]}
    assert judge("m.change", "1h", "at_least", ["-1"], candles=enough).state == ev.PASS
    assert judge("m.change", "1h", "at_least", ["-1"], candles=short).reason == "1h history too short"
    empty = {**r.candles, "12h": [dict(k, v=D(0)) for k in r.candles["12h"]]}
    assert judge("m.volume_change", "12h", candles=empty).reason == "no volume in the window before"


def test_the_preview_reads_what_the_windows_need():
    d = momentum.version(4)
    crit = lambda e, w: {"element": e, "comparison": "above", "values": ["0"], "params": {"window": w}}   # noqa: E731
    doc = {**d, "selection": dict(d["selection"], criteria=[crit("m.change", "1h"), crit("m.volume_change", "12h"),
                                                            crit("m.volume", "7d"), crit("m.change", "30d")])}
    assert preview.candle_intervals(doc) == {"1h", "12h"}
    rs4 = {**d, "selection": dict(d["selection"], criteria=[{"element": "m.relative_strength", "comparison": "outperforms",
                                                             "values": [], "params": {"window": "4h"}}])}
    assert preview.needs_4h_comparators(rs4) and not preview.needs_4h_comparators(doc)


def test_the_preview_reads_btc_and_eth_4h_only_for_a_4h_relative_strength():
    asked = []

    def read(coin, interval, start, end, pacer=None):
        asked.append((coin, interval))
        return [_k(x) for x in F["raw"]["BTC" if coin == "BTC" else "AVAX"]["1d" if interval == "1d" else interval]]

    def contexts(pacer=None, sizes=False):
        return {"t_ms": READ, "ctx": {"AVAX": ("1", "1", "1", "0", "9")}, "sizes": {}}
    for flag in (False, True):
        asked.clear()
        rs, _, _ = preview.readings(["AVAX"], root=None, now_ms=READ, read=read, contexts=contexts, comparators_4h=flag)
        four = rs["AVAX"].comparators_4h
        assert (("BTC", "4h") in asked) is flag and (four is None) is (not flag)
    btc = closed("BTC", "4h")
    assert four["BTC"] == btc[-1]["c"] / btc[-2]["c"] - 1
