"""WHAT A TRADER READS ON A PLAN — its recorded values, pure.

Vincent, 2026-10-01:

- THE LIST compares every plan on the same three indicators: the breakout
  candle's volume over the average of the 20 previous Daily candles (the
  scan's estimate), the outperformance over seven days in points against
  the comparator the score retained (BTC or ETH), and Δ OI 24 h (open
  interest at the scan against its capture closest to t − 24 h). A value
  missing reads « n/a »: never made up, never a filter. The strategy's
  open-interest FILTER stays its comparison with t − 72 h.
- THE CARD states every criterion of the Screener's Criteria section, with
  the plan's real values, in four groups: Market, Breakout, Trend,
  Perpetual.

Nothing here reads a file or the network, nor computes a forecast.
"""
from __future__ import annotations

import re
from decimal import ROUND_HALF_UP, Decimal

D = Decimal
NA = "n/a"
#: THE LIST'S LEGEND, said once under its lines.
LEGEND = ("breakout vol: breakout candle vs 20-day average · pts/7d: 7-day "
          "outperformance · ΔOI: open interest vs 24 h ago")
_OI = re.compile(r"^(\S+) vs (\S+) at ")
_CLEAN = re.compile(r"^body (\S+), upper wick (\S+)$")
_BREAKOUT = re.compile(r"^close (\S+) > 20-day high (\S+)$")
_TREND = re.compile(r"^close (\S+) > EMA 50 (\S+)$")
_BEATS = re.compile(r"^beats (\S+) by (\S+) over 24 h and (\S+) over 7 days$")
#: RULES v3: the list's three indicators and the card's groups.
_STRUCTURE = re.compile(r"^pivot high (\S+) then higher low (\S+) > (\S+), close (\S+) between$")
_BEATS_7D = re.compile(r"^beats (\S+) by (\S+) over 7 days$")


def _q(x: Decimal, step: str = "1") -> Decimal:
    return x.quantize(D(step), rounding=ROUND_HALF_UP)


def _sig(text, n: int = 5) -> str:
    """A level read to `n` significant digits: 0.0842087986… → 0.084209."""
    x = D(str(text))
    if not x:
        return "0"
    return format(x.quantize(D(1).scaleb(x.adjusted() - n + 1), rounding=ROUND_HALF_UP)
                  .normalize(), "f")


def _pct(x: Decimal) -> str:
    """A fraction as a signed whole percentage: 0.124 → +12 %."""
    return f"{'+' if x >= 0 else '−'}{_q(abs(x) * 100)}%"


def _change(now, before) -> str:
    if now is None or before is None or D(str(before)) == 0:
        return NA
    return _pct(D(str(now)) / D(str(before)) - 1)


def _usd(x: Decimal) -> str:
    #: THE UNIT CHOSEN ON THE ROUNDED VALUE (framing 61, Vincent's small items): never « $1000.0K »
    units = ((D("1e9"), "B"), (D("1e6"), "M"), (D("1e3"), "K"))
    for i, (size, unit) in enumerate(units):
        if x >= size:
            q = _q(x / size, "0.1")
            if q >= 1000 and i:
                size, unit = units[i - 1]
                q = _q(x / size, "0.1")
            return f"${q}{unit}"
    q = _q(x)
    return f"${_q(x / D('1e3'), '0.1')}K" if q >= 1000 else f"${q}"


# -- the list ------------------------------------------------------------------------

def _pts(gap) -> str:
    """A gap in fractions as signed percentage points: 0.19 → +19 pts."""
    g = D(str(gap))
    return f"{'+' if g >= 0 else '−'}{_q(abs(g) * 100)} pts"


def deltas(candidate: dict, fiche: "dict | None" = None) -> str:
    """One line, the same three indicators for every plan of a list, from the
    scan's record of the candidate (rules v2), or of the structure (v3)."""
    if "facts" in candidate:
        return deltas_v3(candidate, fiche)
    score = candidate.get("score") or {}
    estimate = (score.get("relative_volume_estimate") or {}).get("value")
    gaps = candidate.get("outperformance")
    return (f"breakout vol {NA if estimate is None else str(_q(D(str(estimate)), '0.1')) + '×'}"
            f" · vs {score.get('comparator') or NA} "
            f"{NA if not gaps else _pts(gaps[1]) + '/7d'}"
            f" · ΔOI 24h {_change(candidate.get('oi_now'), candidate.get('oi_d1'))}")


