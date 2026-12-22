"""WHAT WAS TRUE AT EACH TRADE'S FIRST FILL (epic history report, S2: HR-REQ-30 to HR-REQ-37, HR-REQ-67, HR-REQ-68) — one
module owns it: the market data each trade needs, read and kept in the account's folder, and each trade's eleven
dimension values (`profiles.DIMENSIONS`) from data that existed before its first fill, and its 1 % read.

- THE STORE, `history-context.json` in the account's folder (`account_history.folder`, kept atomically): per market its
  closed Daily and 4h candles (`candles.read`, from `BEFORE` bars before its oldest trade's first fill to now, never
  past the `SERVED` bars Hyperliquid serves), the hourly candles inside each losing trade (HR-REQ-68) — each by
  `candleSnapshot` requests of at most `CHUNK` bars, each chunk kept as read — and the market's funding rate of each trade's entry hour (`fundingHistory`, as
  `hypotheses_pass.funding_rows` reads it: one request a trade at most, its next `FUNDING_HOURS` hours with it). Closed
  data, kept for ever: a later pass reads only what a new trade needs.
- THE READS go through the caller's `read` — the relay's budgeted `_info` —, each within the caller's `warm` — the
  relay's `budget.warming`: stopped VIEW_ROOM short of the pages' share, a signed view's room never taken
  (`relay.Trading.insights_soon`); a refusal of the budget (`budget.Busy`, `Yielded`) stops every read after it, what
  was read kept: the values it leaves are PENDING, never « not read » (HR-REQ-32), finished at the next due pass. A read
  that fails otherwise: the values it would have given « not read » with its reason, read again at the next due pass.
- THE VALUES (the PRD's dimension table): market and side from the fills; holding time from opened to closed; entry
  hour and weekend from the first fill in UTC; size, the largest notional held (quantity × average entry along the
  fills) against the median of the account's trades closed before the first fill, from 5 of them; added while losing,
  an opening fill at a price on the loss side of the average entry so far; the Daily read, the Outlook's own
  `interpretation.market_state` at the first fill; the 4h read, `interpretation.state` on the closed 4h candles with
  `market_reading.trend`'s 4h piece and no volatility; the prior high or low, the first fill's price within 1 % of
  `levels.key_levels`' PDH or PWH, PDL or PWL, the nearer when both; funding, a long paying when its entry hour's rate is
  above Hyperliquid's base rate (0.00125 % an hour), a short when it is below zero. A dimension whose data does not
  reach the trade, or whose read failed, is « not read » with its reason (HR-REQ-32), never guessed.
- THE 1 % READ (HR-REQ-67, HR-REQ-68): a losing trade whose price had gone 1 % its way — the hourly high 1 % above its
  average entry for a long, the hourly low 1 % below for a short —, on hourly candles opened at or after its first fill
  and closed by its last; a losing trade with no such candle left out, the losing trades covered counted.
No look-ahead (HR-REQ-30): every candle read for a trade closed before its first fill, the entry hour's funding stamped
at that hour's start, and the trades closed before it. Nothing of S1's trades is changed here."""
from __future__ import annotations

import bisect
import contextlib
import time
from datetime import datetime, timezone
from decimal import Decimal as D

from openinterests.account import history as AH
from openinterests.account import profiles as P

