"""DAILY INDICATORS OF MOMENTUM BREAKOUT SWING — pure, in Decimal.

Mandate §1 (the filters) and §3bis (the data contract). Candles are
dicts `{t, o, h, l, c, v}` of CLOSED Daily candles, oldest first,
contiguous; the last one is the candle a scan examines.

CONVENTIONS, fixed here so that a value is reproducible:
- changes are close to close: over 1 candle (24 h) and 7 candles (seven
  days), as fractions (0.1 = +10 %);
- the 20-day high is the highest high of the 20 candles BEFORE the last;
- cleanliness: body |c − o| and upper wick h − max(o, c), over the range
  h − l; a candle without range has none;
- EMA: α = 2 / (n + 1), seeded by the SMA of the first n closes (the
  pilot's `ema`, reused);
- RSI, ADX and ATR: Wilder, each seeded by the simple mean of its first period;
- Volatility 14 (Portfolio mandate §1.6, §1.8): ATR 14 over the last close, in
  percent — the one measure the order size and the Markets facts share;
- all computed over the last `WINDOW` candles, so a value does not depend
  on how much older history Hyperliquid happens to serve;
- relative strength: the gap, in fraction points, between the instrument's
  change and its comparator's, over 24 h and seven days; BTC and ETH are
  the comparators, BTC is compared with ETH only and ETH with BTC only.

Too short a history raises `TooShort`: a value is never guessed (Volatility 14
answers None instead: an unknown the order size and Markets both read as such).
"""
from __future__ import annotations

from decimal import Decimal

from openinterests.simulation.strategy_ema import ema

#: Candles read and computed on; at least MIN_CANDLES (the 50 EMA).
WINDOW = 300
#: AN EMA'S DEPTH (Builder cadrage 42, § 3, R4 ratified by Vincent 2026-11-01): an EMA is computed on the whole history
#: read, as StockCharts does (« at least 250 periods » before the value); a unit on which a strategy reads an EMA is
#: read this many candles deep — an EMA 200's seed then weighs (199/201)^800 ≈ 0.03 %, against ≈ 37 % on 300 candles
EMA_HISTORY = 1000
MIN_CANDLES = 50
HUNDRED = Decimal(100)


class TooShort(Exception):
    """Not enough closed candles for this value."""


def _need(candles, n: int, what: str) -> None:
    if len(candles) < n:
        raise TooShort(f"{what}: {len(candles)} candles, {n} needed")


def change(candles: list, back: int) -> Decimal:
    _need(candles, back + 1, f"change over {back}")
    return candles[-1]["c"] / candles[-1 - back]["c"] - 1


def high_before(candles: list, n: int = 20) -> Decimal:
    _need(candles, n + 1, f"{n}-day high")
    return max(k["h"] for k in candles[-1 - n:-1])


def breakout(candles: list) -> bool:
    return candles[-1]["c"] > high_before(candles, 20)


def cleanliness(k: dict) -> "tuple | None":
    """(body, upper wick) as fractions of the range, or None without range."""
    rng = k["h"] - k["l"]
    if rng <= 0:
        return None
    return abs(k["c"] - k["o"]) / rng, (k["h"] - max(k["o"], k["c"])) / rng


def ema_last(candles: list, n: int) -> Decimal:
    _need(candles, n, f"EMA {n}")
    return ema([k["c"] for k in candles], n)[-1]


def rsi_last(candles: list, n: int = 14) -> Decimal:
    _need(candles, n + 1, f"RSI {n}")
    closes = [k["c"] for k in candles]
    moves = [b - a for a, b in zip(closes, closes[1:])]
    #: THE AVERAGES START FROM A DECIMAL ZERO (Vincent, 2026-10-08): fourteen moves one way
    #: left an int 0 divided into a float, and the next move against it raised TypeError
    gain = sum((max(m, 0) for m in moves[:n]), Decimal(0)) / n
    loss = sum((max(-m, 0) for m in moves[:n]), Decimal(0)) / n
    for m in moves[n:]:
        gain = (gain * (n - 1) + max(m, 0)) / n
        loss = (loss * (n - 1) + max(-m, 0)) / n
    if loss == 0:
        return HUNDRED
    return HUNDRED - HUNDRED / (1 + gain / loss)


def true_range(prev: dict, k: dict) -> Decimal:
    """THE TRUE RANGE of candle `k` after `prev`: max(h − l, |h − prev c|, |l − prev c|) — the one the ATR and the ADX
    compute with, and the shared measures read (lot C1, openinterests-reviews 77/v2/18)."""
    return max(k["h"] - k["l"], abs(k["h"] - prev["c"]), abs(k["l"] - prev["c"]))


