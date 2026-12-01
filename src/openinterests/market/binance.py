"""THE CVD'S SOURCE, NAMED (mandate §7): Hyperliquid candles carry no buy or sell side, so
the divergence criterion's cumulative volume delta comes from Binance USDⓈ-M — the klines'
"taker buy base volume", exact per candle — and is called "Binance USDⓈ-M <SYMBOL>"
wherever it appears. Which contract has a source is the versioned list
`binance_usdm.json` (scripts/strategies/binance_usdm_map.py), never a live search: a
contract outside it (`xyz:`, `mkts:`, `para:`, any unmapped coin) has an undecidable CVD.
One klines request per contract and per preview; no key, no collection.
"""
from __future__ import annotations

import json
import urllib.request
from decimal import Decimal, InvalidOperation
from pathlib import Path

D = Decimal
NAME = "Binance USDⓈ-M"
KLINES = "https://fapi.binance.com/fapi/v1/klines"
STEP = {"1h": 3_600_000, "4h": 4 * 3_600_000, "1d": 86_400_000, "1w": 7 * 86_400_000}
LIST = json.loads((Path(__file__).with_name("binance_usdm.json")).read_text())


class Unavailable(Exception):
    """The klines could not be read: the CVD is undecidable, said with this reason."""


def symbol(coin: str) -> "str | None":
    """The Binance USDⓈ-M perpetual of a Hyperliquid contract, from the versioned list."""
    return LIST["symbols"].get(coin)


def facts_symbol(coin: str) -> "str | None":
    """THE PERPETUAL MARKETS' FACTS PASS READS (framing 83 §6 step 1): the strategies' list, then Markets' own section —
    the HIP-3 dexes' contracts, TradFi included, each mapped by the instrument both venues publish (O73). Read by the
    facts pass alone: the strategies read `symbol`."""
    return symbol(coin) or ((LIST.get("markets") or {}).get("symbols") or {}).get(coin)


def name(coin: str) -> "str | None":
    """« Binance USDⓈ-M TAOUSDT », or None when the contract has no source."""
    s = symbol(coin)
    return None if s is None else f"{NAME} {s}"


def coverage() -> str:
    """The list's coverage, said wherever the source is."""
    return (f"{NAME} list v{LIST['version']} of {LIST['built_at'][:10]}: {len(LIST['symbols'])} Hyperliquid contracts "
            "of the first market; other dexes and unmapped coins have an undecidable CVD")


def _get(url: str):
    with urllib.request.urlopen(url, timeout=10) as r:
        return json.load(r)


#: THE SPOT CVD'S SOURCE (Builder cadrage 42, § 7, lot C; Vincent 2026-11-01: spot replaces USDⓈ-M in a new version's
#: divergence): Binance spot's klines — the pair from the versioned spot list (`spot.lists`, the collector's), its
#: endpoint the collector's (`spot.binance.KLINES`, not imported: the collector stays out of the order path's closure) —
#: never a live search; a contract without a pair is undecidable
SPOT_NAME = "Binance spot"
#: BINANCE SPOT'S MARKET DATA HOST, every spot read's — the server's (`spot.binance`, `spot.live`, the restored
#: connector) and the browser's (`chart.CVD_JS`, `ui.LIVE_JS`, allowed by `policy.CONNECT`) — (Vincent, 2026-11-27):
#: Binance's main API host answers HTTP 451 « Service unavailable from a restricted location » to Mainnet's machine (Canada)
#: and to a browser in a restricted country; `data-api.binance.vision` serves the same public /api/v3 market-data
#: routes, the same klines, with `Access-Control-Allow-Origin: *` (measured 2026-11-27). Market data only
SPOT_HOST = "https://data-api.binance.vision"
SPOT_KLINES = f"{SPOT_HOST}/api/v3/klines"
SPOT_STEP = dict(STEP, **{"12h": 12 * 3_600_000})


#: THE REASON A MARKET WITHOUT A BINANCE SPOT PAIR IS NOT READ (the spot flow's rule tells it from a read that failed)
NO_SPOT_PAIR = f"no {SPOT_NAME} pair"


