"""THE MARKET HOURS OF AN UNDERLYING (epic-pre-order-review, technical design 2.5.0, AD-92; PRD 4.5 « Sources », 15:
« Market hours: the US cash session, HIP-3 underlyings' closes and holidays »). A builder's perp on Hyperliquid (a stock,
an index, a commodity) trades every hour, but its underlying does not: over a weekend or a holiday its oracle stands
still and the perp reopens on a gap; before the US cash open a stop sized on quiet hours meets the open's range.

Three kinds of hours, each named by Hyperliquid's class through the product's one rule (`interpretation.CLASS_OF`,
`interpretation.SESSIONS`):
- US_CASH (Stocks, indices included): the NYSE's regular session, 09:30 to 16:00 America/New_York, Monday to Friday,
  without its holidays, closing at 13:00 on its early closes;
- FUTURES (Commodities): the CME's energy and metals week, each trading day from 18:00 the evening before to 17:00
  New York (the daily pause between), Sunday evening to Friday, without its full closures;
- FX: Sunday 17:00 to Friday 17:00 New York, each day from 17:00 to 17:00.

The holidays are written for 2026 and 2027 as the exchanges publish them (NYSE, « Holidays and Trading Hours »; CME
Group, « Holiday calendar »). Outside those years the calendar is not covered (`covered`): a fact reading it is not
read, never silent; the list is written again each December.

A « long close » is a close followed by more than a day without a session: the weekend's, or a holiday's eve. A
weeknight is no long close. Pure: no clock, no file, no network; every instant is in UTC milliseconds."""
from __future__ import annotations

from bisect import bisect_right
from datetime import date, datetime, time, timedelta, timezone
from functools import lru_cache
from zoneinfo import ZoneInfo

NY = ZoneInfo("America/New_York")
US_CASH, FUTURES, FX = "us_cash", "futures", "fx"
#: A STOCK LISTED OUTSIDE THE US (Seoul, Hong Kong): its hours are not in this calendar, G7 and G9 not applicable
ABROAD = "abroad"
#: THE KIND OF HOURS OF EACH CLASS WITH SESSIONS (`interpretation.SESSIONS`, held equal by a test)
KIND_OF = {"Stocks": US_CASH, "Commodities": FUTURES, "FX": FX}
#: BINANCE'S UNDERLYING TYPE OF A US SHARE (`binance_usdm.json`'s proofs): any other equity type is a listing abroad
#: (KR_EQUITY for SK Hynix, Samsung, Hyundai; HK_EQUITY for MiniMax, Zhipu; CN_EQUITY for CXMT, Unitree), as are the
#: listings named outside the US
US_EQUITY = "EQUITY"
ABROAD_LISTINGS = ("HKEX:", "KRX:", "SSE:", "SZSE:")
#: THE BUILDERS' ASIAN LISTINGS BY NAME (after the dex): the `io:` dex's have no proof (relecteur, 2026-12-20); a new
#: one joins here
ABROAD_NAMES = frozenset(("SKHX", "SMSN", "HYUNDAI", "MINIMAX", "ZHIPU", "TCNT", "XIAOMI"))


def hours_of(market_class: "str | None", coin: str, proof: "dict | None") -> "str | None":
    """The kind of hours of a market: its class's (`KIND_OF`), but a stock listed abroad is `ABROAD`: its listing proof
    (`binance_usdm.json`'s `markets.proofs[coin]`) names it, or its name is in `ABROAD_NAMES`; another stock is read as
    US-listed, as Hyperliquid's builders list them. None: no session (Crypto), no class, or the class not read."""
    kind = KIND_OF.get(market_class)
    if kind != US_CASH:
        return kind
    if coin.split(":", 1)[-1] in ABROAD_NAMES:
        return ABROAD
    b, h = (proof or {}).get("binance") or {}, (proof or {}).get("hyperliquid") or {}
    kind_of_share = str(b.get("underlyingType") or "")
    if (kind_of_share.endswith("EQUITY") and kind_of_share != US_EQUITY) \
            or str(h.get("listing") or "").startswith(ABROAD_LISTINGS):
        return ABROAD
    return kind
#: THE NYSE'S HOLIDAYS AND EARLY CLOSES (13:00), 2026 AND 2027 (a holiday on a Saturday is observed the Friday before,
#: but for New Year's Day; on a Sunday, the Monday after)
NYSE_HOLIDAYS = frozenset(date.fromisoformat(d) for d in (
    "2026-01-01", "2026-01-19", "2026-02-16", "2026-04-03", "2026-05-25", "2026-06-19", "2026-07-03", "2026-09-07",
    "2026-11-26", "2026-12-25",
    "2027-01-01", "2027-01-18", "2027-02-15", "2027-03-26", "2027-05-31", "2027-06-18", "2027-07-05", "2027-09-06",
    "2027-11-25", "2027-12-24"))