FILE = "history-context.json"
H, H4, DAY = 3_600_000, 4 * 3_600_000, 86_400_000
STEP = {"1d": DAY, "4h": H4, "1h": H}
#: THE BARS HYPERLIQUID SERVES OF AN INTERVAL, the most recent, and in one request (`candleSnapshot`)
SERVED = 5000
#: THE BARS READ BEFORE A TRADE'S FIRST FILL: the product's trend reads its last 300 closed candles (`indicators.WINDOW`)
#: and its EMA 50 over them; a trade whose bars before it Hyperliquid no longer serves is « not read » on them
BEFORE = 320
#: A CANDLE REQUEST OF AT MOST THIS MANY BARS: its weight 20 + 17 = 37 (`candles.weight`), under the warm reads' share
#: (`budget.warming`: PAGES − VIEW_ROOM = 40) — a heavier one would never be admitted there
CHUNK = 1000
#: AN ENTRY HOUR'S FUNDING READ WITH THE NEXT HOURS: one request a trade at most, fewer when trades are near
FUNDING_HOURS = 24
#: A REFUSAL THAT NAMES NO WAIT, WAITED THIS LONG BEFORE THE SAME READ IS SENT AGAIN (`read`'s patience)
WAIT_FLOOR_S = 1.0
#: AN HOUR'S FUNDING ROW TAKEN AS NEVER SERVED ONLY THIS LONG AFTER IT BEGAN (`insights.SETTLE_MS`, the Journal's)
SETTLE_MS = 300_000
#: HYPERLIQUID'S BASE INTEREST, AN HOUR (DIM-11): a long pays above it
BASE_RATE = D("0.0000125")
#: WITHIN 1 % OF A PRIOR HIGH OR LOW (DIM-10); 1 % THEIR WAY (HR-REQ-66)
NEAR, GONE = D("0.01"), D("0.01")
#: SIZE AGAINST THE MEDIAN OF THE TRADES CLOSED BEFORE, FROM THIS MANY (DIM-6)
SIZE_FROM = 5
LARGE, SMALL = D("1.5"), D("0.5")
#: THE CONTEXT OF A PASS: every value read or final; a read failed (« not read », read again at the next due pass); the
#: budget refused a read (values pending)
COMPLETE, PARTIAL, PENDING = "complete", "partial", "pending"
NOT_READ = P.NOT_READ
#: A DEPLOYED MARKET'S TYPE UNREAD (no capture, or one without categories): its Daily and 4h not read, read again
CATEGORIES_NOT_READ = "market categories not read"


def key(trade) -> str:
    """A trade's key: its market, its first fill and its last."""
    return f"{trade['coin']}@{trade['opened_ms']}-{trade['closed_ms']}"


def _busy(exc) -> bool:
    """A refusal of the request budget (`orders.budget.Busy`, `Yielded`, `RateLimited`), known by its class's name: this
    module imports nothing of the signed trading (`tests/test_orders_actions.py`)."""
    return any(c.__name__ == "Busy" for c in type(exc).__mro__)


class _Reader:
    """The pass's reads through `read`: a refusal of our own budget (`Yielded`, `Busy`; never Hyperliquid's 429,
    `RateLimited`) waited out while the pass's `patience` lasts (READS
    WAIT, the PRD's seams: the seconds it names, at least `WAIT_FLOOR_S`, never past the patience), the same body sent
    again; past it, the refusal stops every read after it (`stopped`, its reason); the last failure kept to say why a
    read failed."""

    def __init__(self, read, warm=None, *, patience: float = 0.0, sleep=None, clock=None):
        self.read, self.stopped, self.error, self.count = read, None, None, 0
        #: WHAT A STOP THAT IS NOT A FAILURE KEEPS BEFORE IT GOES ON (`read`: the chunks read so far)
        self.on_stop = None
        self.warm = warm or contextlib.nullcontext
        self.sleep, self.clock = sleep or time.sleep, clock or time.monotonic
        self.until = self.clock() + patience if patience > 0 else None

    def __call__(self, body):
        if self.stopped is not None:
            raise _Stopped(self.stopped)
        self.count += 1
        while True:
            self.error = None
            try:
                #: A WARM READ (`budget.warming`, given by the relay): stopped VIEW_ROOM short of the pages' share, so
                #: that a signed view keeps its room while an account's context catches up
                with self.warm():
                    return self.read(body)
            except Exception as exc:                    # noqa: BLE001 — said, then raised as it was
                self.error = exc
                if _busy(exc):
                    #: HYPERLIQUID'S OWN 429 (`RateLimited`) NEVER WAITED FOR: a resend would answer 429 again and hold
                    #: every account's entries and pages back (`budget.hot`) — the pass stops, the next view continues
                    hl_429 = any(c.__name__ == "RateLimited" for c in type(exc).__mro__)
                    left = self.until - self.clock() if self.until is not None and not hl_429 else 0
                    if left > 0:
                        self.sleep(min(left, max(WAIT_FLOOR_S, getattr(exc, "seconds", 0) or 0)))
                        continue
                    self.stopped = f"{type(exc).__name__}: {exc}"
                raise
            except BaseException:
                #: A STOP THAT IS NOT A FAILURE (the night's refusal, `coach.night.Incomplete`; Fable's third read of
                #: #1825: the store written only after every read, each chunk read was lost and an account whose context
                #: needs more than one night's room never finished): the chunks read kept, then it goes on as it was
                if self.on_stop is not None:
                    self.on_stop()
                raise

    def why(self, exc) -> str:
        """The reason a read failed: the reader's own failure, else what the caller raised (an answer refused)."""
        got = self.error if self.error is not None else exc
        return f"{type(got).__name__}: {got}"


