"""WHAT A TRADER READS ON A PLAN — its recorded values, pure.

Vincent, 2026-10-01:

- THE LIST compares every plan on the same three indicators: Δ volume
  24 h (the contract's last 24 hours against the 24 before: Hyperliquid's
  rolling `dayNtlVlm` at the scan against its capture closest to t − 24 h),
  Δ OI 24 h (open interest at the scan against its capture closest to
  t − 24 h) and the RSI 14 of the last closed Daily candle. A capture
  missing reads « n/a »: never made up, never a filter. The strategy's open-
  interest FILTER stays its comparison with t − 72 h.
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
LEGEND = "Δ over 24 h · vol: last 24 h vs the 24 h before · RSI 14, daily close"
_OI = re.compile(r"^(\S+) vs (\S+) at ")
_CLEAN = re.compile(r"^body (\S+), upper wick (\S+)$")
_BREAKOUT = re.compile(r"^close (\S+) > 20-day high (\S+)$")
_TREND = re.compile(r"^close (\S+) > EMA 50 (\S+)$")
_BEATS = re.compile(r"^beats (\S+) by (\S+) over 24 h and (\S+) over 7 days$")


def _q(x: Decimal, step: str = "1") -> Decimal:
    return x.quantize(D(step), rounding=ROUND_HALF_UP)


def _pct(x: Decimal) -> str:
    """A fraction as a signed whole percentage: 0.124 → +12 %."""
    return f"{'+' if x >= 0 else '−'}{_q(abs(x) * 100)} %"


def _change(now, before) -> str:
    if now is None or before is None or D(str(before)) == 0:
        return NA
    return _pct(D(str(now)) / D(str(before)) - 1)


def _usd(x: Decimal) -> str:
    for size, unit in ((D("1e9"), "B"), (D("1e6"), "M"), (D("1e3"), "K")):
        if x >= size:
            return f"${_q(x / size, '0.1')}{unit}"
    return f"${_q(x)}"


# -- the list ------------------------------------------------------------------------

def deltas(candidate: dict) -> str:
    """One line, the same three indicators for every plan of a list, from the
    scan's record of the candidate."""
    rsi = candidate.get("daily", {}).get("rsi_14")
    return (f"Δvol {_change(candidate.get('day_notional'), candidate.get('day_notional_d1'))}"
            f" · ΔOI {_change(candidate.get('oi_now'), candidate.get('oi_d1'))}"
            f" · RSI {NA if rsi is None else _q(D(str(rsi)))}")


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


def criteria(fiche: dict) -> list:
    """« Group: values » for the four groups of the Screener's criteria."""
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
        f"funding {funding} %/h",
    ]
