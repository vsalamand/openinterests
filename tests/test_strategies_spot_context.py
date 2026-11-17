"""THE SPOT CONTEXT AND THE SPOT CVD (Builder cadrage 42, § 7, lot C; Vincent 2026-11-01: spot replaces USDⓈ-M in a new
version's divergence, as R3): two Context criteria read on Binance spot's closed 1h klines — Spot volume change (the
window's quote volume against the window before) and Spot CVD (Σ taker buy − taker sell, in dollars) —, the pair from the
versioned spot list, never a live search; a divergence added now reads its CVD on Binance spot, one saved before keeps
Binance USDⓈ-M. Unknown is never a pass: a missing hour, an unread source, a contract without a pair."""
from __future__ import annotations

from decimal import Decimal as D

import pytest

from openinterests.market import binance
from openinterests.research.strategies import catalogue
from openinterests.research.strategies import divergence as dv
from openinterests.research.strategies import document as doc
from openinterests.research.strategies import evaluate as ev
from openinterests.research.strategies import momentum, preview

H = 3_600_000
T = 1_792_195_200_000 + 11 * H                            # 2026-10-17 11:00 UTC, a 1h close


def kline(t, vol_base, taker_base, quote, taker_quote):
    """Binance's twelve fields: 5 volume, 7 quote volume, 9 taker buy base, 10 taker buy quote."""
    return [t, "1", "1", "1", "1", str(vol_base), t + H - 1, str(quote), 10, str(taker_base), str(taker_quote), "0"]


def test_the_spot_rows_are_binance_spot_s_closed_klines_its_pair_from_the_list():
    asked = []

    def get(url):
        asked.append(url)
        return [kline(T - 2 * H, 10, 6, 1000, 700), kline(T - H, 10, 4, 1000, 300), kline(T, 10, 5, 1000, 500)]
    rows = binance.spot_rows("BTC", "1h", T - 2 * H, T, get=get)
    assert asked[0].startswith("https://api.binance.com/api/v3/klines?symbol=BTCUSDT&interval=1h")
    #: the candle opened at T is not closed by T: left out; delta = 2 × taker − volume, in base and in dollars
    assert rows == {T - 2 * H: (D(2), D(1000), D(400)), T - H: (D(-2), D(1000), D(-400))}
    with pytest.raises(binance.Unavailable, match="no Binance spot pair"):
        binance.spot_rows("xyz:NFLX", "1h", T - 2 * H, T, get=get)


def reading(rows) -> ev.Reading:
    return ev.Reading(coin="BTC", signal_candle_ms=T - 4 * H, at_ms=T, closed_at_ms=T, daily=[], four_hours=[],
                      spot={"1h": rows})


def crit(element, comparison, values, window):
    return {"element": element, "comparison": comparison, "values": values, "params": {"window": window}}


def hours(n, quote=lambda i: D(1000), delta=lambda i: D(10)):
    return {T - (n - i) * H: (D(0), quote(i), delta(i)) for i in range(n)}


def test_spot_cvd_sums_the_window_s_net_taker_flow_in_dollars_net_buying_or_selling():
    rows = hours(24, delta=lambda i: D(-5) if i < 12 else D(15))      # 12 × −5 + 12 × 15 = +120
    state, value, at, why = ev._spot(reading(rows), crit("m.spot_cvd", "above", ["0"], "24h"), "24h")
    assert (state, D(value), at) == (ev.PASS, D(120), T)
    assert ev._spot(reading(rows), crit("m.spot_cvd", "below", ["0"], "24h"), "24h")[0] == ev.FAIL
    #: only the last 4 hours on a 4h window: 4 × 15
    assert D(ev._spot(reading(rows), crit("m.spot_cvd", "above", ["0"], "4h"), "4h")[1]) == D(60)


def test_spot_volume_change_is_the_window_against_the_window_before():
    rows = hours(48, quote=lambda i: D(1000) if i < 24 else D(1500))
    state, value, _at, _why = ev._spot(reading(rows), crit("m.spot_volume_change", "above", ["0.5"], "24h"), "24h")
    assert D(value) == D("0.5") and state == ev.FAIL                   # « above 50 % »: exactly 50 % is not above
    assert ev._spot(reading(rows), crit("m.spot_volume_change", "above", ["0.4"], "24h"), "24h")[0] == ev.PASS