def adx_last(candles: list, n: int = 14) -> Decimal:
    return dmi_last(candles, n)[0]


def dmi_last(candles: list, n: int = 14) -> tuple:
    """WILDER'S DIRECTIONAL MOVEMENT at the last candle: `(ADX, +DI, −DI)` — the ADX says the strength, +DI against −DI
    the direction (framing 61, « Règles de lecture tranchées »); one computation, `adx_last`'s."""
    _need(candles, 2 * n + 1, f"ADX {n}")
    tr, plus, minus = [], [], []
    for prev, k in zip(candles, candles[1:]):
        tr.append(true_range(prev, k))
        up, down = k["h"] - prev["h"], prev["l"] - k["l"]
        plus.append(up if up > down and up > 0 else Decimal(0))
        minus.append(down if down > up and down > 0 else Decimal(0))
    s_tr, s_plus, s_minus = sum(tr[:n]), sum(plus[:n]), sum(minus[:n])
    dxs = []
    for i in range(n - 1, len(tr)):
        if i >= n:
            s_tr = s_tr - s_tr / n + tr[i]
            s_plus = s_plus - s_plus / n + plus[i]
            s_minus = s_minus - s_minus / n + minus[i]
        di_p = HUNDRED * s_plus / s_tr if s_tr else Decimal(0)
        di_m = HUNDRED * s_minus / s_tr if s_tr else Decimal(0)
        total = di_p + di_m
        dxs.append(HUNDRED * abs(di_p - di_m) / total if total else Decimal(0))
    adx = sum(dxs[:n]) / n
    for dx in dxs[n:]:
        adx = (adx * (n - 1) + dx) / n
    return adx, di_p, di_m


def atr_last(candles: list, n: int = 14) -> Decimal:
    """Wilder's ATR: the true range, seeded by the mean of the first n."""
    _need(candles, n + 1, f"ATR {n}")
    tr = [true_range(prev, k) for prev, k in zip(candles, candles[1:])]
    atr = sum(tr[:n], Decimal(0)) / n
    for r in tr[n:]:
        atr = (atr * (n - 1) + r) / n
    return atr


def atr_series(candles: list, n: int = 14) -> list:
    """Wilder's ATR after each candle from the n-th true range on, in one pass: its last value is `atr_last` over the
    same candles. A history of the ATR (its 30-day median) without computing `atr_last` once per candle."""
    _need(candles, n + 1, f"ATR {n}")
    tr = [true_range(prev, k) for prev, k in zip(candles, candles[1:])]
    atr = sum(tr[:n], Decimal(0)) / n
    out = [atr]
    for r in tr[n:]:
        atr = (atr * (n - 1) + r) / n
        out.append(atr)
    return out


def atr_pct_last(candles: list, n: int = 14) -> "Decimal | None":
    """VOLATILITY 14 (Portfolio mandate §1.6, §1.8): ATR n over the last close × 100, on the last WINDOW candles;
    None under MIN_CANDLES or without a positive close — never 0, never a guess."""
    candles = candles[-WINDOW:]
    if len(candles) < MIN_CANDLES or candles[-1]["c"] <= 0:
        return None
    return atr_last(candles, n) / candles[-1]["c"] * HUNDRED


def comparators(coin: str) -> tuple:
    return {"BTC": ("ETH",), "ETH": ("BTC",)}.get(coin, ("BTC", "ETH"))


def beats(instrument: tuple, comparator: tuple) -> bool:
    """Strictly better over 24 h AND over seven days; (change_24h, change_7d)."""
    return instrument[0] > comparator[0] and instrument[1] > comparator[1]


def daily_facts(candles: list) -> dict:
    """Every Daily value the filters read, over the last WINDOW candles."""
    candles = candles[-WINDOW:]
    _need(candles, MIN_CANDLES, "Daily history")
    clean = cleanliness(candles[-1])
    last = candles[-1]
    return {
        "breakout_day_ms": last["t"], "open": last["o"], "high": last["h"], "low": last["l"],
        "close": last["c"],
        "change_24h": change(candles, 1),
        "change_7d": change(candles, 7),
        "high_20": high_before(candles, 20),
        "breakout": breakout(candles),
        "body": None if clean is None else clean[0],
        "upper_wick": None if clean is None else clean[1],
        "ema_50": ema_last(candles, 50),
        "rsi_14": rsi_last(candles, 14),
        "adx_14": adx_last(candles, 14),
    }
