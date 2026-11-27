"""THE SPOT HALF OF A TRADE PAGE'S OVERVIEW, READ LIVE (Vincent, 2026-10-13, reviews 17-designer-review v3, « the
four-value overview, exactly »): Spot — CVD 24h and Book ±5 %; the Perps half is Hyperliquid's capture, read by the
page itself.

- CVD 24h (Vincent, 2026-10-15: « utilise les fenêtres complètes et comparables, sans attendre indéfiniment un
  historique complet »): over W, the six 4h candles closed by the last 4h close E — the same E on every venue —,
  Σ (taker buy − taker sell) in dollars: Binance spot from its klines, Σ (2 × taker buy quote − quote volume);
  Coinbase from the collector's 4h measures in the spot store, Σ (taker buy quote − taker sell quote). THE RULE:
  every venue that reads the market's taker side (Binance spot when mapped, Coinbase when its trades are collected)
  holds W complete → their sum, named « Binance spot + Coinbase »; otherwise Binance spot alone, named; a market on
  Coinbase alone → Coinbase when W is complete; nothing complete → unknown. An incomplete window is never summed.
  The CVD carries Coinbase's flows per closed 1h and 4h candle (`flows`) for the pane under the chart.
- Book ±5 %: (bids − asks) ÷ (bids + asks), each in dollars within 5 % of its venue's own mid, Binance spot (5,000
  levels) and Coinbase (its level-2 book) summed; a venue the market maps to that is not read leaves it unknown; a
  venue whose book does not reach 5 % on both sides is left out (audit of 2026-11-21: Binance's 1,000 levels cover
  about ±0.6 % of BTCUSDT), none reaching it unknown — never a narrower band's figure under the ±5 % name.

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

from openinterests.market.binance import SPOT_HOST
from openinterests.market.spot import lists, store

#: THE COINBASE PRODUCTS WHOSE TRADES ARE COLLECTED (the versioned list the collector reads; never the collector)
COLLECTED = json.loads((lists._HERE / "coinbase_trades.json").read_text(encoding="utf-8"))["products"]

D = Decimal
H4 = 4 * 3_600_000
CACHE = "positioning.json"
READ_EVERY_MS = 5 * 60_000
TIMEOUT_S = 3
MAX_MARKETS = 20
BAND = D("0.05")
KLINES = SPOT_HOST + "/api/v3/klines?symbol={}&interval=4h&limit=8"
#: BINANCE'S DEEPEST BOOK (weight 250, against 6,000 a minute an IP): at most `MAX_MARKETS` a refresh, five minutes apart
DEPTH = SPOT_HOST + "/api/v3/depth?symbol={}&limit=5000"
COINBASE_BOOK = "https://api.exchange.coinbase.com/products/{}/book?level=2"
#: THE ORDER THE VENUES ARE SUMMED AND NAMED IN; Binance spot is the one read alone when a window is incomplete
CVD_VENUES = ("binance-spot", "coinbase")
#: COINBASE'S FLOWS KEPT FOR THE PANE, per timeframe: the last SERIES closed candles
SERIES = 200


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


def _text(x: D) -> str:
    return f"{x.normalize():f}" if x else "0"


def coinbase_window(spot_root, product: str, close_ms: int) -> "dict | None":
    """Coinbase's `{usd, volume, close_ms}` over the six 4h candles closed by `close_ms`, from the collector's 4h
    measures; None when one of them is missing — a gap, a window still pending, or not collected yet."""
    measures = store.read(spot_root, "coinbase", "4h", product)[0]
    opens = [close_ms - (6 - i) * H4 for i in range(6)]
    if not all(t in measures for t in opens):
        return None
    rows = [measures[t] for t in opens]
    usd = sum((D(m["taker_buy_quote"]) - D(m["taker_sell_quote"]) for m in rows), D(0))
    volume = sum((D(m["quote_volume"]) for m in rows), D(0))
    return {"usd": _text(usd), "volume": _text(volume), "close_ms": close_ms}


def coinbase_flows(spot_root, product: str) -> dict:
    """`{"3600" | "14400": {from, flows}}`: Coinbase's signed dollar flow, whole, of its last `SERIES` closed 1h and
    4h candles, from the first one kept; a candle it does not hold (a gap, pending) is None, never a zero."""
    out = {}
    for period in ("1h", "4h"):
        measures, step = store.read(spot_root, "coinbase", period, product)[0], store.PERIODS[period]
        if not measures:
            continue
        last = max(measures)
        first = max(min(measures), last - (SERIES - 1) * step)
        out[str(step // 1000)] = {"from": first, "flows": [
            None if t not in measures else
            int((D(measures[t]["taker_buy_quote"]) - D(measures[t]["taker_sell_quote"])).to_integral_value())
            for t in range(first, last + step, step)]}
    return out


def combine(windows: dict) -> "dict | None":
    """THE RULE over `{venue: window | None}` of the venues that read the market's taker side: all complete on the
    same close → their sum, `venues` naming them; else Binance spot alone when complete; else None."""
    listed = [v for v in CVD_VENUES if v in windows]
    done = [v for v in listed if windows[v] is not None]
    if done and done == listed and len({windows[v]["close_ms"] for v in done}) == 1:
        return {"usd": _text(sum((D(windows[v]["usd"]) for v in done), D(0))),
                "volume": _text(sum((D(windows[v]["volume"]) for v in done), D(0))),
                "close_ms": windows[done[0]]["close_ms"], "venues": done}
    if windows.get("binance-spot") is not None:
        return {**windows["binance-spot"], "venues": ["binance-spot"]}
    return None


def source_name(c: "dict | None") -> "str | None":
    """« Binance spot + Coinbase », « Binance spot », « Coinbase »: the venues a CVD sums; a CVD cached before the
    sum is Binance spot's."""
    if not c:
        return None
    return " + ".join(lists.VENUES[v][0] for v in c.get("venues") or ["binance-spot"])


