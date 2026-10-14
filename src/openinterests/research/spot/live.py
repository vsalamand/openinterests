"""THE SPOT HALF OF A TRADE PAGE'S OVERVIEW, READ LIVE (Vincent, 2026-10-13, reviews 17-designer-review v3, « the
four-value overview, exactly »): Spot — CVD 24h and Book ±5 %; the Perps half is Hyperliquid's capture, read by the
page itself.

- CVD 24h: Binance spot, the six 4h candles closed, Σ (taker buy − taker sell) in dollars = Σ (2 × taker buy quote
  volume − quote volume). Coinbase's candles carry no taker side: Binance spot alone, named so on the page.
- Book ±5 %: (bids − asks) ÷ (bids + asks), each in dollars within 5 % of its venue's own mid, Binance spot (1,000
  levels) and Coinbase (its level-2 book) summed; a venue the market maps to that is not read leaves it unknown.

Public read-only calls, a 3-second timeout each, NEVER IN THE RENDER (2026-10-14: the minute's render must not wait
on a venue): the render reads the cache file alone (`cached`) and names the markets it asked — those with a
recommendation or a position —; once its pages are written, `refresh` reads those markets again five minutes after
their last attempt, within a time budget, into the one cache file in the production root. A failure keeps the last
good value with its own instant — the page says it stale —, never a zero; a market not read yet is unknown (« — »);
a market no spot venue covers reads nothing."""
from __future__ import annotations

import json
import os
import time
import urllib.request
from decimal import Decimal
from pathlib import Path

from openinterests.research.spot import lists

D = Decimal
H4 = 4 * 3_600_000
CACHE = "positioning.json"
READ_EVERY_MS = 5 * 60_000
TIMEOUT_S = 3
MAX_MARKETS = 20
BAND = D("0.05")
KLINES = "https://api.binance.com/api/v3/klines?symbol={}&interval=4h&limit=8"
DEPTH = "https://api.binance.com/api/v3/depth?symbol={}&limit=1000"
COINBASE_BOOK = "https://api.exchange.coinbase.com/products/{}/book?level=2"


def _get(url: str):
    req = urllib.request.Request(url, headers={"User-Agent": "openinterests"})
    with urllib.request.urlopen(req, timeout=TIMEOUT_S) as r:
        return json.loads(r.read())


def cvd(pair: str, *, now_ms: int, get) -> "dict | None":
    """`{usd, close_ms}` over the six 4h candles closed by `now_ms`, or None (fewer, or a gap)."""
    rows = [k for k in get(KLINES.format(pair)) if int(k[0]) + H4 <= now_ms][-6:]
    if len(rows) < 6 or any(int(b[0]) - int(a[0]) != H4 for a, b in zip(rows, rows[1:])):
        return None
    usd = sum((2 * D(str(k[10])) - D(str(k[7])) for k in rows), D(0))
    volume = sum((D(str(k[7])) for k in rows), D(0))
    return {"usd": f"{usd.normalize():f}", "volume": f"{volume.normalize():f}", "close_ms": int(rows[-1][0]) + H4}


def band(book: dict) -> tuple:
    """(bids, asks) in dollars within `BAND` of the book's own mid."""
    bids, asks = [(D(str(p)), D(str(q))) for p, q, *_ in book["bids"]], [(D(str(p)), D(str(q))) for p, q, *_ in book["asks"]]
    mid = (bids[0][0] + asks[0][0]) / 2
    return (sum((p * q for p, q in bids if p >= mid * (1 - BAND)), D(0)),
            sum((p * q for p, q in asks if p <= mid * (1 + BAND)), D(0)))


