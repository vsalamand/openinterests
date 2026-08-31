"""H1, H2 and the C0 witness — signal generation (V5.2 partie 6).

All features are causal: levels use the PRIOR window (engine.donchian /
sma_close exclude the current bar), the daily regime and ret_30d use the
last CLOSED 1d bar strictly before the 4h signal bar's open. Long-horizon
features come from the 1d series (full listing depth), never from the 4h
window (retention artifact) — V5.2 §6/F.2.
"""
from __future__ import annotations

from .engine import atr, donchian, sma_close

DAY = 86400

#: frozen parameters — annexe B-1. Never tuned (invariant 12).
H1 = dict(d_in=55, d_out=20, stop_mult=2.5, expiry=60)
H2 = dict(z=3.0, lookback=6, exit_len=20, stop_mult=2.0, expiry=12)
SMA_REGIME = 50


def daily_context(daily_rows: list, t: int) -> "dict | None":
    """{regime_up, ret_30d} from 1d bars CLOSED strictly before t."""
    closed = [r for r in daily_rows if r["t"] + DAY <= t]
    if len(closed) < SMA_REGIME + 1:
        return None
    sma = sum(r["c"] for r in closed[-SMA_REGIME:]) / SMA_REGIME
    last = closed[-1]["c"]
    if len(closed) < 31 or closed[-31]["c"] <= 0:
        return None
    return {"regime_up": last > sma, "ret_30d": last / closed[-31]["c"] - 1.0}


def h1_signal(cs: list, i: int, ctx: dict) -> int:
    """+1/-1/0 at bar i close: Donchian-55 breakout confirmed by ret_30d."""
    if i < H1["d_in"] or ctx is None:
        return 0
    if cs[i]["c"] > donchian(cs, i, H1["d_in"], hi=True) and ctx["ret_30d"] > 0:
        return 1
    if cs[i]["c"] < donchian(cs, i, H1["d_in"], hi=False) and ctx["ret_30d"] < 0:
        return -1
    return 0


def h2_signal(cs: list, i: int, ctx: dict) -> int:
    """Reversal: |ret_6| > 3*ATR against the daily regime's direction."""
    lb = H2["lookback"]
    if i < lb + 14 or ctx is None:
        return 0
    a = atr(cs, i)
    if a <= 0 or cs[i - lb]["c"] <= 0:
        return 0
    move = cs[i]["c"] - cs[i - lb]["c"]
    if move < -H2["z"] * a and ctx["regime_up"]:
        return 1
    if move > H2["z"] * a and not ctx["regime_up"]:
        return -1
    return 0


def c0_signal(ctx: "dict | None") -> int:
    """The witness: long while the coin's own daily regime is up."""
    return 1 if (ctx is not None and ctx["regime_up"]) else 0