def spot_dir(spot_root=None) -> Path:
    """The spot store: `$OI_SPOT_DIR`, else the production default (`store.DEFAULT_ROOT`)."""
    return Path(spot_root or os.environ.get("OI_SPOT_DIR") or store.DEFAULT_ROOT)


def band(book: dict) -> "tuple | None":
    """(bids, asks) in dollars within `BAND` of the book's own mid; None when the book read does not reach the band on
    both sides — its levels stop short of it, the band not read whole."""
    bids, asks = [(D(str(p)), D(str(q))) for p, q, *_ in book["bids"]], [(D(str(p)), D(str(q))) for p, q, *_ in book["asks"]]
    if not bids or not asks:
        return None
    mid = (bids[0][0] + asks[0][0]) / 2
    if min(p for p, _q in bids) > mid * (1 - BAND) or max(p for p, _q in asks) < mid * (1 + BAND):
        return None
    return (sum((p * q for p, q in bids if p >= mid * (1 - BAND)), D(0)),
            sum((p * q for p, q in asks if p <= mid * (1 + BAND)), D(0)))


def _read_one(coin: str, *, now_ms: int, get, spot_root=None) -> dict:
    found = lists.sources(coin)
    if not found:
        return {"covered": False, "cvd": None, "book": None}
    out = {"covered": True, "cvd": None, "book": None}
    windows, close, flows = {}, now_ms // H4 * H4, None
    if "binance-spot" in found:
        try:
            windows["binance-spot"] = cvd(found["binance-spot"][0], now_ms=now_ms, get=get)
        except Exception:                                   # noqa: BLE001 — unknown, never a zero
            windows["binance-spot"] = None
        close = (windows["binance-spot"] or {}).get("close_ms", close)
    if "coinbase" in found and coin in COLLECTED:
        product = found["coinbase"][0]
        try:
            windows["coinbase"] = coinbase_window(spot_dir(spot_root), product, close)
            flows = coinbase_flows(spot_dir(spot_root), product) or None
        except Exception:                                   # noqa: BLE001 — an unreadable store: incomplete
            windows["coinbase"] = None
    if "binance-spot" in windows and windows["binance-spot"] is None:
        windows = {"binance-spot": None}                    # Binance spot unread: the last good value is kept
    out["cvd"] = combine(windows)
    if out["cvd"] is not None and flows:
        out["cvd"]["flows"] = flows
    try:
        sides = [band(get(DEPTH.format(pair) if venue == "binance-spot" else COINBASE_BOOK.format(pair)))
                 for venue, (pair, _scale) in sorted(found.items())]
        sides = [x for x in sides if x is not None]           # a book short of the band left out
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


def refresh(root, *, now_ms: int, get=_get, budget_s: float = REFRESH_BUDGET_S, clock=time.monotonic,
            spot_root=None) -> dict:
    """AFTER THE RENDER: the markets it asked read again (`read`), no market started once `budget_s` is spent —
    the ones left are read at the next refresh."""
    coins = asked(root)
    if not coins:
        return {}
    return read(root, coins, now_ms=now_ms, get=get, deadline=(clock, clock() + budget_s), spot_root=spot_root)


def read(root, coins, *, now_ms: int, get=_get, cache: bool = True, deadline=None, spot_root=None) -> dict:
    """`{coin: {"covered", "cvd": {usd, volume, close_ms, venues, flows?} | None, "book": {imbalance, at_ms} | None}}` for at most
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
        got = _read_one(coin, now_ms=now_ms, get=get, spot_root=spot_root)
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