def _read_one(coin: str, *, now_ms: int, get) -> dict:
    found = lists.sources(coin)
    if not found:
        return {"covered": False, "cvd": None, "book": None}
    out = {"covered": True, "cvd": None, "book": None}
    if "binance-spot" in found:
        try:
            out["cvd"] = cvd(found["binance-spot"][0], now_ms=now_ms, get=get)
        except Exception:                                   # noqa: BLE001 — unknown, never a zero
            pass
    try:
        sides = [band(get(DEPTH.format(pair) if venue == "binance-spot" else COINBASE_BOOK.format(pair)))
                 for venue, (pair, _scale) in sorted(found.items())]
        b, a = sum((x[0] for x in sides), D(0)), sum((x[1] for x in sides), D(0))
        if b + a > 0:
            out["book"] = {"imbalance": f"{((b - a) / (b + a)).quantize(D('0.0001'))}", "at_ms": int(now_ms),
                           "bids": f"{b.quantize(D(1))}", "asks": f"{a.quantize(D(1))}"}
    except Exception:                                       # noqa: BLE001 — one venue unread: unknown
        pass
    return out


#: THE MARKETS EACH ROOT'S LAST RENDER ASKED (`cached`), refreshed after it (`refresh`)
_ASKED: dict = {}
#: SECONDS A REFRESH MAY START READS FOR, after the minute's pages are written (50 s for the whole run)
REFRESH_BUDGET_S = 15


def _kept(root) -> dict:
    try:
        got = json.loads((Path(root) / CACHE).read_text())
        return got if isinstance(got, dict) else {}
    except (OSError, ValueError):
        return {}


def cached(root, coins) -> dict:
    """THE RENDER'S READ: `read`'s answer from the cache file alone — no venue read —, a covered market not read
    yet unknown (`cvd` and `book` None); the markets asked are kept for the `refresh` after the render."""
    kept, out = _kept(root), {}
    asked = list(dict.fromkeys(coins))[:MAX_MARKETS]
    for coin in asked:
        was = kept.get(coin) or {}
        out[coin] = ({k: was.get(k) for k in ("covered", "cvd", "book")} if was
                     else {"covered": bool(lists.sources(coin)), "cvd": None, "book": None})
    _ASKED[str(Path(root))] = asked
    return out


def asked(root) -> list:
    return list(_ASKED.get(str(Path(root)), ()))


def refresh(root, *, now_ms: int, get=_get, budget_s: float = REFRESH_BUDGET_S, clock=time.monotonic) -> dict:
    """AFTER THE RENDER: the markets it asked read again (`read`), no market started once `budget_s` is spent —
    the ones left are read at the next refresh."""
    coins = asked(root)
    if not coins:
        return {}
    return read(root, coins, now_ms=now_ms, get=get, deadline=(clock, clock() + budget_s))


def read(root, coins, *, now_ms: int, get=_get, cache: bool = True, deadline=None) -> dict:
    """`{coin: {"covered", "cvd": {usd, close_ms} | None, "book": {imbalance, at_ms} | None}}` for at most
    `MAX_MARKETS` markets; each read again `READ_EVERY_MS` after its last attempt, a failed value replaced by
    the last good one (its instant kept). With `deadline` (`(clock, until)`), no read starts after `until`."""
    path = Path(root) / CACHE
    kept = _kept(root) if cache else {}
    out, changed = {}, False
    for coin in list(dict.fromkeys(coins))[:MAX_MARKETS]:
        was = kept.get(coin) or {}
        if was and now_ms - int(was.get("attempt_ms", 0)) < READ_EVERY_MS:
            out[coin] = {k: was.get(k) for k in ("covered", "cvd", "book")}
            continue
        if deadline is not None and deadline[0]() >= deadline[1]:
            break
        got = _read_one(coin, now_ms=now_ms, get=get)
        for k in ("cvd", "book"):
            if got[k] is None and was.get(k) is not None:
                got[k] = was[k]
        kept[coin], out[coin], changed = {**got, "attempt_ms": int(now_ms)}, got, True
    if cache and changed:
        try:
            tmp = path.with_name(path.name + ".tmp")
            tmp.write_text(json.dumps(kept, sort_keys=True))
            os.replace(tmp, path)
        except OSError:
            pass
    return out
