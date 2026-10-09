"""WHAT THE PRODUCT COMPUTES (Strategy Builder v2 mandate §2.4, §3): a criterion can be
configured in a draft before its computation exists; the evaluator gives it a verdict
only when it is *computed* — its code merged with its proof. This registry is the one
place that says so; a page reads it, never decides it.

A generic criterion (`m.*`, `level.condition`) is computed today when it has exactly the
definition of a judge the engine already proved (`ALIASES`: RSI 14 on Daily closes is
`daily.rsi`, the A–B–C structure on 4h is `4h.structure_abc`, …), or when its value is
one the engine already reads (`DIRECT`). The A–B–C structure on another timeframe is a
signal to define, never a timeframe option. What has no data, too little history or no
source is listed in `UNAVAILABLE` — shown, never offered.
"""
from __future__ import annotations

COMPUTED, CONFIGURABLE, SIGNAL = "computed", "configurable", "signal"
#: The generic criterion's timeframe (or window) parameter.
WINDOW = {"level.condition": "candle"}

#: (generic element, window) → (the engine's element, its params from the criterion's).
ALIASES = {
    ("m.rsi", "1D"): ("daily.rsi", lambda p: {"n": "14"}),
    ("m.adx", "1D"): ("daily.adx", lambda p: {"n": "14"}),
    ("m.close_vs_ema", "1D"): ("daily.close_vs_ema", lambda p: {"n": p["n"]}),
    ("m.breakout_high", "1D"): ("daily.close_above_20d_high", lambda p: {"n": p["n"]} if "n" in p else {}),
    ("m.body", "1D"): ("daily.body", lambda p: {}),
    ("m.upper_wick", "1D"): ("daily.upper_wick", lambda p: {}),
    ("m.structure_abc", "4h"): ("4h.structure_abc", lambda p: {}),
    ("m.relative_strength", "7d"): ("daily.relative_strength_7d", lambda p: {"vs": "BTC or ETH"}),
    ("m.funding", "now"): ("ctx.funding", lambda p: {}),
    ("m.oi_change", "24h"): ("ctx.oi_vs_24h", lambda p: {}),
    ("m.oi_change", "72h"): ("ctx.oi_vs_72h", lambda p: {}),
    ("level.condition", "4H"): ("level.key", lambda p: {"timeframe": p["period"], "element": p["level"]}),
}
#: THE CANDLE INDICATORS ON ANY TIMEFRAME: the engine's Daily judge, run on the closed
#: candles of the criterion's timeframe — one function, the timeframe a parameter. RSI, ADX
#: and the EMA equal TradingView's `ta.rsi`, `ta.dmi`, `ta.ema` on the same candles
#: (tests/test_strategies_timeframes.py); 1W is the ISO week, Monday 00:00 UTC.
CANDLE_KINDS = {"m.rsi": "daily.rsi", "m.adx": "daily.adx", "m.close_vs_ema": "daily.close_vs_ema",
                "m.breakout_high": "daily.close_above_20d_high", "m.body": "daily.body",
                "m.upper_wick": "daily.upper_wick"}
CANDLE_WINDOWS = ("15m", "1h", "4h", "12h", "1W")
#: THE WINDOWS READ ON CLOSED CANDLES: (element, window) → (timeframe, candles in the window).
#: A price change compares the last close with the close a window before; a volume adds
#: volume × close over the window — an estimate, said as such; a volume change compares
#: that sum with the window before.
WINDOW_SOURCE = {("m.change", "1h"): ("1h", 1), ("m.change", "4h"): ("4h", 1), ("m.change", "30d"): ("1D", 30),
                 ("m.volume", "1h"): ("1h", 1), ("m.volume", "4h"): ("4h", 1), ("m.volume", "7d"): ("1D", 7),
                 ("m.volume_change", "1h"): ("1h", 1), ("m.volume_change", "4h"): ("4h", 1),
                 ("m.volume_change", "12h"): ("12h", 1), ("m.volume_change", "24h"): ("1D", 1)}
#: Computed by the evaluator from a value the engine already reads, or from closed candles.
DIRECT = {("m.change", "24h"), ("m.change", "7d"), ("m.volume", "24h"), ("m.relative_strength", "24h"),
          ("m.relative_strength", "4h"), ("m.oi_change", "1h"), ("m.oi_change", "4h"), ("m.funding", "24h avg"),
          ("level.condition", "1H"), ("level.condition", "1D")} | {(e, w) for e in CANDLE_KINDS for w in CANDLE_WINDOWS} | set(WINDOW_SOURCE) \
    | {(e, w) for e in ("m.breakdown_low", "m.ema_vs_ema")
       for w in ("15m", "1h", "4h", "12h", "1D", "1W")}                                  # closed candles, any timeframe

#: Shown in the catalogue, never offered: (status, reason) per window.
UNAVAILABLE = {
    "m.oi_change": {"7d": ("history", "the captures are kept 7 days"),
                    "30d": ("history", "the captures start on 29 Sep and are kept 7 days")},
    "market_cap": {"now": ("brick", "CoinGecko brick (Demo key), retired criterion — to requalify")},
    "oi_market_cap": {"now": ("brick", "needs a market cap: CoinGecko brick, to requalify")},
    "long_short": {"1h": ("brick", "Binance adapter at the legacy tag — to requalify"),
                   "4h": ("brick", "Binance adapter at the legacy tag — to requalify"),
                   "24h": ("brick", "Binance adapter at the legacy tag — to requalify")},
    #: usability mandate lot 12a: built only once Vincent agrees to its definition
    "swing_failure": {"4h": ("signal", "its definition awaits Vincent's agreement")},
    "liquidations": {"1h": ("source", "no brick: a new source"), "4h": ("source", "no brick: a new source"),
                     "24h": ("source", "no brick: a new source")},
}


def window(c: dict) -> "str | None":
    return (c.get("params") or {}).get(WINDOW.get(c["element"], "window"))


def generic(element: str) -> bool:
    return element.startswith("m.") or element == "level.condition"


def status(c: dict) -> str:
    """COMPUTED, CONFIGURABLE or SIGNAL for a criterion; every engine element is computed."""
    e = c["element"]
    if not generic(e):
        return COMPUTED
    w = window(c)
    if e == "m.structure_abc" and w != "4h":
        return SIGNAL
    return COMPUTED if (e, w) in ALIASES or (e, w) in DIRECT else CONFIGURABLE
