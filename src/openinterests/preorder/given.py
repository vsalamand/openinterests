"""THE CANDLES AN ACCOUNT'S OWN PAGE READ FOR ITS REVIEW (Vincent, 2026-12-23: « Normalement les données sont déjà dispo
puisqu'elles sont affichées dans la page »). The review's profiles read 5m and 15m candles no pass keeps, and the hour
just closed; the server read them inside a minute it shares with the captures, Markets and the orders: 18 to 39 s for
the second coin opened, measured on Mainnet's own queue. The browser has a minute of its own (1,200 per address) and
already reads its account and its chart there. The desk names what the review of the coin lacks (`Worker.needs`), the
page reads it at Hyperliquid and gives it back (`Worker.take`), the map is built from it and from the kept files.

ITS OWN ACCOUNT'S ONLY: what a browser gives is never written to a kept file nor shown to another account. It is parsed
by the server's own reader (`candles.read`) and refused whole when an hour it composes differs from the same hour kept.

Pure: no clock, no file, no network."""
from __future__ import annotations

import re
from decimal import Decimal

from openinterests.market import candles as cd
from openinterests.preorder import map as pmap

H, H4, DAY = pmap.H, pmap.H4, pmap.DAY
#: THE PAGES HELD, all accounts together, the last opened kept: two weeks of 5m candles each, about 3 MB
MOST = 12
#: A PAGE ASKED ANSWERS WITHIN THIS, else the server reads for it as before (a browser held by Hyperliquid's 429)
ANSWER_S = 8
#: AFTER A CLOSE, a page that already gave is asked by its next view, at most a minute away
TURN_S = 75
#: THE CANDLES OF ONE ANSWER AT MOST (Hyperliquid's own bound)
ROWS = 5_000
_FIGURE = re.compile(r"[0-9]{1,18}(\.[0-9]{1,18})?")
#: THE KEPT HOURS COMPARED, and the volume's relative gap allowed (measured: none, on four markets and 1,120 hours)
COMPARED, GAP = 48, Decimal("1e-6")


class Page:
    """What one account's page of one coin gave, and the map built from it."""

    def __init__(self):
        self.rows: dict = {}                            # interval → candles; "BTC" → BTC's hours
        self.begun: dict = {}                           # interval → the instant they were asked from
        self.asked: tuple = (None, 0.0, [])             # close, first named at, the bodies named
        self.gave_ms = 0                                # the last close its fine candles reach
        self.outside: "int | None" = None               # the close whose reads outside Hyperliquid ended
        self.map: "dict | None" = None
        self.failed: "int | None" = None                # the close whose candles were refused, or whose build broke


def body(coin: str, interval: str, start_ms: int, close_ms: int) -> dict:
    """Hyperliquid's request, as the page posts it: the candles closed by `close_ms`."""
    return {"type": "candleSnapshot", "req": {"coin": coin, "interval": interval, "startTime": start_ms,
                                              "endTime": close_ms - 1}}


def spans(close_ms: int) -> dict:
    """`{interval: from ms}`: the fine candles both sessions are drawn on, one read an interval."""
    out: dict = {}
    for interval, since in pmap.fine_needs(close_ms).values():
        out[interval] = min(since, out.get(interval, since))
    return out


def lacks(page: Page, coin: str, close_ms: int, btc_last_ms: "int | None") -> list:
    """The requests still to make for the review of `coin` at `close_ms`: its fine candles, whole or their tail, and
    BTC's hours closed since the last one kept (`btc_last_ms`; None: not known, not asked)."""
    out = []
    for interval, since in spans(close_ms).items():
        step, held = cd.INTERVAL_MS[interval], page.rows.get(interval)
        start = held[-1]["t"] + step if held and page.begun[interval] <= since <= held[-1]["t"] else since
        if start < close_ms:
            out.append(body(coin, interval, start, close_ms))
    if coin != "BTC" and btc_last_ms is not None:
        last = max([btc_last_ms, *(k["t"] for k in page.rows.get("BTC", ())[-1:])])
        if last < close_ms - H and close_ms - last <= 2 * DAY:
            out.append(body("BTC", "1h", last + H, close_ms))
    return out