NYSE_EARLY = frozenset(date.fromisoformat(d) for d in ("2026-11-27", "2026-12-24", "2027-11-26"))
#: THE CME'S FULL CLOSURES OF ITS ENERGY AND METALS (its other holidays halt early and reopen at 18:00: no day lost).
#: A LIMIT: its early halts (the Friday after Thanksgiving, Christmas Eve) are not written: those two afternoons a
#: year, a commodity's « Closes in » counts to 17:00
CME_CLOSED = frozenset(date.fromisoformat(d) for d in (
    "2026-01-01", "2026-04-03", "2026-12-25", "2027-01-01", "2027-03-26", "2027-12-24"))
#: THE YEARS WRITTEN: an instant is covered when the next week stays inside them
FIRST_DAY, LAST_DAY = date(2026, 1, 1), date(2027, 12, 31)
WEEK_MS = 7 * 86_400_000
#: A CLOSE FOLLOWED BY MORE THAN THIS WITHOUT A SESSION IS A LONG CLOSE (a weekend, a holiday's eve)
LONG_GAP_MS = 86_400_000


def _ms(day: date, at: time) -> int:
    return int(datetime.combine(day, at, tzinfo=NY).timestamp() * 1000)


def _days():
    d = FIRST_DAY - timedelta(days=7)
    while d <= LAST_DAY + timedelta(days=7):
        yield d
        d += timedelta(days=1)


def _trading(kind: str, d: date) -> bool:
    if d.weekday() >= 5 or d < FIRST_DAY or d > LAST_DAY:
        #: OUTSIDE THE YEARS WRITTEN, the weekdays only: `covered` keeps every reader away from them
        return d.weekday() < 5
    if kind == US_CASH:
        return d not in NYSE_HOLIDAYS
    if kind == FUTURES:
        return d not in CME_CLOSED
    return True


@lru_cache(maxsize=4)
def intervals(kind: str) -> tuple:
    """`((open_ms, close_ms), …)` of every session of `kind` in the years written, in order."""
    if kind not in (US_CASH, FUTURES, FX):
        raise ValueError(f"unknown hours: {kind!r}")
    out = []
    for d in _days():
        if not _trading(kind, d):
            continue
        if kind == US_CASH:
            close = time(13, 0) if d in NYSE_EARLY else time(16, 0)
            out.append((_ms(d, time(9, 30)), _ms(d, close)))
        else:
            #: THE TRADING DAY OPENS THE EVENING BEFORE (18:00 futures, 17:00 FX) AND CLOSES AT 17:00
            start = time(18, 0) if kind == FUTURES else time(17, 0)
            out.append((_ms(d - timedelta(days=1), start), _ms(d, time(17, 0))))
    return tuple(out)


def kind_of(market_class: "str | None") -> "str | None":
    """The hours of a class (`interpretation.CLASS_OF`'s word); None for a class with no session, Crypto."""
    return KIND_OF.get(market_class)


def covered(at_ms: int) -> bool:
    """Whether the calendar holds `at_ms` and the week after it."""
    first = _ms(FIRST_DAY, time(0, 0))
    last = int(datetime.combine(LAST_DAY + timedelta(days=1), time(0, 0), tzinfo=timezone.utc).timestamp() * 1000)
    return first <= at_ms and at_ms + WEEK_MS < last


def _at(kind: str, at_ms: int) -> int:
    """The index of the last session opened at or before `at_ms` (−1 before the first)."""
    return bisect_right([o for o, _c in intervals(kind)], at_ms) - 1


def in_session(kind: str, at_ms: int) -> bool:
    i = _at(kind, at_ms)
    return i >= 0 and at_ms < intervals(kind)[i][1]


def session_start_after(kind: str, at_ms: int) -> "int | None":
    """The first session's open after `at_ms` (strictly)."""
    xs = intervals(kind)
    i = _at(kind, at_ms) + 1
    return xs[i][0] if i < len(xs) else None


def _long(kind: str, i: int) -> bool:
    xs = intervals(kind)
    return i + 1 < len(xs) and xs[i + 1][0] - xs[i][1] > LONG_GAP_MS


def closed_long(kind: str, at_ms: int) -> bool:
    """Whether `at_ms` falls inside a long close (a weekend, a holiday), never a weeknight's."""
    i = _at(kind, at_ms)
    return i >= 0 and at_ms >= intervals(kind)[i][1] and _long(kind, i)


def next_long_close(kind: str, at_ms: int) -> "int | None":
    """The next long close at or after `at_ms`: the close of the last session before the next weekend or holiday."""
    xs = intervals(kind)
    i = max(_at(kind, at_ms), 0)
    if i < len(xs) and xs[i][1] < at_ms:
        i += 1
    while i < len(xs):
        if _long(kind, i):
            return xs[i][1]
        i += 1
    return None


def overlaps(kind: str, open_ms: int, close_ms: int) -> bool:
    """Whether a candle `[open_ms, close_ms)` overlaps a session of `kind` (the US-session hours, AD-93)."""
    i = _at(kind, close_ms - 1)
    return i >= 0 and intervals(kind)[i][1] > open_ms