def deltas_v3(c: dict, fiche: "dict | None" = None) -> str:
    """Rules v3, one line per plan (Vincent, 2026-10-03): the RR, then three of
    the strategy's own indicators — the 7-day outperformance against its
    comparator, the trend's strength (ADX) and the open interest over 72 h,
    the filter's own window. Stable: the plan's RR (`targets.plan_rr`), the
    indicators as the plan read them."""
    from . import targets
    if not fiche or not fiche.get("target"):
        return f"ΔOI {_change(c.get('oi_now'), c.get('oi_d1'))}"
    rr = targets.plan_rr(fiche)["rr"]
    name, gap = _BEATS_7D.match(_filter(fiche, "relative strength")).groups()
    gap = D(gap)
    oi_now, oi_before = (D(x) for x in _OI.match(_filter(fiche, "open interest")).groups())
    return (f"RR {rr} · vs {name} {'+' if gap >= 0 else '−'}{_q(abs(gap) * 100, '0.1')} pts"
            f" · ADX {_q(D(_filter(fiche, 'ADX')))} · OI 72h {_pct(oi_now / oi_before - 1)}")


# -- the card ------------------------------------------------------------------------

def _filter(fiche: dict, name: str) -> str:
    return next(f["value"] for f in fiche["filters"] if f["name"] == name)


def _beats(fiche: dict) -> str:
    m = _BEATS.match(_filter(fiche, "relative strength"))
    if not m:
        return _filter(fiche, "relative strength")
    name, g24, g7 = m.group(1), D(m.group(2)), D(m.group(3))
    return (f"beats {name} by {'+' if g24 >= 0 else '−'}{_q(abs(g24) * 100, '0.1')} pts 24 h, "
            f"{'+' if g7 >= 0 else '−'}{_q(abs(g7) * 100, '0.1')} pts 7 d")


def criteria_v3(fiche: dict) -> list:
    """Rules v3: Structure (4h), Context (Daily), Market, Perpetual."""
    b, c, a, close = _STRUCTURE.match(_filter(fiche, "structure")).groups()
    _, ema = _TREND.match(_filter(fiche, "trend")).groups()
    name, gap = _BEATS_7D.match(_filter(fiche, "relative strength")).groups()
    oi_now, oi_before = (D(x) for x in _OI.match(_filter(fiche, "open interest")).groups())
    gap = D(gap)
    return [
        f"Structure (4h): pivot high {b} · higher low {c} above the leg's low {a} · "
        f"last close {close}, under the entry",
        f"Context (Daily): close > EMA 50 ({_sig(ema)}) · RSI {_q(D(_filter(fiche, 'RSI')))} · "
        f"ADX {_q(D(_filter(fiche, 'ADX')))} · beats {name} by "
        f"{'+' if gap >= 0 else '−'}{_q(abs(gap) * 100, '0.1')} pts 7 d",
        f"Market: vol 24 h {_usd(D(_filter(fiche, '24 h volume')))} · "
        f"price 24 h {_pct(D(_filter(fiche, '24 h change')))} · "
        f"7 d {_pct(D(_filter(fiche, '7-day change')))}",
        f"Perpetual: OI 72 h {_pct(oi_now / oi_before - 1)} (filter: rising) · "
        f"funding {_q(D(_filter(fiche, 'funding')) * 100, '0.001')}%/h",
    ]


def criteria(fiche: dict) -> list:
    """« Group: values » for the four groups of the Screener's criteria."""
    if fiche.get("signal") is not None:
        return criteria_v3(fiche)
    close, high = _BREAKOUT.match(_filter(fiche, "breakout")).groups()
    body, wick = _CLEAN.match(_filter(fiche, "cleanliness")).groups()
    _, ema = _TREND.match(_filter(fiche, "trend")).groups()
    oi_now, oi_before = (D(x) for x in _OI.match(_filter(fiche, "open interest")).groups())
    volume = _q(D(fiche["score"]["relative_volume_estimate"]["value"]), "0.1")
    funding = _q(D(_filter(fiche, "funding")) * 100, "0.001")
    return [
        f"Market: vol 24 h {_usd(D(_filter(fiche, '24 h volume')))} · "
        f"price 24 h {_pct(D(_filter(fiche, '24 h change')))} · "
        f"7 d {_pct(D(_filter(fiche, '7-day change')))}",
        f"Breakout: close {close} > 20-day high {high} · volume {volume}× · "
        f"body {_pct(D(body)).lstrip('+')} · upper wick {_pct(D(wick)).lstrip('+')}",
        f"Trend: close > EMA 50 ({ema}) · RSI {_q(D(_filter(fiche, 'RSI')))} · "
        f"ADX {_q(D(_filter(fiche, 'ADX')))} · {_beats(fiche)}",
        f"Perpetual: OI 72 h {_pct(oi_now / oi_before - 1)} (filter: rising) · "
        f"funding {funding}%/h",
    ]
