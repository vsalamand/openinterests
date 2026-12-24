"""ONE HOURLY SCAN BEHIND THE HOME'S « TRENDING » (framing 109-spotting, build/DESIGN-SCAN.md), its reads passed in so that
a test runs it whole: the markets worth a read chosen from what is already kept, their candles read, every hour closed
since they were last read judged (`trending`), one record written. It sends nothing and reads no setting; no account either,
by its code alone: the accounts' folders are under the root it writes, within its sandbox's reach.

THE RECORD IN PLACE IS NEVER REPLACED BY A POORER ONE. It is written once, at the end, when every market chosen has been
tried; a run stopped, out of time (`Late`), without a capture or without Hyperliquid (`Stays`) leaves it. A market unread
keeps the hours judged before.

A RUN CUT IS NOT LOST: a market's read costs the same for one hour as for thirty, so the hours it judged are kept, each
market with the close it was judged to (`last_ms`), and the next run reads only the markets not reached and those whose new
hour deserves it. A run killed outright (SIGKILL) keeps only its candles.

Under `<root>/spotting/`: `trending.json`, the record, all that a page reads; `trending-hours.json`, every hour of $1M of
the last 24 as judged, with its strength, its strip and its level, both classes, shown or not, its `close_ms` the last close
judged WHOLE, null before the first; `scan-runs-<day>.jsonl`, one line a run. Then, once the record is written, what
Telegram is to say of the close, `rings-<month>.jsonl`, and the 15 days of hours its bar is set on, `ring-hours.json`
(`ring`): this run holds no token, `spotting_counters.py` sends; a failure there never costs the record."""
from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from pathlib import Path

from openinterests.market import capture as cap
from openinterests.market.series_break import since_break
from openinterests.spotting import ring, store
from openinterests.spotting import trending as tr

H, DAY = tr.H, tr.DAY
RECORD, HOURS, LOCK = "trending.json", "trending-hours.json", "scan.lock"
RING_HOURS = "ring-hours.json"
#: A MARKET IS READ FROM THIS MANY DOLLARS IN THE HOUR AS TOLD WITHOUT A READ, under the $1M its own candle then decides
READ_USD = 0.8e6
#: NO CAPTURE FOR THIS LONG: the prices and the open interest of now are not known
CAPTURE_MS = 15 * 60_000
#: THE CAPTURES KEPT ARE READ THIS FAR BACK
CAPTURES_MS = cap.RETENTION_DAYS * DAY
#: THIS MANY MARKETS UNREAD IN A ROW: Hyperliquid is down, not the markets; as many answers missed, Binance is
DOWN, FLOW_DOWN = 5, 3


class Unread(Exception):
    """A market's candles, or one of its flows, not read at this run."""


class NotServed(Unread):
    """The market answers, without the close's candle: its own delay, not a source down."""


class Late(Exception):
    """The run's time is over."""


class Stays(Exception):
    """The record in place stays: why."""


@dataclass
class Inputs:
    """What a scan reads, each a function: the real ones in `scripts/machine/spotting_scan.py`, doubles in tests."""
    capture: object                 # () -> {t_ms, ctx, categories}, the newest capture, or None
    hourly: object                  # (first, last) -> {close: {coin: (contracts, funding %/h, 24h dollars)}}
    flow_hours: object              # () -> {coin: {hour's open: dollars traded}}, the whole hours only
    stored: object                  # (coin) -> the 1h candles kept, nothing read
    candles: object                 # (coin) -> closed 1h candles to the last close, or raises Unread
    daily: object                   # (coin) -> closed Daily candles, or raises Unread
    oi_usd: object                  # (coin, first, last) -> {hour's open: open interest at its end, dollars}
    paid: object                    # (coin, first, last) -> {close: funding paid, %/h}
    flow: object                    # (coin, "perps" | "spot") -> {hour's open: net taker dollars}, None: no contract; Unread
    position_levels: object         # (first, last) -> {hour's open: {coin: its four levels when that hour closed}}
    until_ms: "int | None" = None   # no market is read from here on
    measures: object = lambda: {}
    now: object = lambda: int(time.time() * 1000)
    notes: list = field(default_factory=list)


