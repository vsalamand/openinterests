"""THE DIVERGENCE CRITERION'S ARITHMETIC (mandate §7): price against RSI 14 and against a
cumulative volume delta, on two consecutive confirmed pivots of the same type, judged on
closed candles only; then the life of the alert it would raise — shown in the preview,
never sent.

- Pivots: a fractal strictly beyond `n` candles on each side, confirmed `n` candles
  after the extreme (the `pivot4h._pivots` rule, for any `n`).
- A bearish divergence is a higher high on price with a lower high on the indicator;
  a bullish one, a lower low on price with a higher low on the indicator; the two
  pivots are consecutive of their type and at most `k` candles apart.
- RSI 14 is the series of `indicators.rsi_last` (same arithmetic, equal on the last
  value). The CVD verdict uses only the net taker delta between the two pivot candles;
  a candle missing from the delta source makes the CVD undecidable, said by its time.
- Combination: rsi · cvd · both · either, three states each (undecidable never passes).
- An alert's identity is (contract, timeframe, side, second pivot); one live alert per
  (contract, timeframe, side), until a close beyond its second pivot or `life` candles;
  a new divergence on the same side extends it.
"""
from __future__ import annotations

from decimal import Decimal

from openinterests.market import binance

D = Decimal
PASS, FAIL, UNDECIDABLE = "pass", "fail", "undecidable"
COMBINATIONS = ("rsi", "cvd", "both", "either")
SIDE = {"H": "bearish", "L": "bullish"}


def rsi_series(closes: list, n: int = 14) -> list:
    """RSI n, Wilder, at every close (None until n moves are known): `indicators.rsi_last`'s
    arithmetic, value by value."""
    moves = [b - a for a, b in zip(closes, closes[1:])]
    out = [None] * min(len(closes), n)
    if len(moves) < n:
        return out
    gain = sum((max(m, D(0)) for m in moves[:n]), D(0)) / n
    loss = sum((max(-m, D(0)) for m in moves[:n]), D(0)) / n

    def value():
        return D(100) if loss == 0 else D(100) - D(100) / (1 + gain / loss)
    out.append(value())
    for m in moves[n:]:
        gain = (gain * (n - 1) + max(m, D(0))) / n
        loss = (loss * (n - 1) + max(-m, D(0))) / n
        out.append(value())
    return out


def pivots(candles: list, n: int = 2) -> list:
    """Confirmed pivots (index, price, 'H' | 'L') of closed candles: strictly beyond the
    `n` candles on each side, so confirmed by the n-th candle after the extreme."""
    out = []
    for p in range(n, len(candles) - n):
        around = candles[p - n:p] + candles[p + 1:p + n + 1]
        if all(candles[p]["h"] > k["h"] for k in around):
            out.append((p, candles[p]["h"], "H"))
        if all(candles[p]["l"] < k["l"] for k in around):
            out.append((p, candles[p]["l"], "L"))
    return out


def _combine(states: list, how: str) -> str:
    if how == "either":
        return PASS if PASS in states else UNDECIDABLE if UNDECIDABLE in states else FAIL
    return FAIL if FAIL in states else UNDECIDABLE if UNDECIDABLE in states else PASS


def divergences(candles: list, *, deltas: "dict | None" = None, combine: str = "rsi", n: int = 2,
                k: "int | None" = 60) -> list:
    """Every pair of consecutive confirmed pivots of one type, at most `k` candles apart (`None`: however far — a new
    version's, Builder cadrage 42 § 3, R3: the 60 is TradingView's preset, not a convention),
    whose price made a new extreme, judged on RSI and on the CVD (`deltas`: {candle open
    ms: net taker delta}, None when the contract has no source)."""
    rsi = rsi_series([c["c"] for c in candles])
    step = candles[1]["t"] - candles[0]["t"] if len(candles) > 1 else 0
    out = []
    for kind in ("H", "L"):
        piv = [p for p in pivots(candles, n) if p[2] == kind]
        for (a, pa, _), (b, pb, _) in zip(piv, piv[1:]):
            if (k is not None and b - a > k) or not (pb > pa if kind == "H" else pb < pa):
                continue
            sign = -1 if kind == "H" else 1             # the indicator must move against price
            ra, rb = rsi[a], rsi[b]
            r_state = UNDECIDABLE if ra is None or rb is None else PASS if (rb - ra) * sign > 0 else FAIL
            ev = {"side": SIDE[kind], "first": (candles[a]["t"], pa), "second": (candles[b]["t"], pb), "index": b,
                  "confirmed_ms": candles[b + n]["t"] + step, "rsi": (ra, rb, r_state)}
            if deltas is None:
                ev["cvd"] = (None, UNDECIDABLE, f"no {binance.NAME} equivalent")
            else:
                missing = [c["t"] for c in candles[a + 1:b + 1] if c["t"] not in deltas]
                if missing:
                    ev["cvd"] = (None, UNDECIDABLE, missing[0])
                else:
                    net = sum((deltas[c["t"]] for c in candles[a + 1:b + 1]), D(0))
                    ev["cvd"] = (net, PASS if net * sign > 0 else FAIL, None)
            used = {"rsi": [r_state], "cvd": [ev["cvd"][1]]}.get(combine, [r_state, ev["cvd"][1]])
            ev["state"] = _combine(used, combine)
            out.append(ev)
    return sorted(out, key=lambda e: (e["confirmed_ms"], e["side"]))


#: THE MARKET DATA COLUMN'S RSI TILE (framing 88, §9, lot 2; Vincent, 2026-12-07 15:00: « un RSI se lit en divergence et
#: valeur »): a regular divergence on the last two confirmed pivots of a type, each confirmed by 5 candles on both sides
TILE_PIVOT = 5
#: AND ITS RANGE, TRADINGVIEW'S « RSI Divergence Indicator » (`rangeLower` 5, `rangeUpper` 60): the two pivots 5 to 60
#: candles apart, the newer one confirmed within the last 60 — an older divergence is no longer said (review of 3de5a9d7)
TILE_RANGE = (5, 60)