class _Stopped(Exception):
    pass


# -- the store ----------------------------------------------------------------------------------------------------

def _rows(candles: list) -> list:
    return [[k["t"], str(k["o"]), str(k["h"]), str(k["l"]), str(k["c"]), str(k["v"])] for k in candles]


def _candles(rows) -> list:
    return [{"t": int(r[0]), "o": D(r[1]), "h": D(r[2]), "l": D(r[3]), "c": D(r[4]), "v": D(r[5])} for r in rows or ()]


def load(root, net: str) -> dict:
    got = AH._load(AH.folder(root, net) / FILE, {})
    return {"candles": got.get("candles") or {}, "hours": got.get("hours") or {}, "funding": got.get("funding") or {},
            "hours_on": got.get("hours_on") or {}}


def _earliest(interval: str, now_ms: int) -> int:
    """The oldest bar of `interval` Hyperliquid still serves at `now_ms`."""
    step = STEP[interval]
    return (now_ms // step - SERVED + 1) * step


def _need(interval: str, first_ms: int) -> int:
    """The first bar a trade opened at `first_ms` needs."""
    step = STEP[interval]
    return (first_ms // step - BEFORE) * step


def covers(kept: "dict | None", interval: str, first_ms: int) -> bool:
    return bool(kept) and kept["from_ms"] <= _need(interval, first_ms) and kept["to_ms"] >= first_ms


def _one_hour_inside(trade) -> bool:
    start = -(-trade["opened_ms"] // H) * H
    return start + H <= trade["closed_ms"] + 1


def _first(trade) -> int:
    return int(trade["opened_ms"])


def losing(trade) -> bool:
    return trade.get("net_usd") is not None and trade["net_usd"] < 0


# -- the reads ----------------------------------------------------------------------------------------------------

def read(root, net: str, trades: list, *, now_ms: int, read, warm=None, patience: float = 0.0, sleep=None,
         clock=None) -> dict:
    """WHAT THE TRADES NEED, READ AND KEPT: `{store, missing: {what: (PENDING | "failed", reason)}, reads, stopped}`, `what`
    `("candles", coin, interval)`, `("funding", coin, hour_ms)` or `("hours", trade key)`; the store written whenever a
    read added to it. `warm`: the context each read is made within (the relay's `budget.warming`). `patience`: the
    seconds the pass waits out the budget's refusals, one read at a time (`sleep`, `clock`: time's by default); 0, the
    first refusal stops it (pending, the next pass continues)."""
    from openinterests.ideas import hypotheses_pass
    from openinterests.market import candles as cd
    store = load(root, net)
    reader = _Reader(read, warm, patience=patience, sleep=sleep, clock=clock)
    missing, changed = {}, [False]

    def keep() -> None:
        """The store as read so far (each chunk kept as read, its end the store's `to_ms`): its file only."""
        if changed[0]:
            AH._keep(AH.folder(root, net) / FILE, store)
    reader.on_stop = keep

    def stop(what, exc) -> None:
        if reader.stopped is not None:
            missing[what] = (PENDING, reader.stopped)
        else:
            missing[what] = ("failed", reader.why(exc))

    by_coin = {}
    for t in trades:
        by_coin.setdefault(t["coin"], []).append(t)
    coins = sorted(by_coin, key=lambda c: (-len(by_coin[c]), c))
    # the Daily and 4h candles of each market, from BEFORE bars before its oldest trade to now
    for coin in coins:
        for interval in ("1d", "4h"):
            what = ("candles", coin, interval)
            mine = store["candles"].setdefault(coin, {})
            kept = mine.get(interval)
            earliest = _earliest(interval, now_ms)
            todo = [t for t in by_coin[coin] if not covers(kept, interval, _first(t))
                    and _need(interval, _first(t)) >= earliest]
            if not todo:
                continue
            if reader.stopped is not None:
                missing[what] = (PENDING, reader.stopped)
                continue
            step = STEP[interval]
            need = min(_need(interval, _first(t)) for t in todo)
            on = kept and need >= kept["from_ms"] and kept["to_ms"] // step * step >= earliest
            if on:                                      # read on from the bar not closed or not read at `to_ms`
                start, rows, since = kept["to_ms"] // step * step, _candles(kept["rows"]), kept["from_ms"]
            else:
                start, rows, since = need, [], need
            merged = {k["t"]: k for k in rows}
            #: BY CHUNKS OF AT MOST `CHUNK` BARS, each kept as read (its end the store's `to_ms`): a refusal mid-way
            #: keeps the chunks read, and the next pass reads on from the last one's end
            while start < now_ms:
                end = min(start + CHUNK * step, now_ms)
                try:
                    got = cd.read(coin, interval, start, end, post=reader, pacer=None)
                except Exception as exc:                # noqa: BLE001 — « not read », or pending, with its reason
                    stop(what, exc)
                    break
                merged.update({k["t"]: k for k in got})
                mine[interval] = {"rows": _rows(sorted(merged.values(), key=lambda k: k["t"])),
                                  "from_ms": since, "to_ms": end}
                changed[0] = True
                start = end
    # each trade's entry hour's funding rate
    for coin in coins:
        kept = store["funding"].setdefault(coin, {})
        hours = sorted({_first(t) // H * H for t in by_coin[coin]} - {int(h) for h in kept})
        failed = None
        while hours:
            h = hours[0]
            what = ("funding", coin, h)
            if reader.stopped is not None or failed is not None:
                for x in hours:
                    missing[("funding", coin, x)] = (PENDING, reader.stopped) if reader.stopped is not None \
                        else ("failed", failed)
                break
            end = h + FUNDING_HOURS * H - 1
            try:
                rates = hypotheses_pass.funding_rows(coin, h, end, post=reader, pacer=None)
            except Exception as exc:                    # noqa: BLE001 — « not read », or pending, with its reason
                stop(what, exc)
                if reader.stopped is None:
                    failed = missing[what][1]
                hours = hours[1:]
                continue
            done = [x for x in hours if x <= end]
            for x in done:
                if rates.get(x) is not None:
                    kept[str(x)] = str(rates[x])
                elif x < now_ms - SETTLE_MS:
                    kept[str(x)] = None                 # settled, no row: none for good
                else:
                    #: AN HOUR TOO YOUNG FOR ITS ROW TO BE SURE: unkept, pending — the next due pass reads it again
                    missing[("funding", coin, x)] = (PENDING, "the entry hour's funding not served yet")
            hours = [x for x in hours if x > end]
            changed[0] = True
    # the hourly candles inside each losing trade
    earliest = _earliest("1h", now_ms)
    for t in sorted((t for t in trades if losing(t)), key=lambda t: -t["closed_ms"]):
        k = key(t)
        if k in store["hours"] or not _one_hour_inside(t) or -(-_first(t) // H) * H < earliest:
            continue
        what = ("hours", k)
        if reader.stopped is not None:
            missing[what] = (PENDING, reader.stopped)
            continue
        #: BY CHUNKS TOO: the chunks read kept in `hours_on` until the trade's last hour is read
        part = store["hours_on"].get(k) or {"rows": [], "to_ms": -(-_first(t) // H) * H}
        start, last = part["to_ms"], t["closed_ms"] + 1
        while start < last:
            end = min(start + CHUNK * H, last)
            try:
                got = cd.read(t["coin"], "1h", start, end, post=reader, pacer=None)
            except Exception as exc:                    # noqa: BLE001 — « not read », or pending, with its reason
                stop(what, exc)
                break
            part = {"rows": part["rows"] + _rows(got), "to_ms": end}
            store["hours_on"][k] = part
            changed[0] = True
            start = end
        if start >= last:
            store["hours"][k] = store["hours_on"].pop(k, part)["rows"]
            changed[0] = True
    if changed[0]:
        AH._keep(AH.folder(root, net) / FILE, store)
    return {"store": store, "missing": missing, "reads": reader.count, "stopped": reader.stopped}


# -- the values ---------------------------------------------------------------------------------------------------

def _hold(t) -> str:
    """DIM-3, ITS HOLDING TIME: the days split in two (pre-order review PRD, revision 4, slice 0; Vincent, 2026-12-18:
    « Les trades qui durent moins d'une heure sont des perdants. Les gagnants durent plusieurs jours. »); the hours in
    one (Vincent, 2026-12-18: « il manque une catégorie pour Over 4H et under 24h... A mon avis mets à jour le 1-4h pour
    faire 1-24h »)."""
    minutes = (t["closed_ms"] - t["opened_ms"]) // 60_000
    return "Under 1h" if minutes < 60 else "1–24h" if minutes < 1440 else "1–3 days" if minutes < 3 * 1440 \
        else "Over 3 days"


def _hour(h: int) -> str:
    return "Opened 00–08 UTC" if h < 8 else "Opened 08–13 UTC" if h < 13 else "Opened 13–21 UTC" if h < 21 \
        else "Opened 21–24 UTC"


def _walk(t) -> tuple:
    """`(largest notional held, added while losing)` along the trade's fills: quantity × average entry, and an opening
    fill after the first at a price on the loss side of the average entry so far."""
    sign = 1 if t["side"] == "Long" else -1
    held, avg, most, added = D(0), D(0), D(0), False
    for i, x in enumerate(t["fills"]):
        start = D(str(x["startPosition"]))
        end = start + (D(str(x["sz"])) if x["side"] == "B" else -D(str(x["sz"])))
        opening = max(D(0), max(sign * end, D(0)) - max(sign * start, D(0)))
        closing = max(D(0), max(sign * start, D(0)) - max(sign * end, D(0)))
        px = D(str(x["px"]))
        if opening:
            if i and held and (px - avg) * sign < 0:
                added = True
            avg = (avg * held + px * opening) / (held + opening)
            held += opening
        held -= min(closing, held)
        most = max(most, held * avg)
    return most, added


def _median(xs: list) -> D:
    n = len(xs)
    return xs[n // 2] if n % 2 else (xs[n // 2 - 1] + xs[n // 2]) / 2


def sessions_of(coin: str, categories: dict) -> "bool | None":
    """The Outlook's `sessions` for a market (`interpretation.outlook`): its class from Hyperliquid's type
    (`capture.category_of`); a type it does not read, None."""
    from openinterests.market import capture, interpretation
    cls = interpretation.CLASS_OF.get(capture.category_of(coin, categories or {}))
    return None if cls is None else cls in interpretation.SESSIONS


class _Market:
    """One market's kept candles, as Decimals, read once per pass."""

    def __init__(self, store, coin):
        got = store["candles"].get(coin) or {}
        self.kept = {iv: got.get(iv) for iv in ("1d", "4h")}
        self.rows = {iv: _candles((got.get(iv) or {}).get("rows")) for iv in ("1d", "4h")}
        self.t = {iv: [k["t"] for k in self.rows[iv]] for iv in ("1d", "4h")}
        self.daily_memo = {}

    def before(self, interval: str, at_ms: int) -> list:
        """The candles opened before `at_ms` (the callers keep the closed ones)."""
        return self.rows[interval][:bisect.bisect_left(self.t[interval], at_ms)]


def _state_names(t, market: _Market, sessions, at: int) -> dict:
    """DIM-8 and DIM-9: `{dim: (short name | None, reason | None)}`."""
    from openinterests.market import interpretation, market_reading
    out = {}
    side = t["side"]
    closed_at = at // H * H
    # the Daily: the Outlook's own state at the first fill
    memo = market.daily_memo.get(closed_at)
    if memo is None:
        memo = market.daily_memo[closed_at] = interpretation.market_state(
            t["coin"], market.before("1d", at), at_ms=at, sessions=sessions)
    st = memo
    out["daily"] = (None, st.get("why") or NOT_READ) if st["state"] == interpretation.NOT_READ \
        else (P.trend_name(st["state"], side, "1D"), None)
    # the 4h: the same rules on the closed 4h candles, no volatility
    four = [k for k in market.before("4h", at) if k["t"] + H4 <= closed_at][-interpretation.DAYS:]
    last = closed_at // H4 * H4 - H4
    if not four or four[-1]["t"] != last:
        out["h4"] = (None, "the 4h candle closed before the first fill not kept")
    else:
        piece = market_reading.trend("Daily not read here", four, at_ms=at)["4h"]
        st4 = interpretation.state(four, H4, piece, sessions=sessions, vol=None)
        out["h4"] = (None, st4.get("why") or NOT_READ) if st4["state"] == interpretation.NOT_READ \
            else (P.trend_name(st4["state"], side, "4h"), None)
    return out


def prior_levels(daily: list, *, at_ms: int) -> dict:
    """{PDH, PDL, PWH, PWL: Decimal}: the high and low of the UTC day and of the ISO week before the ones holding `at_ms`,
    from closed Daily candles; a period the candles do not cover from its start left out. The chart's key levels'
    (`ideas.strategies.levels.key_levels`) Daily and Weekly, computed here: no account module imports the strategies'
    package (`tests/test_strategies_guard.py`); `tests/test_history_profiles.py` holds the two equal."""
    closed = [k for k in daily if k["t"] + DAY <= at_ms]
    day = at_ms // DAY * DAY
    week = day - datetime.fromtimestamp(day / 1000, timezone.utc).weekday() * DAY
    out = {}
    for start, prev_start, high, low in ((day, day - DAY, "PDH", "PDL"), (week, week - 7 * DAY, "PWH", "PWL")):
        prev = [k for k in closed if prev_start <= k["t"] < start]
        if not prev or prev[0]["t"] > prev_start:
            continue
        hi = max(prev, key=lambda k: (k["h"], -k["t"]))["h"]
        lo = min(prev, key=lambda k: (k["l"], k["t"]))["l"]
        out[high], out[low] = D(str(hi)), D(str(lo))
    return out


def _prior(t, market: _Market, at: int) -> tuple:
    """DIM-10: the first fill's price within 1 % of PDH or PWH (« Near prior high ») or PDL or PWL (« Near prior low »),
    the nearer when both; else « Away from levels » — the four levels covered by the Daily candles, else not read."""
    got = prior_levels(market.before("1d", at), at_ms=at)
    if not all(n in got for n in ("PDH", "PDL", "PWH", "PWL")):
        return None, "the prior day and week not covered by the Daily candles"
    px = D(str(t["fills"][0]["px"]))
    near = sorted((abs(px - lv) / lv, "Near prior high" if n in ("PDH", "PWH") else "Near prior low")
                  for n, lv in got.items() if n in ("PDH", "PDL", "PWH", "PWL") and lv and abs(px - lv) <= lv * NEAR)
    return (near[0][1] if near else "Away from levels"), None


def tag(trades: list, got: dict, *, now_ms: int, categories: "dict | None" = None) -> dict:
    """EACH TRADE'S ELEVEN VALUES (HR-REQ-31): `{key: {"values": {dim: short name | None}, "not_read": {dim: reason},
    "pending": [dims]}}` from `read`'s answer `got` — a value None is not read (its reason) or pending (not yet read)."""
    store, missing = got["store"], got["missing"]
    markets, sessions = {}, {}
    closes = sorted(trades, key=lambda t: t["closed_ms"])
    walked = {id(t): _walk(t) for t in trades}
    done, j = [], 0
    out = {}
    for t in sorted(trades, key=lambda t: (t["opened_ms"], t["closed_ms"])):
        at, coin = _first(t), t["coin"]
        while j < len(closes) and closes[j]["closed_ms"] < at:
            bisect.insort(done, walked[id(closes[j])][0])
            j += 1
        values, why, pending = {}, {}, []

        def put(dim, value, reason=None):
            values[dim] = value
            if value is None:
                if reason == PENDING:
                    pending.append(dim)
                else:
                    why[dim] = reason or NOT_READ
        opened = datetime.fromtimestamp(at / 1000, timezone.utc)
        put("market", coin)
        put("side", "Longs" if t["side"] == "Long" else "Shorts")
        put("hold", _hold(t))
        put("hour", _hour(opened.hour))
        put("weekend", "Weekend" if opened.weekday() >= 5 else "Weekday")
        most, added = walked[id(t)]
        if len(done) >= SIZE_FROM:
            med = _median(done)
            put("size", "Large size" if most > med * LARGE else "Small size" if most < med * SMALL else "Usual size")
        else:
            put("size", None, f"fewer than {SIZE_FROM} trades closed before its first fill")
        put("added", "Added to losers" if added else "No adds to losers")
        # the market's candles
        if coin not in markets:
            markets[coin], sessions[coin] = _Market(store, coin), sessions_of(coin, categories)
        market = markets[coin]

        def absent(interval) -> str:
            if _need(interval, at) < _earliest(interval, now_ms):
                return f"before the {interval} candles' reach"
            state, reason = missing.get(("candles", coin, interval), ("failed", f"{interval} candles not read"))
            return PENDING if state == PENDING else reason
        daily_ok, four_ok = covers(market.kept["1d"], "1d", at), covers(market.kept["4h"], "4h", at)
        if sessions[coin] is None:
            unread = missing.get(("categories", coin))
            for dim in ("daily", "h4"):
                put(dim, None, unread[1] if unread else "the market's type is not one the Outlook reads")
        else:
            states = _state_names(t, market, sessions[coin], at) if daily_ok or four_ok else {}
            put("daily", *(states["daily"] if daily_ok else (None, absent("1d"))))
            put("h4", *(states["h4"] if four_ok else (None, absent("4h"))))
        put("prior", *(_prior(t, market, at) if daily_ok else (None, absent("1d"))))
        # the entry hour's funding
        hour = at // H * H
        rates = store["funding"].get(coin) or {}
        if str(hour) in rates:
            rate = rates[str(hour)]
            if rate is None:
                put("funding", None, "no funding rate for the entry hour")
            else:
                pays = D(rate) > BASE_RATE if t["side"] == "Long" else D(rate) < 0
                put("funding", "Paying funding" if pays else "No funding paid")
        else:
            state, reason = missing.get(("funding", coin, hour), ("failed", "funding not read"))
            put("funding", None, PENDING if state == PENDING else reason)
        out[key(t)] = {"values": values, "not_read": why, "pending": pending,
                       "target_near": target_near(t, market, at) if daily_ok else None}
    return out


#: THE ATR OF A DAY'S MOVE (pre-order review G1, AD-82): Wilder's 14 on the closed Daily candles, at most the map's
#: window (`preorder.map`'s `indicators.WINDOW`)
ATR_N = 14


def target_near(t, market: _Market, at: int) -> "bool | None":
    """« TARGET UNDER A DAY'S MOVE » (pre-order review G1's set, AD-82, PO-REQ-83): the trade's target known
    (`insights.targets`) and |target − average entry| under the ATR 14 1D of the Daily candles closed before its first
    fill, as the ticket's horizon reads it (`market.horizon`); the target not known or the candles too few: None, never
    in the set. Not one of the eleven dimensions: What costs and What pays are unchanged."""
    from openinterests.ideas import indicators
    if t.get("target_status") != "known" or t.get("target") is None or t.get("entry") is None:
        return None
    closed = [k for k in market.before("1d", at) if k["t"] + DAY <= at][-indicators.WINDOW:]
    if len(closed) < ATR_N + 1:
        return None
    return abs(D(str(t["target"])) - D(str(t["entry"]))) < indicators.atr_last(closed, ATR_N)


def one_percent(trades: list, got: dict, *, now_ms: int) -> dict:
    """THE 1 % READ (HR-REQ-67, HR-REQ-68): `{losing, covered, gone, dollars, trades, pending}` — the losing trades, those
    covered by at least one hourly candle opened at or after the first fill and closed by the last, those whose price
    had gone 1 % their way on such a candle, their net together and their keys; `pending` the losing trades whose
    hourly read waits on the budget."""
    store, missing = got["store"], got["missing"]
    lost = [t for t in trades if losing(t)]
    covered, gone, pending = 0, [], 0
    for t in lost:
        rows = store["hours"].get(key(t))
        if rows is None:
            pending += missing.get(("hours", key(t)), ("",))[0] == PENDING
            continue
        inside = [k for k in _candles(rows) if k["t"] >= t["opened_ms"] and k["t"] + H <= t["closed_ms"] + 1]
        if not inside:
            continue
        covered += 1
        entry = t["entry"]
        went = max(k["h"] for k in inside) >= entry * (1 + GONE) if t["side"] == "Long" \
            else min(k["l"] for k in inside) <= entry * (1 - GONE)
        if went:
            gone.append(t)
    return {"losing": len(lost), "covered": covered, "gone": len(gone),
            "dollars": sum((t["net_usd"] for t in gone), D(0)),
            "trades": [key(t) for t in sorted(gone, key=lambda t: t["closed_ms"])], "pending": pending}


def holds_profiles(got: dict) -> bool:
    """A VALUE THE PROFILES REST ON PENDING — a market's candles or an entry hour's funding —: no profile formed from a
    part. The hours of the 1 % read never hold them back (their pending counted in `one_percent`)."""
    return any(s == PENDING and what[0] in ("candles", "funding") for what, (s, _r) in got["missing"].items())


def status(got: dict) -> tuple:
    """`(COMPLETE | PARTIAL | PENDING, reasons)`: the pass's context."""
    states = {s for s, _r in got["missing"].values()}
    reasons = sorted({r for _s, r in got["missing"].values() if r})
    return (PENDING if PENDING in states else PARTIAL if states else COMPLETE), reasons