def capture_now(root, now_ms: int) -> "dict | None":
    """THE LAST CAPTURES OF 15 MINUTES AS ONE, each market's newest values: a dex one of them missed is in the one before.
    None when there is none."""
    from openinterests.market import kept_series as series
    got = None
    for t, line in series._lines(root, now_ms - CAPTURE_MS, now_ms):
        try:
            doc = json.loads(line)
            ctx = {c: v for c, v in doc["ctx"].items() if v}
        except (ValueError, KeyError, TypeError, AttributeError):
            continue
        got = got or {"ctx": {}, "categories": {}}
        got["t_ms"] = t
        got["ctx"].update(ctx)
        got["categories"] = doc.get("categories") or got["categories"]
    return got


def _load(root, name: str) -> dict:
    try:
        doc = json.loads((Path(root) / store.DIR / name).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return doc if isinstance(doc, dict) else {}


def record(root) -> dict:
    return _load(root, RECORD)


def missing_ms(root, close: int) -> int:
    """How long the record has been waited for at `close`: since its own close or, without one, since the first run's."""
    since = record(root).get("close_ms")
    if since is None:
        for path in sorted((Path(root) / store.DIR).glob("scan-runs-*.jsonl"))[:1]:
            since = next((x["close_ms"] for x in store._lines(path) if "close_ms" in x), None)
    return 0 if since is None else close - since


def choose(closes, *, newest: dict, hourly: dict, flow_hours: dict, stored, judged: dict) -> list:
    """THE MARKETS TO READ, FREE OF ANY REQUEST, the largest first: those with an hour of `READ_USD` among `closes`, past
    the last one each was `judged` to. An hour's dollars are the flow collector's; where it has none, the change of the 24h
    volume plus the same hour a day before, which left it. One that cannot be told is read when its day allows such an
    hour, AFTER ALL THE OTHERS: a gap in both sources makes it every market of the day."""
    got, untold, kept = {}, {}, {}
    for t in closes:
        now, before = hourly.get(t) or {}, hourly.get(t - H) or {}
        for coin, values in newest.items():
            if t <= judged.get(coin, 0):
                continue
            usd = (flow_hours.get(coin) or {}).get(t - H)
            if usd is None:
                day = now[coin][2] if coin in now else float(values[cap.DAY_NOTIONAL] or 0)
                if day < READ_USD:
                    continue                            # an hour is never more than its day
                if coin not in kept:
                    kept[coin] = {k["t"]: float(k["v"] * k["c"]) for k in stored(coin)}
                left = kept[coin].get(t - H - DAY)
                if coin not in now or coin not in before or left is None:
                    untold[coin] = max(untold.get(coin, 0), day)
                    continue
                usd = day - before[coin][2] + left
            if usd >= READ_USD:
                got[coin] = max(got.get(coin, 0), usd)
    return sorted(got, key=lambda c: (-got[c], c)) + sorted(untold.keys() - got.keys(), key=lambda c: (-untold[c], c))


class Scan:
    """One run's work on the markets: `markets` is `trending-hours.json`'s, `{coin: {class, day_usd, last_ms, rsi,
    hours}}`, `last_ms` the last close its candles were judged to."""

    def __init__(self, x: Inputs, close: int, kept: dict, newest: dict, hourly: dict):
        self.x, self.close, self.hourly = x, close, hourly
        self.markets = {c: m for c, m in (kept.get("markets") or {}).items() if isinstance(m, dict)}
        self.categories = newest.get("categories") or {}
        self.levels = x.position_levels(close - (tr.SHOWN_HOURS + 1) * H, close)
        self.tried, self.unread, self.missed, self.streak = [], [], {"perps": 0, "spot": 0}, 0

    # -- one market ----------------------------------------------------------------------------------------------------------

    def class_of(self, coin: str) -> str:
        if not self.categories and coin in self.markets:
            return self.markets[coin]["class"]                      # Hyperliquid's list not read: as it was
        return tr.CRYPTO if cap.category_of(coin, self.categories) == "Crypto" else tr.TRADFI

    def flow(self, coin: str, cls: str, side: str) -> "tuple[dict, bool]":
        """`(rows, to ask again)`. TradFi's spot is not Binance's to tell."""
        if side == "spot" and cls == tr.TRADFI:
            return {}, False
        if self.missed[side] >= FLOW_DOWN:
            return {}, True
        try:
            rows = self.x.flow(coin, side)
        except Unread as exc:
            self.missed[side] += 1
            self.x.notes.append(f"{coin} {side} flow unread: {exc}")
            return {}, True
        if rows is not None:
            self.missed[side] = 0
        return rows or {}, False

    def read(self, coin: str) -> None:
        """ONE MARKET READ AND JUDGED to the last close; unread, it is left as it was."""
        if self.x.until_ms is not None and self.x.now() >= self.x.until_ms:
            raise Late()
        self.tried.append(coin)
        try:
            self._judge(coin, self.x.candles(coin), self.x.daily(coin))
            self.streak = 0
        except Late:
            raise
        except Exception as exc:                        # noqa: BLE001 — one market never costs the others their hour
            self.unread.append(coin)
            self.x.notes.append(f"{coin} unread: {type(exc).__name__}: {exc}"[:200])
            self.streak += not isinstance(exc, NotServed)
            if self.streak >= DOWN:
                raise Stays(f"{DOWN} markets unread in a row") from None

    def _judge(self, coin: str, candles: list, daily: list) -> None:
        cls, close, was = self.class_of(coin), self.close, self.markets.get(coin) or {}
        if not candles or candles[-1]["t"] < close - H:
            raise NotServed("the close's candle is not served yet")
        end = candles[-1]["t"] + H
        candles, broken = since_break(coin, candles)
        since = None if broken is None else candles[0]["t"] if candles else end
        daily, _ = since_break(coin, daily)
        #: EVERY HOUR CLOSED SINCE IT WAS LAST READ, 24 at most
        first = max(int(was.get("last_ms") or 0) + H, close - (tr.SHOWN_HOURS - 1) * H)
        todo = [k["t"] + H for k in candles if first <= k["t"] + H <= close and k["v"] * k["c"] >= tr.HOUR_USD]
        #: HOURS JUDGED ON A SCALE A SPLIT ENDED are said no more
        hours = [h for h in was.get("hours") or () if since is None or h["t"] - H >= since]
        due = self._due(hours)
        if todo or due:
            back = close - (tr.DAYS_BACK + 3) * DAY
            (perps, again), (spot, again_spot) = self.flow(coin, cls, "perps"), self.flow(coin, cls, "spot")
            figures = tr.Figures(candles, since=since,
                                 captures={t: got[coin] for t, got in self.hourly.items() if coin in got},
                                 oi_usd=self.x.oi_usd(coin, back, close), paid=self.x.paid(coin, back, close),
                                 perps=perps, spot=spot)
            if not (again or again_spot):
                hours = [self._told(cls, h, figures) if h in due else h for h in hours]
            for t in todo:
                #: THE POSITIONS' LEVELS AS KEPT WHEN THE HOUR OPENED: at the close of the one before
                hour = tr.judged(cls, figures, daily, (self.levels.get(t - 2 * H) or {}).get(coin), t)
                usd = sum(float(k["v"] * k["c"]) for k in candles[-2 * tr.SHOWN_HOURS:] if t - DAY <= k["t"] < t)
                hours.append(dict(hour, again=again or again_spot, usd_24h=usd))
        self.markets[coin] = {"class": cls, "day_usd": tr.day_usd(daily), "last_ms": close,
                              "rsi": tr.divergence(candles, close), "hours": hours}

    def _due(self, hours: list) -> list:
        """The hours Binance did not answer for, asked again while they are among the last four."""
        return [h for h in hours if h.get("again") and h["t"] > self.close - tr.RECENT_HOURS * H]

    @staticmethod
    def _told(cls: str, hour: dict, figures: tr.Figures) -> dict:
        return dict(tr.with_flow(cls, hour, figures), again=False)

    def ask_again(self) -> None:
        """BINANCE ASKED AGAIN for the markets this run had no other reason to read."""
        for coin, m in self.markets.items():
            if coin in self.tried:
                continue
            due = self._due(m["hours"])
            if not due:
                continue
            (perps, again), (spot, again_spot) = self.flow(coin, m["class"], "perps"), self.flow(coin, m["class"], "spot")
            if again or again_spot:
                continue
            figures = tr.Figures(perps=perps, spot=spot)
            m["hours"] = [self._told(m["class"], h, figures) if h in due else h for h in m["hours"]]

    # -- the record ------------------------------------------------------------------------------------------------------------

    def _now(self, ctx: dict) -> dict:
        """The markets as `trending.ranked` reads them. A divergence is the last one seen; of a market tried and not read,
        none: it may have ended."""
        def price(coin, i):
            try:
                return float(ctx[coin][i])
            except (KeyError, TypeError, ValueError):
                return None
        return {c: dict(m, now=price(c, cap.MARK), oi_now=price(c, cap.OI),
                        rsi=m["rsi"] if m["last_ms"] == self.close or c not in self.tried else None)
                for c, m in self.markets.items()}

    def lists(self, ctx: dict, see: int) -> dict:
        now = self._now(ctx)
        return {cls: tr.ranked(cls, {c: m for c, m in now.items() if m["class"] == cls}, see) for cls in tr.CLASSES}

    def hours(self, ctx: dict, see: int, *, close_ms: "int | None", unread) -> dict:
        """`trending-hours.json`: the hours of the last 24, each as it stands at `see`; a market read in that time and
        quiet since too, for its `last_ms`. `close_ms`: the last close judged whole; `unread`: the markets to try again."""
        first, out = self.close - tr.SHOWN_HOURS * H, {}
        for c, m in self._now(ctx).items():
            hours = [h for h in m["hours"] if h["t"] > first]
            if hours or m["last_ms"] > first:
                out[c] = dict(self.markets[c], hours=[
                    dict(h, strength=tr.strength(m, h, see)[0], strip=tr.strip(h)) for h in hours])
        return {"v": 1, "close_ms": close_ms, "unread": sorted(set(unread)), "markets": out}


def _newest(x: Inputs) -> dict:
    got = x.capture()
    if not got or x.now() - got["t_ms"] > CAPTURE_MS:
        raise Stays(f"no capture for {CAPTURE_MS // 60_000} minutes")
    return got


def _scan(root, x: Inputs, line: dict) -> None:
    close = line["close_ms"]
    kept, shown = _load(root, HOURS), record(root)
    last = kept.get("close_ms")
    if last == close and shown.get("close_ms") == close:
        raise Stays("this close is judged already")
    newest = _newest(x)
    hourly = x.hourly(close - CAPTURES_MS, close)
    scan = Scan(x, close, kept, newest, hourly)
    #: EVERY CLOSE SINCE THE LAST ONE JUDGED WHOLE, 24 at most, each market from where a run cut left it; the first run
    #: fills them all
    closes = range(max(int(last or 0) + H, close - (tr.SHOWN_HOURS - 1) * H), close + H, H)
    order = choose(closes, newest=newest["ctx"], hourly=hourly, flow_hours=x.flow_hours(), stored=x.stored,
                   judged={c: m["last_ms"] for c, m in scan.markets.items()})
    line["chosen"] = len(order)
    #: THEN THOSE IN PLACE, whose divergence may have ended, and those the last run could not read
    order += [r["coin"] for rows in (shown.get("lists") or {}).values() for r in rows]
    order += [c for c in kept.get("unread") or () if float((newest["ctx"].get(c) or [0] * 5)[cap.DAY_NOTIONAL] or 0)
              >= READ_USD]
    line.update(tried=scan.tried, unread=scan.unread)           # the lists themselves: a run cut says how far it went
    try:
        for coin in dict.fromkeys(order):
            scan.read(coin)
        if scan.tried and len(scan.unread) == len(scan.tried):
            raise Stays("no market read")
        scan.ask_again()
        while True:
            ctx, see = _newest(x)["ctx"], min(x.now(), close + H - 1)
            lists = scan.lists(ctx, see)
            #: A MARKET THAT COMES IN BY AN OLDER HOUR IS READ TOO, so that no row says a divergence that has ended
            late = [r["coin"] for rows in lists.values() for r in rows
                    if scan.markets[r["coin"]]["last_ms"] < close and r["coin"] not in scan.tried]
            if not late:
                break
            for coin in late:
                scan.read(coin)
    except BaseException:
        #: STOPPED BEFORE ITS END, systemd's SIGTERM included: what it judged is kept, the close not said judged, and the
        #: markets still to try again with it
        if any(m["last_ms"] == close for m in scan.markets.values()):
            store.replace(root, HOURS, scan.hours(newest["ctx"], min(x.now(), close + H - 1), close_ms=last, unread=[
                *scan.unread, *(c for c in kept.get("unread") or () if c not in scan.unread
                                and (scan.markets.get(c) or {}).get("last_ms") != close)]))
        raise
    store.replace(root, HOURS, scan.hours(ctx, see, close_ms=close, unread=scan.unread))
    store.replace(root, RECORD, tr.record(lists, close_ms=close, written_ms=x.now()))
    line["rows"] = {cls: len(rows) for cls, rows in lists.items()}
    line["rings"], failed = {}, []
    try:
        _ring(root, scan._now(ctx), close, see, x.now(), line["rings"], failed)
    except Exception as exc:                            # noqa: BLE001 — the Home's record stands; the job says it failed
        failed.append(f"{type(exc).__name__}: {exc}")
    if failed:
        line["ring_failed"] = "; ".join(failed)[:300]


def _ring(root, markets: dict, close: int, see: int, now_ms: int, said: dict, failed: list) -> None:
    """WHAT TELEGRAM IS TO SAY OF THIS CLOSE, ALONE (`ring`), a message a class at most: a run that caught up several closes
    says none of the others, their hours kept for the bar. The messages are written before the hours: stopped between the
    two, the next run keeps them. One class's failure costs neither the other's message nor the hours."""
    kept = ring.roll(_load(root, RING_HOURS), markets, close, see)
    for cls in tr.CLASSES:
        try:
            mine = {c: m for c, m in markets.items() if m["class"] == cls}
            got = ring.message(kept, cls, mine, see, written_ms=now_ms)
            if got:
                store.write_ring(root, got)
            said[cls] = {"bar": kept["bars"][cls]["strength"],
                         "coins": [x["coin"] for x in (got, *got["also"])] if got else []}
        except Exception as exc:                        # noqa: BLE001 — said by the job
            failed.append(f"{cls}: {type(exc).__name__}: {exc}")
    store.replace(root, RING_HOURS, kept)


def run(root, x: Inputs) -> dict:
    """ONE SCAN, never two at once; its line in the runs log, written whatever stops it, returned too: `rows` when the
    record was written, else `stays`, why the one in place stays."""
    t0 = x.now()
    line = {"t_ms": t0, "close_ms": t0 // H * H}
    with store.run_lock(root, LOCK, retry_s=0) as mine:
        if not mine:
            return dict(line, stays="another scan in progress")
        try:
            _scan(root, x, line)
        except Stays as exc:
            line["stays"] = str(exc)
        except Late:
            line["stays"] = "out of time"
        except BaseException as exc:
            line["stays"] = f"{type(exc).__name__}: {exc}"[:300]
            raise
        finally:
            line.update(x.measures() or {})
            line.update(duration_s=round((x.now() - t0) / 1000, 1), notes=x.notes[:20])
            store.append(Path(root) / store.DIR / f"scan-runs-{store._day(t0)}.jsonl", line)
    return line