def parsed(asked: dict, rows) -> list:
    """The candles of one answer, `[[t, o, h, l, c, v], …]` as the page sends them, read by `candles.read`'s own rules;
    raises `candles.Unavailable`."""
    req = asked["req"]
    coin, interval, start, close = req["coin"], req["interval"], req["startTime"], req["endTime"] + 1
    if not isinstance(rows, list) or len(rows) > ROWS:
        raise cd.Unavailable("the page's candles are not a list of candles")
    step, raw, seen = cd.INTERVAL_MS[interval], [], set()
    for r in rows:
        if (not isinstance(r, list) or len(r) != 6 or type(r[0]) is not int or r[0] in seen
                or not all(isinstance(x, str) and _FIGURE.fullmatch(x) for x in r[1:])):
            raise cd.Unavailable("the page's candles: a row is not a candle")
        if raw and r[0] != raw[-1]["t"] + step:
            raise cd.Unavailable(f"the page's candles: a hole before {r[0]}")
        seen.add(r[0])
        raw.append({"t": r[0], "T": r[0] + step - 1, "s": coin, "i": interval, **dict(zip("ohlcv", r[1:]))})
    return [k for k in cd.read(coin, interval, start, close, post=lambda _b: raw) if k["t"] >= start]


def take(page: Page, asked: dict, rows: list) -> None:
    """The answer to `asked` joined to what the page gave before; a tail that does not follow it is left out."""
    interval, start = asked["req"]["interval"], asked["req"]["startTime"]
    if interval == "1h":
        page.rows["BTC"] = (page.rows.get("BTC", []) + rows)[-48:]
        return
    held = page.rows.get(interval)
    if held and held[-1]["t"] + cd.INTERVAL_MS[interval] == start:
        if rows and rows[0]["t"] == start:
            page.rows[interval] = (held + rows)[-ROWS:]
        return
    page.rows[interval], page.begun[interval] = rows, start


def longer(rows: list, t: int) -> dict:
    """The candle opening at `t` composed of `rows`, all its shorter ones; without a trade, flat, as Hyperliquid's."""
    got = cd.compose(rows, t)
    if got is None:
        c = rows[-1]["c"]
        got = {"t": t, "o": c, "h": c, "l": c, "c": c, "v": Decimal(0)}
    return got


def _grouped(rows: list, step: int, since: int, close_ms: int, whole: "int | None" = None) -> list:
    """The candles of `step` composed of `rows`, from `since`, closed by `close_ms`; `whole`: how many each must hold."""
    by: dict = {}
    for k in rows:
        if k["t"] >= since:
            by.setdefault(k["t"] // step * step, []).append(k)
    return [longer(by[t], t) for t in sorted(by) if t + step <= close_ms and (whole is None or len(by[t]) == whole)]


def hours_of(kept: list, fine: list, close_ms: int, since: int) -> "list | None":
    """The kept hours carried to `close_ms` by the page's fine candles, asked from `since`; None when nothing is kept, when
    the two do not meet, when the page's begin after both `since` and the market's first kept hour (cut short), or when an
    hour both hold differs: the page's candles are then not used at all."""
    if not kept or not fine or fine[0]["t"] > kept[-1]["t"] + H or fine[0]["t"] >= max(since, kept[0]["t"]) + H:
        return None
    mine = {k["t"]: k for k in kept[-COMPARED:]}
    composed = _grouped(fine, H, -(-fine[0]["t"] // H) * H, close_ms)
    for k in composed:
        k0 = mine.get(k["t"])
        if k0 is None or not k0["v"] and not k["v"]:
            continue
        if any(k[f] != k0[f] for f in "ohlc") or cd.gap(k["v"], k0["v"]) > GAP:
            return None
    return kept + [k for k in composed if k["t"] > kept[-1]["t"]]


def carried(kept: list, hours: list, step: int, close_ms: int) -> list:
    """The kept 4h or Daily candles carried to `close_ms` by whole groups of `hours`."""
    since = kept[-1]["t"] + step if kept else close_ms
    return kept + _grouped(hours, step, since, close_ms, whole=step // H)
