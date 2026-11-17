"""THE DIVERGENCE ON THE WEEKLY (Strategy Builder v3 mandate §8.5): ISO weeks from Monday
built from the Daily candles closed by the 4h close; two confirmed weekly highs, price
higher and RSI 14 lower, pass; the preview names both weeks, both prices and both RSI
values; the CVD reads Binance's 1w klines."""
from __future__ import annotations

from decimal import Decimal as D

from openinterests.market import binance
from openinterests.research.strategies import document as doc, evaluate as ev, preview, story

MON = 1767571200000                                    # Monday 5 Jan 2026 00:00 UTC
#: weekly closes: a strong rise to 150, a dip to 135, a slower rise to 151, a fall
CLOSES = ([100 + 2.5 * i for i in range(21)] + [146, 141, 137, 135] + [137, 139, 141, 143, 145, 147, 149, 151]
          + [147, 144, 142, 140, 139, 138])


def reading():
    out, prev = [], D(100)
    for i, c in enumerate(CLOSES):
        c = D(str(c))
        for d in range(7):
            px = prev + (c - prev) * D(d + 1) / 7
            out.append({"t": MON + (i * 7 + d) * ev.DAY, "o": px, "h": px + D("0.5"), "l": px - D("0.5"), "c": px, "v": D(1)})
        prev = c
    signal = out[-1]["t"] + ev.DAY - ev.H4
    return ev.Reading(coin="X", signal_candle_ms=signal, at_ms=signal + ev.H4, daily=out)


CRIT = {"element": "divergence", "comparison": "bearish", "values": [],
        "params": {"timeframe": "Weekly", "indicator": "rsi", "pivot": "2"}}


def test_two_weekly_highs_price_higher_rsi_lower_pass():
    errors = []
    doc._criterion(CRIT, "$", errors)
    assert errors == []
    r = reading()
    v = ev.judge(CRIT, r)
    assert (v.state, v.value) == (ev.PASS, "150.5 → 151.5 · RSI 100.0 → 78.6")
    cs, events, _alerts = ev.divergence_events(r, CRIT)
    assert len(cs) == len(CLOSES) and all((k["t"] - MON) % (7 * ev.DAY) == 0 for k in cs)    # Monday weeks
    (ta, _), (tb, _) = events[-1]["first"], events[-1]["second"]
    assert (ta, tb) == (MON + 20 * 7 * ev.DAY, MON + 32 * 7 * ev.DAY)                       # weeks 21 and 33


def test_the_preview_names_both_weeks_prices_and_rsi():
    t = story.tell(reading(), CRIT, reading().at_ms)
    assert t["state"] == "Alert"
    assert t["rows"][0] == ["Price pivot highs", "150.5 → 151.5",
                            "week of 25 May → week of 17 Aug · higher high · confirmed 7 Sep 02:00"]
    assert t["rows"][1] == ["RSI 14 at the pivots", "100.0 → 78.6", "lower high: diverges"]


def test_the_cvd_of_the_weekly_reads_binance_1w_klines():
    c = dict(CRIT, params=dict(CRIT["params"], indicator="cvd"))
    assert preview.cvd_intervals({"selection": {"criteria": [c]}}) == {"1w"} and binance.STEP["1w"] == 7 * ev.DAY