def spot_symbol(coin: str) -> "str | None":
    from openinterests.market.spot import lists
    got = lists.source(coin, "binance-spot")
    return None if got is None else got[0]


def facts_spot_symbol(coin: str) -> "str | None":
    """THE SPOT PAIR MARKETS' FACTS PASS READS: the strategies' list, then Markets' own section (`xyz:EUR` by EURUSDT,
    framing 83 §6 step 1 bis)."""
    from openinterests.market.spot import lists
    got = lists.facts_source(coin, "binance-spot")
    return None if got is None else got[0]


def facts_spot_rows(coin: str, interval: str, start_ms: int, end_ms: int, *, get=_get) -> dict:
    """`spot_rows` on the pair Markets' facts pass reads (`facts_spot_symbol`): the same one request, the same rows."""
    return spot_rows(coin, interval, start_ms, end_ms, get=get, pair=facts_spot_symbol(coin))


def spot_name(coin: str) -> "str | None":
    s = spot_symbol(coin)
    return None if s is None else f"{SPOT_NAME} {s}"


def spot_rows(coin: str, interval: str, start_ms: int, end_ms: int, *, get=_get, pair: "str | None" = None) -> dict:
    """{candle open ms: (net taker delta in base units, quote volume $, net taker delta $)} of the Binance spot candles
    closed by `end_ms` — taker buy − (volume − taker buy), in base and in quote. One request (at most 1 000 candles)."""
    s = pair or spot_symbol(coin)
    if s is None:
        raise Unavailable(NO_SPOT_PAIR)
    step = SPOT_STEP[interval]
    try:
        rows = get(f"{SPOT_KLINES}?symbol={s}&interval={interval}&startTime={start_ms}&endTime={end_ms - 1}&limit=1000")
        return {int(r[0]): (2 * D(r[9]) - D(r[5]), D(r[7]), 2 * D(r[10]) - D(r[7]))
                for r in rows if int(r[0]) + step <= end_ms}
    except (OSError, ValueError, KeyError, IndexError, TypeError, InvalidOperation) as exc:
        raise Unavailable(f"{SPOT_NAME} {s} klines not served ({type(exc).__name__})") from None


def deltas_usd(coin: str, interval: str, start_ms: int, end_ms: int, *, get=_get) -> dict:
    """{candle open ms: net taker delta in dollars} of the USDⓈ-M candles closed by `end_ms` — 2 × taker buy quote −
    quote volume, the perps' CVD as Markets says it (manual trade process, lot 3). One request."""
    s = symbol(coin)
    if s is None:
        raise Unavailable(f"no {NAME} equivalent")
    step = STEP[interval]
    try:
        rows = get(f"{KLINES}?symbol={s}&interval={interval}&startTime={start_ms}&endTime={end_ms - 1}&limit=1500")
        return {int(r[0]): 2 * D(r[10]) - D(r[7]) for r in rows if int(r[0]) + step <= end_ms}
    except (OSError, ValueError, KeyError, IndexError, TypeError, InvalidOperation) as exc:
        raise Unavailable(f"{NAME} {s} klines not served ({type(exc).__name__})") from None


def deltas(coin: str, interval: str, start_ms: int, end_ms: int, *, get=_get) -> dict:
    """{candle open ms: net taker delta in base units} of the candles closed by `end_ms`:
    taker buy base − (volume − taker buy base). One request (at most 1 500 candles)."""
    s = symbol(coin)
    if s is None:
        raise Unavailable(f"no {NAME} equivalent")
    step = STEP[interval]
    try:
        rows = get(f"{KLINES}?symbol={s}&interval={interval}&startTime={start_ms}&endTime={end_ms - 1}&limit=1500")
        return {int(r[0]): 2 * D(r[9]) - D(r[5]) for r in rows if int(r[0]) + step <= end_ms}
    except (OSError, ValueError, KeyError, IndexError, TypeError, InvalidOperation) as exc:
        raise Unavailable(f"{NAME} {s} klines not served ({type(exc).__name__})") from None