#: THE CANDLES THE ONE DETECTION READS (epic-pre-order-review, technical design 2.9.0, AD-123): Wilder's RSI depends on
#: where its series starts, so every caller reads the last 200 closed candles it holds (all of them when fewer) and two
#: callers holding 200 or more agree at one close, as Mary's measure read them (`rsi_divergence_rates.py`)
RSI_CANDLES = 200


def _point(cs: list, i: int, price, rsi) -> dict:
    return {"t": int(cs[i]["t"]), "price": price, "rsi": rsi}


def standing(candles: list, n: int = TILE_PIVOT, span: tuple = TILE_RANGE) -> "dict | None":
    """THE ONE RSI DIVERGENCE DETECTION (AD-123, PO-REQ-114, PO-REQ-119), on the last `RSI_CANDLES` closed candles given:
    the regular divergence of the LAST TWO confirmed pivots of each type — a lower low on price with a higher low on
    RSI 14 (bullish), a higher high with a lower high (bearish) —, the more recently confirmed when both hold, within
    `span` (`TILE_RANGE`); a divergence of older pivots, superseded by a newer pivot of its type or confirmed more than
    `span[1]` candles ago, is not said.

    THE END RULE: it has ended from the first close after its second pivot beyond that pivot's price (above a high,
    below a low); an ended divergence says nothing, and never hands the word to the other type's older one (Mary's rule
    as measured). THE HIDDEN DIVERGENCE of the same pivots, recorded only: a higher low with a lower RSI low (bullish),
    a lower high with a higher RSI high (bearish), the more recently confirmed.

    `{side: bullish|bearish|None, first: {t, price, rsi}, second: {t, price, rsi, index}, ended, ended_t, hidden:
    {side, first, second} | None, candles}` (`index` in the candles read); None when neither divergence holds."""
    cs = candles[-RSI_CANDLES:]
    if len(cs) < 2 * n + 2:
        return None
    rsi = rsi_series([c["c"] for c in cs])
    found = pivots(cs, n)
    regular, hidden = [], []
    for kind in ("H", "L"):
        piv = [p for p in found if p[2] == kind]
        if len(piv) < 2:
            continue
        (a, pa, _), (b, pb, _) = piv[-2], piv[-1]
        if not span[0] <= b - a <= span[1] or len(cs) - 1 - b > span[1]:
            continue
        ra, rb = rsi[a], rsi[b]
        if ra is None or rb is None:
            continue
        first, second = _point(cs, a, pa, ra), dict(_point(cs, b, pb, rb), index=b)
        if kind == "H" and pb > pa and rb < ra:
            regular.append((b, "bearish", first, second))
        if kind == "L" and pb < pa and rb > ra:
            regular.append((b, "bullish", first, second))
        if kind == "H" and pb < pa and rb > ra:
            hidden.append((b, "bearish", first, second))
        if kind == "L" and pb > pa and rb < ra:
            hidden.append((b, "bullish", first, second))
    if not regular and not hidden:
        return None
    out = {"side": None, "first": None, "second": None, "ended": False, "ended_t": None, "hidden": None,
           "candles": len(cs)}
    if hidden:
        _b, side, first, second = max(hidden, key=lambda x: (x[0], x[1]))
        out["hidden"] = {"side": side, "first": first, "second": second}
    if regular:
        b, side, first, second = max(regular, key=lambda x: (x[0], x[1]))
        level = second["price"]
        beyond = next((k for k in cs[b + 1:] if (k["c"] > level if side == "bearish" else k["c"] < level)), None)
        out.update(side=side, first=first, second=second, ended=beyond is not None,
                   ended_t=None if beyond is None else int(beyond["t"]))
    return out


def last_regular(candles: list, n: int = TILE_PIVOT, span: tuple = TILE_RANGE) -> "str | None":
    """« bullish », « bearish » or None: the side of the one detection (`standing`) while it has not ended — the facts
    pass's `rsi_div`, the alerts' « Bullish RSI div 1h »."""
    got = standing(candles, n, span)
    return None if got is None or got["ended"] else got["side"]


def alerts(candles: list, events: list, *, n: int = 2, life: int = 12) -> list:
    """The alerts the passing divergences would raise, side by side: when each fired, the
    divergences that extended it, and how it ended (a close beyond its second pivot, or
    `life` candles after its last divergence) — or that it is live at the last close."""
    out = []
    for side in ("bearish", "bullish"):
        live = None
        fired = [e for e in events if e["side"] == side and e["state"] == PASS]
        by_confirmation = {e["index"] + n: e for e in fired}
        for i, c in enumerate(candles):
            if live is not None and i > live["last"]:
                beyond = c["c"] > live["level"] if side == "bearish" else c["c"] < live["level"]
                if beyond or i - live["last"] >= life:
                    live["ended_ms"] = c["t"] + (candles[1]["t"] - candles[0]["t"])
                    live["end"] = "a close beyond the second pivot" if beyond else f"{life} candles"
                    live = None
            e = by_confirmation.get(i)
            if e is None:
                continue
            if live is None:
                live = {"side": side, "identity": e["second"], "fired_ms": e["confirmed_ms"], "extended": [],
                        "ended_ms": None, "end": None, "level": e["second"][1], "last": i}
                out.append(live)
            else:
                live["extended"].append(e["confirmed_ms"])
                live["level"], live["last"] = e["second"][1], i
    for a in out:
        del a["last"]
    return sorted(out, key=lambda a: a["fired_ms"])
