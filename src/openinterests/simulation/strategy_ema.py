"""`driver-ema-v1` — EMA 20 / 50 on closed 1h candles, and nothing floating.

Pure. `MACHINE-V2.md` §2quater.3, driver table: one decision per hour at
`t + 3600 s + 60 s`, on closed candles only; EMA 20 and EMA 50 on closes,
`α = 2 / (n + 1)`, seeded by the SMA of the first `n` closes of a window of
200 CONTIGUOUS closed candles, recomputed at every decision from that window
— no state survives between two decisions.

    d_t = EMA20_t − EMA50_t
    d_{t−1} ≤ 0 and d_t > 0  → LONG
    d_{t−1} ≥ 0 and d_t < 0  → SHORT
    otherwise                → no action

A window that is not contiguous, or whose last candle is absent, gives NO
decision: the caller keeps positions and records the missing data. The
strategy claims no edge: it exists to exercise the experience.
"""
from __future__ import annotations

from decimal import Decimal

from openinterests.research.paper.model import EMA_FAST, EMA_SLOW, HOUR_S, LONG, SHORT, WINDOW

_Q = Decimal("0.000001")


def ema(closes: list, n: int) -> list:
    """EMA series aligned on `closes[n-1:]`, seeded by the SMA of the first n."""
    if len(closes) < n:
        raise ValueError(f"{len(closes)} closes for an EMA {n}")
    alpha = Decimal(2) / Decimal(n + 1)
    valeur = sum(closes[:n]) / Decimal(n)
    serie = [valeur]
    for close in closes[n:]:
        valeur = alpha * close + (1 - alpha) * valeur
        serie.append(valeur)
    return serie


def decide(candles: dict, decision_ts: int) -> dict:
    """The decision at `decision_ts` (a full hour): the window is the 200
    candles closing at or before it, i.e. opening from `decision_ts − 200 h`.

    Returns `{"status": "ok" | "missing", ...}`. Only CLOSED candles may be
    passed: a candle whose close is after the decision instant is refused.
    """
    if decision_ts % HOUR_S:
        raise ValueError(f"decision instant {decision_ts} is not a full hour")
    for ouverture in candles:
        if ouverture + HOUR_S > decision_ts:
            raise ValueError(f"candle opening at {ouverture} is not closed at "
                             f"{decision_ts} — refused")
    ouvertures = [decision_ts - HOUR_S * k for k in range(WINDOW, 0, -1)]
    absentes = [t for t in ouvertures if t not in candles]
    if absentes:
        pourquoi = ("last closed candle absent" if ouvertures[-1] in absentes
                    else f"window not contiguous ({len(absentes)} missing)")
        return {"status": "missing", "why": pourquoi, "missing": len(absentes)}
    closes = [candles[t][3] for t in ouvertures]
    rapide, lente = ema(closes, EMA_FAST), ema(closes, EMA_SLOW)
    d_t = rapide[-1] - lente[-1]
    d_prec = rapide[-2] - lente[-2]
    side = None
    if d_prec <= 0 < d_t:
        side = LONG
    elif d_prec >= 0 > d_t:
        side = SHORT
    return {"status": "ok", "side": side, "close": str(closes[-1]),
            "ema_fast": str(rapide[-1].quantize(_Q)),
            "ema_slow": str(lente[-1].quantize(_Q)),
            "d": str(d_t.quantize(_Q)), "d_prev": str(d_prec.quantize(_Q))}