def test_unknown_is_never_a_pass_a_missing_hour_or_an_unread_source():
    rows = hours(24)
    del rows[T - 5 * H]
    state, _v, _at, why = ev._spot(reading(rows), crit("m.spot_cvd", "above", ["0"], "24h"), "24h")
    assert state == ev.UNDECIDABLE and why.startswith("Binance spot BTCUSDT kline missing")
    state, _v, _at, why = ev._spot(reading("no Binance spot pair"), crit("m.spot_cvd", "above", ["0"], "24h"), "24h")
    assert (state, why) == (ev.UNDECIDABLE, "no Binance spot pair")


def test_the_spot_criteria_are_offered_in_the_context_with_their_presets():
    ms = {x["id"]: x for f in catalogue.payload()["families"] for x in f["metrics"]}
    assert {"m.spot_cvd", "m.spot_volume_change"} <= set(ms)
    assert [p["label"] for p in ms["m.spot_cvd"]["presets"]] == ["net buying", "net selling"]
    v = momentum.version(4)
    with_spot = dict(v, selection=dict(v["selection"], criteria=v["selection"]["criteria"] + [
        crit("m.spot_cvd", "above", ["0"], "24h"), crit("m.spot_volume_change", "above", ["0.5"], "24h")]))
    assert doc.validate(with_spot) == []
    assert preview.spot_intervals(with_spot) == {"1h"}


def _div(**params) -> dict:
    return {"element": "divergence", "params": dict({"timeframe": "4h", "indicator": "cvd", "pivot": "2"}, **params),
            "comparison": "bullish", "values": []}


def test_a_divergence_added_now_reads_its_cvd_on_binance_spot_one_saved_before_on_usdm(monkeypatch):
    m = next(x for f in catalogue.payload()["families"] for x in f["metrics"] if x["id"] == "divergence")
    assert m["defaults"]["params"]["cvd"] == "spot"
    v = momentum.version(4)
    saved, new = (dict(v, selection=dict(v["selection"], criteria=v["selection"]["criteria"] + [c]))
                  for c in (_div(), _div(cvd="spot")))
    assert doc.validate(saved) == [] and doc.validate(new) == []
    assert (preview.cvd_intervals(saved), preview.spot_intervals(saved)) == ({"4h"}, set())
    assert (preview.cvd_intervals(new), preview.spot_intervals(new)) == (set(), {"4h"})
    seen = []
    monkeypatch.setattr(dv, "divergences", lambda cs, **kw: seen.append(kw.get("deltas")) or [])
    r = ev.Reading(coin="BTC", signal_candle_ms=T - 4 * H, at_ms=T, closed_at_ms=T, daily=[], four_hours=[],
                   deltas={"4h": {1: D(7)}}, spot={"4h": {1: (D(3), D(9), D(4))}})
    ev.divergence_events(r, _div())
    ev.divergence_events(r, _div(cvd="spot"))
    assert seen == [{1: D(7)}, {1: D(3)}]
    assert ev.describe({"first": (0, D(1)), "second": (0, D(2)), "cvd": (D(3), ev.PASS, None)}, "BTC", "cvd", True) \
        == "1 → 2 · Binance spot BTCUSDT +3"


def test_the_trade_page_says_the_spot_cvd_signed_and_its_source():
    """Maquette j3: « Spot CVD · 24h net buying » in the conditions, its value « +$1.2M · Binance spot »."""
    from openinterests.research.strategies import trade_top
    assert trade_top._value({"element": "m.spot_cvd"}, "1200000", short=False) == "+$1.2M · Binance spot"
    assert trade_top._value({"element": "m.spot_cvd"}, "-35000", short=False) == "−$35.0K · Binance spot"
    assert trade_top.SHORT["m.spot_cvd"] == "Spot CVD"
