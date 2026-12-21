"""THE WEEK'S QUESTION ON TELEGRAM (99-pre-order-review-s5, screen 3 « Screen 3 redrawn on Telegram », Vincent
2026-12-20: « Oui je valide », with « Open journal » and « Change answer » kept until the next question; technical
design 2.6.0, AD-107 to AD-109): one message per proposal of the night (`coach.versions._proposals`), sent by spotting's
run on Monday, answered by a press the approval service reads.

- THE TEXT (`text`), one pure function for the message sent and every edit of it, in the bot's HTML: « Review ·
  <title> » in bold, a blank line, « Your last: <coin> <side>, <Mon D>, <R> » and one to three lines of the values the
  rule read on that trade (`RENDER`, 99-pre-order-review-s5 `metric/rows.py`, Vincent 2026-12-21: « oui je
  valide. »; any value missing, the former line of `TABLE`), a blank line, the kept effect, the wins and counts, the
  source and its first day, the observed gap; a blank line; then the question in bold, or the answer's line and « May
  ask again after 30 more orders ». A proposal without his last trade (an older night's): the former line of `TABLE`
  in place of the trade and its values.
- THE KEYBOARD (`keyboard`): asked, the two answers on one row; answered, « Change answer »; under them in every state,
  « Open journal », the Trade journal filtered on the orders « with it » (`?f=q-<fact>-<horizon>`).
- THE REGISTER (`asked.jsonl`, beside the person's decisions): each send's line before and after its call, the
  proposal and the row's colour kept, so that every edit is drawn from the files, never from the message.
- WHO: `deploy/person.json`'s person (`coach.person.read`), on both sides.

Imports nothing of the orders, the execution, the accounts or the app."""
from __future__ import annotations

import datetime as dt
import json
import re
from decimal import ROUND_CEILING, ROUND_HALF_UP
from decimal import Decimal as D
from html import escape
from pathlib import Path

from openinterests.coach import decisions as dc
from openinterests.preorder import catalogue as cm

ASKED = "asked.jsonl"
SENDING, SENT, DROPPED, REFUSED = "sending", "sent", "dropped", "refused"
#: THE BOT'S LINE: 36 characters at most on a phone (the validated alerts' rule, `spotting.texts`)
MAX_LINE = 36
PREFIX = "Review · "
AGAIN = "May ask again after 30 more orders"
CHANGE = "Change answer"
JOURNAL = "Open journal"
#: MONDAY'S FIRST SPOTTING RUN AT OR AFTER 08:04:30 UTC (`deploy/openinterests-spotting.timer`)
ASK_AT_MS = (8 * 60 + 4) * 60_000 + 30_000
KINDS = {"trace costs": "t", "to trace": "s"}
COLOUR_WORD = {"amber": "orange", "red": "red"}

#: WHAT THE FACT READS, PER (FACT, HORIZON) (AD-107): the definition alone, both sides alike, no direction word. The two
#: lines of the validated captures are exact (T5 intraday, G10 swing); the others are the build's, to be shown to
#: Vincent as one table (`99-pre-order-review-s5/MEANING-LINES.md`, read by the copywriter and Mary). A proposal whose
#: (fact, horizon) is absent is never asked.
TABLE = {
    ("I1", "intraday"): "Stop closer than an hour's move", ("I1", "swing"): "Stop closer than an hour's move",
    ("I3", "intraday"): "Stop just past a key low or high", ("I3", "swing"): "Stop just past a key low or high",
    ("T1", "intraday"): "Untested high or low before halfway",
    ("T1", "swing"): "Untested high or low before halfway",
    ("T2", "intraday"): "A level or busy price on the way", ("T2", "swing"): "A key level or average on the way",
    ("T5", "intraday"): "Needs more than a usual day has left", ("T5", "swing"): "Needs more than a week's usual move",
    ("D1", "intraday"): "New positions against you in 4h", ("D1", "swing"): "New positions against you in 24h",
    ("D9", "intraday"): "Heavy-volume move against you, 1h", ("D9", "swing"): "Heavy-volume move against you, 24h",
    ("D4", "intraday"): "Perps flow against you this hour", ("D4", "swing"): "Perps flow against you in 24h",
    ("D8", "intraday"): "Both flows against you this hour", ("D8", "swing"): "Both flows against you for 4h",
    ("G3", "intraday"): "Perps with you, spot against you, 1h",
    ("G3", "swing"): "Perps with you, spot against you, 4h",
    ("G4", "intraday"): "Your side piling in, paying funding", ("G4", "swing"): "Your side piling in, paying funding",
    ("D2", "intraday"): "Funding costs you each hour", ("D2", "swing"): "Funding costs you each day",
    ("D6", "intraday"): "Perp far from spot, your side pays", ("D6", "swing"): "Perp far from spot, your side pays",
    ("G2", "intraday"): "Move is the other side closing, 1h",
    ("G2", "swing"): "Move is the other side closing, 24h",
    ("I7", "intraday"): "Stop tight for wide hourly swings", ("I7", "swing"): "Stop tight for wide daily swings",
    ("G12", "swing"): "Stop under a usual hour's move",
    ("D7", "intraday"): "Strong 4h trend against you", ("D7", "swing"): "Strong daily trend against you",
    ("G10", "intraday"): "Strong 4h BTC trend against you", ("G10", "swing"): "Strong daily BTC trend against you",
    ("G5", "intraday"): "Stretched your way from 4h average", ("G5", "swing"): "Stretched your way from day average",
    ("D3", "intraday"): "Untested high or low just ahead", ("D3", "swing"): "Untested high or low just ahead",
    ("G6", "intraday"): "Broke against you in 4h and held", ("G6", "swing"): "Broke against you in 24h and held",
    ("G11", "intraday"): "Your own liquidation just past stop",
    ("G11", "swing"): "Your own liquidation just past stop",
    ("Y1", "intraday"): "Another order on this market today", ("Y1", "swing"): "Another order on this market today",
    ("G1", "swing"): "Goal closer than a day's move",
    ("UR-1", "intraday"): "Order with no stop", ("UR-1", "swing"): "Order with no stop",
    ("UR-2", "intraday"): "24h funding: liquidation before stop",
    ("UR-2", "swing"): "72h funding: liquidation before stop",
    ("UR-3", "intraday"): "Adding to a position in loss", ("UR-3", "swing"): "Adding to a position in loss",
    ("UR-4", "intraday"): "More orders today than your limit", ("UR-4", "swing"): "More orders today than your limit",
    ("PROFILE", "intraday"): "Trades like this one cost you", ("PROFILE", "swing"): "Trades like this one cost you",
}
#: THE TITLE WHERE THE REVIEW'S LABEL IS TEMPLATED, TOO LONG FOR 36 CHARACTERS (AD-107), NAMES ONE SIDE (« Shorts
#: piling in » is the long's label: a question counts both sides' orders) OR ONE KIND OF THE FACT (T2's « Busy prices »)
_BOTH = {"I3": "Stop past lows or highs", "T1": "High or low on the way", "T2": "Obstacle on the way",
         "D1": "Other side piling in", "D9": "Heavy volume against you", "D4": "Into the other side's flow",
         "D8": "Spot and perps against you", "G3": "Move on leverage", "G4": "Your side crowded",
         "D6": "Your side paying up", "G2": "Other side leaving", "D3": "Level just ahead", "G6": "Level just broke",
         "G11": "Liquidation behind stop", "Y1": "Same market again today", "PROFILE": "Your costly profile"}
TITLES = {(f, h): t for f, t in _BOTH.items() for h in ("intraday", "swing")}


def split(unit: str) -> tuple:
    """`(fact, horizon)` of a unit `<fact>@<horizon>`."""
    fid, _, horizon = str(unit).rpartition("@")
    return fid, horizon


def title(fid: str, horizon: str) -> str:
    """The review's own label (the catalogue's long side, as the validated digest), else the table's; I2 by its fact,
    never its band (`I2:red`)."""
    fid = fid.split(":")[0]
    if (fid, horizon) in TITLES:
        return TITLES[(fid, horizon)]
    from openinterests.preorder import catalogue as cm
    row = cm.load().row(fid, horizon)
    return ((row or {}).get("left") or {}).get("long") or fid


#: THE TICKET'S LABEL WHERE « today » WOULD BE FALSE in a Monday message about an older trade (`metric/rows.py`)
NOT_TODAY = {("Y1", "intraday"): "{nth} order that day", ("Y1", "swing"): "{nth} order that day",
             ("T5", "intraday"): "Target past the day's range"}


def title_of(p: dict) -> str:
    """THE QUESTION'S TITLE: with his last trade, the ticket's own label for that trade's side (the catalogue's `left`,
    by the row's kind where it has `left_by`; Y1 and T5 intraday without « today »), its slots filled from what the fact
    read, in full (the bold title is no line the 36 characters bound: the validated capture's « Review · Target past the
    day's range » holds 37); else, or a slot not recorded, `title`."""
    fid, h = split(p["unit"])
    fid = fid.split(":")[0]
    last = p.get("last") if isinstance(p.get("last"), dict) else {}
    side = ((last.get("ticket") or {}).get("side") or last.get("side"))
    if side in ("long", "short") and last.get("horizon") == h:
        try:
            label = NOT_TODAY.get((fid, h))
            if label is None:
                from openinterests.preorder import catalogue as cm
                row = cm.load().row(fid, h) or {}
                kind = last.get("left_kind")
                label = ((row.get("left_by") or {}).get(kind) or row.get("left") or {}).get(side)
            if label:
                said = label.format(**{k: str(v) for k, v in (last.get("figures") or {}).items()})
                if said:
                    return said
        except (KeyError, IndexError, ValueError, AttributeError):
            pass
    return title(fid, h)


def person_name(path=None) -> "str | None":
    """`deploy/person.json`'s person: the one the question is asked of (AD-102)."""
    from openinterests.coach import person
    return person.read(path).get("person")


def _day(t_ms) -> str:
    return dc.day(int(t_ms))


def _r(x) -> str:
    return f"{abs(D(str(x))).quantize(D('0.01'))}R"


#: EVERY RULE-HORIZON OF THE VALIDATED TABLE (99-pre-order-review-s5 `metric/rows.py`, Vincent 2026-12-21: « oui je
#: valide. »), D4S apart (a new rule, not built)
VALIDATED = {(f, h) for f, hs in {
    "I1": "is", "I2": "is", "I3": "is", "I5": "is", "I6": "is", "T1": "is", "T2": "is", "T3": "i", "T5": "is",
    "T6": "is", "D1": "is", "D4": "is", "D5": "i", "D8": "is", "D9": "is", "D10": "is", "D11": "is", "G3": "is",
    "G4": "is", "G2": "is", "G13": "is", "D2": "is", "D6": "is", "D7": "is", "G10": "is", "G5": "is", "I7": "is",
    "G12": "s", "I8": "is", "D3": "is", "G6": "is", "G11": "is", "UR-2": "is", "G7": "s", "G8": "is", "G9": "i",
    "Y1": "is", "G1": "s", "UR-1": "is", "UR-3": "is", "UR-4": "is", "PROFILE": "is"}.items()
    for h in (("intraday",) if "i" in hs else ()) + (("swing",) if "s" in hs else ())}


def _fact_of(unit: str) -> tuple:
    """`(fact, horizon)` of a unit, I2's band dropped (`I2:red@swing` is I2's)."""
    fid, h = split(unit)
    return fid.split(":")[0], h


def askable(p: dict) -> bool:
    """A proposal the bot can ask, every figure it prints: its (fact, horizon) in the former table (`TABLE`, its line
    the fallback), or in the validated table with his last trade and every value its lines read (no fallback line: its
    values missing, it is not asked that week, never shown partial; the next week's night proposes it again)."""
    if not (isinstance(p, dict) and p.get("kind") in KINDS and split(p.get("unit", ""))[1] in ("intraday", "swing")
            #: A UNIT HIS ANSWER CAN MOVE ONLY (`catalogue.answerable`): never I2's bands, fixed by design
            and cm.answerable(p.get("unit")) and all(p.get(k) is not None for k in ("kept", "n1", "n0", "w1", "w0", "diff", "since_ms"))):
        return False
    if split(p["unit"]) in TABLE:
        return True
    return (_fact_of(p["unit"]) in VALIDATED and last_line(p.get("last")) is not None
            and metric(p) is not None)


def question_line(p: dict, colour: str) -> str:
    h = split(p["unit"])[1]
    return f"Show in orange on {h} orders?" if p["kind"] == "trace costs" else f"Hide on {h} orders?"


def buttons(p: dict, colour: str) -> tuple:
    """The two answers, the proposal first, each the row's state after the press."""
    if p["kind"] == "trace costs":
        return "Show", "Keep hidden"
    return "Hide", f"Keep {COLOUR_WORD.get(colour, 'orange')}"


def answered_line(p: dict, colour: str, answer: str, at_ms: int, applied: bool) -> str:
    """« ✓ Intraday: orange from Mar 2 », « ✓ Intraday: still hidden », « ✓ Swing: hidden from Mar 2 », « ✓ Swing:
    still orange »; « since » once the night applied it."""
    h = split(p["unit"])[1].capitalize()
    when = f"{'since' if applied else 'from'} {_day(dc.cutoff_after(at_ms))}"
    if p["kind"] == "trace costs":
        said = f"orange {when}" if answer == "y" else "still hidden"
    else:
        said = f"hidden {when}" if answer == "y" else f"still {COLOUR_WORD.get(colour, 'orange')}"
    return f"✓ {h}: {said}"


def stats(p: dict) -> list:
    """The four validated lines: the kept effect, the wins and counts, the source, the gap."""
    h = split(p["unit"])[1]
    kept = D(str(p["kept"]))
    return [f"{_r(kept)} {'worse' if kept < 0 else 'better'} per order with it",
            f"Won {p['w1']}/{p['n1']} with it, {p['w0']}/{p['n0']} without",
            f"Your {h} orders since {_day(p['since_ms'])}", f"Seen {_r(p['diff'])}, reduced for sample size"]


def body(p: dict) -> list:
    """The lines under the title. With his last trade (`p["last"]`, the night's): « Your last: <coin> <side>, <Mon D>,
    <R> », the values the rule read on it (`metric`; any value missing, the whole former line of `TABLE`), a blank
    line, the four validated lines. Without it (a proposal of an older night): the former line, then the four."""
    former = [x for x in (TABLE.get(split(p["unit"])),) if x]
    head = last_line(p.get("last"))
    if head is None:
        return [*former, *stats(p)]
    return [head, *(metric(p) or former), "", *stats(p)]


# -- his last trade and the values the rule read on it (99-pre-order-review-s5 `metric/rows.py`, Vincent 2026-12-21:
# « oui je valide. ») -------------------------------------------------------------------------------------------------

LAST = "Your last: "
#: AN ATR BY ITS UNIT, as the lines name it (« 1h ATR $2.40 », « Daily ATR $9.50 » at a line's start)
ATR_NAME = {"1h": "1h ATR", "4h": "4h ATR", "1d": "daily ATR", "24h": "daily ATR", "1w": "weekly ATR"}
UNIT_NAME = {"1h": "1h", "4h": "4h", "1d": "daily"}
#: A RATE PAID EACH HOUR, A YEAR OF THEM (« 45.6%/yr »)
HOURS_A_YEAR = 8_760


class Gap(Exception):
    """A value a line needs is not recorded (an older catalogue version, an older review): the former line instead."""


def _coin(coin) -> str:
    """The market as he reads it: a builder's market without its dex (« xyz:NVDA » is « NVDA »)."""
    return str(coin or "").rpartition(":")[2]


def _signed_r(r) -> str:
    q = D(str(r)).quantize(D("0.1"), ROUND_HALF_UP)
    return ("+" if q > 0 else "−" if q < 0 else "") + f"{abs(q)}R"


def _signed_usd(x) -> str:
    q = D(str(x)).quantize(D("1"), ROUND_HALF_UP)
    return ("+" if q > 0 else "−" if q < 0 else "") + f"${abs(q):,}"


def last_line(last) -> "str | None":
    """« Your last: SOL long, Feb 25, −1.0R »; a trade without a stop, its net in dollars (« −$38 »); None when the
    trade is not known whole or the line would pass 36 characters (the former message then)."""
    if not isinstance(last, dict) or last.get("side") not in ("long", "short") or not last.get("coin") \
            or not last.get("closed_ms"):
        return None
    try:
        amount = _signed_r(last["r"]) if last.get("r") is not None else _signed_usd(last["net"])
    except (KeyError, TypeError, ArithmeticError, ValueError):
        return None
    line = f"{LAST}{_coin(last['coin'])} {last['side']}, {_day(last['closed_ms'])}, {amount}"
    return line if len(line) <= MAX_LINE else None


class _Read:
    """What one fact read on his last trade, the formats the lines write it in (the facts' own: `price_text`,
    `usd_text`, `money_text`; a distance in the coin's decimals, those of its entry)."""

    def __init__(self, h: str, last: dict):
        from openinterests.preorder import facts as F
        self.F, self.h, self.last = F, h, last
        self.values, self.figures = last.get("values") or {}, last.get("figures") or {}
        self.ticket = last.get("ticket") or {}
        side = self.ticket.get("side") or last.get("side")
        if side not in ("long", "short"):
            raise Gap("side")
        self.long = side == "long"
        self.coin = _coin(last.get("coin"))

    def v(self, key: str) -> D:
        x = self.values.get(key)
        if x is None or x == "" or isinstance(x, (bool, dict, list)):
            raise Gap(key)
        try:
            return D(str(x))
        except ArithmeticError as exc:
            raise Gap(key) from exc

    def s(self, key: str) -> str:
        x = self.values.get(key)
        if not isinstance(x, str) or not x:
            raise Gap(key)
        return x

    def fig(self, key: str) -> str:
        x = self.figures.get(key)
        if not isinstance(x, str) or not x:
            raise Gap(key)
        return x

    def t(self, key: str) -> D:
        x = self.ticket.get(key)
        if x is None or x == "":
            raise Gap(key)
        return D(str(x))

    # the formats
    def px(self, x) -> str:
        return self.F.price_text(x)

    def d(self, x) -> str:
        """A distance in dollars at the coin's decimals: « $1.20 » on SOL, « $1,200 » on BTC."""
        q = D(1).scaleb(-self.F.price_decimals(self.t("entry")))
        return f"${abs(D(str(x))).quantize(q, ROUND_HALF_UP):,}"

    def stop_gap(self) -> D:
        return abs(self.t("entry") - self.t("stop"))

    @staticmethod
    def pct(x, places: str = "0.1") -> str:
        return f"{abs(D(str(x))).quantize(D(places), ROUND_HALF_UP)}%"

    @staticmethod
    def spct(x, places: str = "0.1") -> str:
        q = D(str(x)).quantize(D(places), ROUND_HALF_UP)
        return ("+" if q > 0 else "−" if q < 0 else "") + f"{abs(q)}%"

    def usd(self, x) -> str:
        return self.F.usd_text(x)

    def ratio(self, x) -> str:
        return self.F.ratio_text(x)

    @staticmethod
    def yearly(rate) -> str:
        """An hourly rate annualised: « 45.6% », « 131% »."""
        x = abs(D(str(rate))) * HOURS_A_YEAR * 100
        return f"{x.quantize(D('1'), ROUND_HALF_UP)}%" if x >= 100 else f"{x.quantize(D('0.1'), ROUND_HALF_UP)}%"

    @staticmethod
    def top(share) -> int:
        """The top (bottom) share an extreme lies in, in whole percent at least 1: 0.95 is « 5% »."""
        return max(1, int(((1 - D(str(share))) * 100).to_integral_value(rounding=ROUND_CEILING)))

    def when(self, key: str, *, on: bool) -> str:
        """« at 14:00 UTC » intraday; swing its day, « on Feb 24 » (`on`) or « Feb 24 »."""
        t = dt.datetime.fromtimestamp(int(self.v(key)) / 1000, dt.timezone.utc)
        if self.h == "intraday":
            return f"at {t:%H:%M} UTC"
        return f"{'on ' if on else ''}{t:%b} {t.day}"

    @property
    def against(self) -> str:
        return "selling" if self.long else "buying"

    @property
    def with_(self) -> str:
        return "buying" if self.long else "selling"

    @property
    def payer(self) -> str:
        return "Longs" if self.long else "Shorts"

    def chg(self, x) -> str:
        """Dollars added or removed, signed, as a book's dollars write them: « +$14M », « −$1.2M »."""
        x = D(str(x))
        return ("+" if x > 0 else "−" if x < 0 else "") + self.usd(x)

    def oi(self, window_key: str) -> str:
        return f"Open interest {self.spct(self.v('oi_pct'))} in {self.s(window_key)}, {self.chg(self.v('oi_usd'))}"

    def along(self, share) -> str:
        return f"{self.F.share_text(share)}% of the way to target"


def _stop_pool(c: _Read, inside: bool) -> list:
    above = c.long if inside else not c.long
    return [f"{c.fig('level')} {c.px(c.v('pool'))}",
            f"Stop {c.d(c.t('stop') - c.v('pool'))} {'above' if above else 'under'} it, 1h ATR {c.d(c.v('atr_1h'))}"]


def _i6(c: _Read) -> list:
    when = "Day's" if c.h == "intraday" else "Week's"
    kind = c.values.get("kind") or {"value area": "VA", "heavy node": "HVN", "TPO heavy node": "TPO HVN"}.get(
        c.values.get("range"))
    low, high = c.px(c.v("low")), c.px(c.v("high"))
    if kind == "VA":
        return ["Stop inside the value area", f"VAL {low}, VAH {high}", f"{when} volume profile"]
    if kind in ("HVN", "TPO HVN"):
        return [f"Stop in HVN {low} to {high}", f"{when} {'TPO' if kind == 'TPO HVN' else 'volume'} profile"]
    raise Gap("kind")


def _t1(c: _Read) -> list:
    if c.last.get("left_kind") == "node":
        return [f"{c.s('obstacle_name')} {c.px(c.v('obstacle'))}", c.along(c.v("along"))]
    return [f"Untested {'resistance' if c.long else 'support'} {c.px(c.v('obstacle'))}", c.along(c.v("along"))]


def _t3(c: _Read) -> list:
    price = c.v("wall_price")
    share = (price - c.t("entry")) / (c.t("target") - c.t("entry"))
    return [f"{'Sell' if c.long else 'Buy'} wall {c.usd(c.v('wall_usd'))} at {c.px(price)}", c.along(share)]


def _t5(c: _Read) -> list:
    if c.h == "intraday":
        return [f"Target {c.d(c.v('path'))} away", f"Day range {c.d(c.v('day_range'))} at entry",
                f"Daily ATR {c.d(c.v('atr_1d'))}: {c.d(max(c.v('room'), D(0)))} left"]
    return [f"Target {c.d(c.t('target') - c.t('entry'))} away", f"Weekly ATR {c.d(c.v('atr_1w'))}"]


def _t6(c: _Read) -> list:
    when = "Day's" if c.h == "intraday" else "Week's"
    edge = ("VAH", c.v("vah")) if c.long else ("VAL", c.v("val"))
    return [f"{c.d(c.v('inside'))} of {c.d(c.v('path'))} to target in HVNs",
            f"{when} POC {c.px(c.v('poc'))}, {edge[0]} {c.px(edge[1])}"]


def _d1(c: _Read) -> list:
    w = c.s("flow_window")
    flow = (f"Hyperliquid net {c.against} {c.pct(c.v('hl_cvd_pct'))} in {w}"
            if c.values.get("source") == "hyperliquid" else f"Perps net {c.against} {c.pct(c.v('cvd_perps_pct'))} in {w}")
    return [c.oi("oi_window"), flow]


def _d5(c: _Read) -> list:
    asks, bids = c.usd(c.v("asks_usd")), c.usd(c.v("bids_usd"))
    first = f"Asks {asks}, bids {bids}" if c.long else f"Bids {bids}, asks {asks}"
    return [f"{first}: {c.ratio(c.v('times'))}×", f"Within {c.d(c.v('zone'))} of price"]


def _d9(c: _Read) -> list:
    w = c.s("window")
    atr = ATR_NAME.get(w) or ""
    if not atr:
        raise Gap("window")
    return [f"{'Down' if c.long else 'Up'} {c.d(c.v('usd'))} in {w}, {atr} {c.d(c.v('atr'))}",
            f"Volume {c.ratio(c.v('volume_x'))}× usual"]


def _cvd(c: _Read, x) -> str:
    return ("−" if x < 0 else "") + c.usd(x)


def _d11(c: _Read) -> list:
    return [f"New {'high' if c.long else 'low'} {c.px(c.v('extreme'))} {c.when('extreme_t', on=False)}",
            f"Perps CVD {_cvd(c, c.v('cvd_at_extreme'))}, prior {'peak' if c.long else 'low'} "
            f"{_cvd(c, c.v('cvd_earlier_peak'))}"]


def _g4(c: _Read) -> list:
    fired = c.s("rate_fired")
    key, said = {"now": ("rate_now", "/yr funding now"), "mean_24h": ("rate_mean_24h", "/yr, 24h average"),
                 "predicted": ("rate_predicted", "/yr, predicted")}.get(fired, (None, None))
    if key is None:
        raise Gap("rate_fired")
    return [c.oi("oi_window"), f"{c.payer} pay {c.yearly(c.v(key))}{said}"]


def _trend(c: _Read, btc: bool) -> list:
    unit = UNIT_NAME.get(c.s("unit"))
    if unit is None:
        raise Gap("unit")
    return [f"{'BTC strong' if btc else 'Strong'} {unit} {'downtrend' if c.long else 'uptrend'}, "
            f"ADX {int(c.v('adx_shown'))}"]


def _g5(c: _Read) -> list:
    unit = c.s("unit")
    if unit not in UNIT_NAME:
        raise Gap("unit")
    return [f"{c.d(c.v('close') - c.v('ema20'))} {'over' if c.long else 'under'} {UNIT_NAME[unit]} EMA 20, "
            f"ADX {int(c.v('adx_shown'))}", f"{ATR_NAME[unit][0].upper()}{ATR_NAME[unit][1:]} {c.d(c.v('atr'))}"]


def _i7(c: _Read) -> list:
    if c.h == "intraday":
        return [f"1h ATR {c.d(c.v('atr_1h'))}, {c.ratio(c.v('atr_1h_x_usual'))}× usual hour",
                f"Stop {c.d(c.stop_gap())} away"]
    return [f"Day range {c.ratio(c.v('volatility_x_90d'))}× its 90 days",
            f"Stop {c.d(c.stop_gap())}, daily ATR {c.d(c.v('atr_1d'))}"]


def _i8(c: _Read) -> list:
    per = "an hour" if c.h == "intraday" else "a day"
    return [f"{c.coin} DVOL {int(c.v('dvol'))}, top {c.top(c.v('rank'))}% of 30 days",
            f"Implies {c.pct(c.v('implied_pct'))} {per}, stop {c.pct(c.v('stop_pct'))}"]


def _d3(c: _Read) -> list:
    atr = ATR_NAME.get(c.s("unit"))
    if atr is None:
        raise Gap("unit")
    return [f"{c.fig('level')} {c.px(c.v('level'))}",
            f"{c.d(c.v('level') - c.t('entry'))} ahead, {atr} {c.d(c.v('atr'))}"]


def _g6(c: _Read) -> list:
    way = "under" if c.long else "above"
    return [f"Broke {way} {c.px(c.v('level'))} {c.when('broken_close_ms', on=True)}",
            f"Entry {c.d(c.v('level') - c.t('entry'))} {way} it"]


def _g7(c: _Read) -> list:
    reopen = dt.datetime.fromtimestamp(int(c.v("reopen_ms")) / 1000, dt.timezone.utc)
    first = (f"{c.coin} market closed" if c.values.get("closed") is True
             else f"{c.coin} market closes in {int(c.v('hours'))}h")
    return [first, f"Closed until {reopen:%A %H:%M} UTC"]


def _g8(c: _Read) -> list:
    return [f"{c.fig('event')} {c.fig('when')} after your entry"]


def _y1(c: _Read) -> list:
    return [f"{c.fig('nth')} order on {c.coin} that day",
            f"{c.F.money_text(c.v('day_if_stopped'))} that day if stopped"]


def _ur1(c: _Read) -> list:
    n = int(c.v("trades"))
    if n < 1:
        raise Gap("trades")
    return [f"{c.F.money_text(c.v('net'), cents=False)} on {n} trade{'s' if n > 1 else ''} without stop"]


def _ur3(c: _Read) -> list:
    return [f"Adding to {c.coin} at {c.F.money_text(c.v('unrealized'), cents=False)}",
            f"{c.F.money_text(c.v('profile_net'), cents=False)} on {int(c.v('profile_trades'))} such adds"]


def _profile(c: _Read) -> list:
    p = c.values.get("profile")
    if not isinstance(p, dict) or p.get("dollars") is None:
        raise Gap("profile")
    return [c.fig("name"), f"{c.F.money_text(p['dollars'], cents=False)} on {c.fig('n')} such trades"]


#: ONE RENDERER PER FACT, ITS LINES PER HORIZON (99-pre-order-review-s5 `metric/rows.py`, long and short mirrored:
#: « Untested resistance »/« Untested support », « net selling »/« net buying », « Longs pay »/« Shorts pay »,
#: « above »/« under »). D4S is not built yet; I5, T3 and D5 read Hyperliquid's book: no « Spot ».
RENDER = {
    "I1": lambda c: [f"Stop {c.d(c.stop_gap())} away", f"1h ATR {c.d(c.v('atr_1h'))}"],
    "I2": lambda c: _stop_pool(c, inside=True),
    "I3": lambda c: _stop_pool(c, inside=False),
    "I5": lambda c: [f"{'Bids' if c.long else 'Asks'} near your stop {c.usd(c.v('resting_usd'))}",
                     f"Your stop {'sells' if c.long else 'buys'} {c.usd(c.v('order_usd'))}"],
    "I6": _i6,
    "T1": _t1,
    "T2": lambda c: [f"{c.s('obstacle_name')} {c.px(c.v('obstacle'))}", c.along(c.v("along"))],
    "T3": _t3,
    "T5": _t5,
    "T6": _t6,
    "D1": _d1,
    "D4": lambda c: [f"Perps net {c.against} {c.pct(c.v('cvd_perps_pct'))} in {c.s('window')}"],
    "D5": _d5,
    "D8": lambda c: [f"Spot net {c.against} {c.pct(c.v('spot_cvd_pct'))} in {c.s('window')}",
                     f"Perps net {c.against} {c.pct(c.v('cvd_perps_pct'))} in {c.s('window')}"],
    "D9": _d9,
    "D10": lambda c: [f"Hyperliquid net {c.against} {c.pct(c.v('hl_cvd_pct'))} in {c.s('window')}"],
    "D11": _d11,
    "G3": lambda c: [f"{'Up' if c.long else 'Down'} {c.pct(c.v('move_pct'))} in {c.s('window')}, perps {c.with_} "
                     f"{c.pct(c.v('cvd_perps_pct'))}",
                     f"Spot net {c.against} {c.pct(c.v('spot_cvd_pct'))} in {c.s('window')}"],
    "G4": _g4,
    "G2": lambda c: [f"{'Up' if c.long else 'Down'} {c.pct(c.v('move_pct'))} in {c.s('window')}, OI "
                     f"{c.spct(c.v('oi_pct'))} ({c.chg(c.v('oi_usd'))})",
                     f"Perps net {c.with_} {c.pct(c.v('cvd_perps_pct'))} in {c.s('window')}"],
    "G13": lambda c: [f"Binance long/short ratio {c.ratio(c.v('ratio'))}",
                      f"{'Top' if c.long else 'Bottom'} {c.top(c.v('share'))}% of its 30 days"],
    "D2": lambda c: [f"{c.payer} pay {c.yearly(c.v('rate'))}/yr, stop {c.d(c.stop_gap())}",
                     f"{c.v('r_per_hour').quantize(D('0.01'), ROUND_HALF_UP)}R an hour at your stop"
                     if c.h == "intraday" else
                     f"{c.v('r_per_day').quantize(D('0.1'), ROUND_HALF_UP)}R a day at your stop"],
    "D6": lambda c: [f"Perp {c.pct(c.v('premium_pct'), '0.01')} {'over' if c.long else 'under'} spot",
                     f"Over {c.spct(c.v('p90_pct'), '0.01').lstrip('+')} only 10% of 7 days" if c.long else
                     f"Under {c.spct(c.v('p10_pct'), '0.01').lstrip('+')} only 10% of 7 days"],
    "D7": lambda c: _trend(c, btc=False),
    "G10": lambda c: _trend(c, btc=True),
    "G5": _g5,
    "I7": _i7,
    "G12": lambda c: [f"Day range {c.ratio(c.v('volatility_x_90d'))}× its 90 days", f"1h ATR {c.d(c.v('atr_1h'))}",
                      f"Stop {c.d(c.stop_gap())}, usual hour {c.d(c.v('usual_hour'))}"],
    "I8": _i8,
    "D3": _d3,
    "G6": _g6,
    "G11": lambda c: [f"Liquidation {c.px(c.v('liquidation'))}",
                      f"{c.d(c.t('stop') - c.v('liquidation'))} past stop, 1h ATR {c.d(c.v('atr_1h'))}"],
    "UR-2": lambda c: [f"Liquidation {c.px(c.v('liquidation'))}, stop {c.px(c.t('stop'))}",
                       f"Funding moves it to {c.px(c.v('moved'))} in {int(c.v('hours'))}h"],
    "G7": _g7,
    "G8": _g8,
    "G9": lambda c: [f"US open {int(c.v('minutes'))} min after entry",
                     f"Stop {c.d(c.stop_gap())}, US-hours 1h ATR {c.d(c.v('atr_1h_us'))}"],
    "Y1": _y1,
    "G1": lambda c: [f"Target {c.d(c.t('target') - c.t('entry'))} away", f"Daily ATR {c.d(c.v('atr_1d'))}"],
    "UR-1": _ur1,
    "UR-3": _ur3,
    "UR-4": lambda c: [f"{_ordinal(int(c.v('count')))} trade opened that day, limit {int(c.v('limit'))}"],
    "PROFILE": _profile,
}


def _ordinal(n: int) -> str:
    if 10 <= n % 100 <= 20:
        return f"{n}th"
    return f"{n}{ {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def metric(p: dict) -> "list | None":
    """THE VALUES THE RULE READ ON HIS LAST TRADE, one to three lines; None (the former line instead, never a partial
    line) when a value is not recorded, the trade's review read another horizon, or a line would pass 36 characters."""
    fid, h = split(p.get("unit", ""))
    fid = fid.split(":")[0]
    last = p.get("last")
    fn = RENDER.get(fid)
    if fn is None or not isinstance(last, dict) or last.get("horizon") != h:
        return None
    try:
        lines = fn(_Read(h, last))
    except (Gap, ArithmeticError, KeyError, TypeError, ValueError, ZeroDivisionError, OverflowError):
        return None
    if not lines or any(not x or len(x) > MAX_LINE for x in lines):
        return None
    return lines


def text(p: dict, colour: str, *, answer: "str | None" = None, at_ms: "int | None" = None,
         applied: bool = False) -> str:
    """THE MESSAGE, asked (`answer` None) or answered (« y », « n », recorded at `at_ms`), in the bot's HTML."""
    last = (f"{escape(answered_line(p, colour, answer, at_ms, applied))}\n{escape(AGAIN)}" if answer is not None
            else f"<b>{escape(question_line(p, colour))}</b>")
    return "\n".join([f"<b>{escape(PREFIX + title_of(p))}</b>", "", *map(escape, body(p)), "", last])


def plain(html_: str) -> str:
    import html
    return html.unescape(re.sub(r"<[^>]+>", "", html_))


def data(p: dict, answer: str) -> str:
    """`q:<k>:<unit>:<a>`: « t » a trace row that costs, « s » a shown fact to trace; « y », « n », « u »."""
    out = f"q:{KINDS[p['kind']]}:{p['unit']}:{answer}"
    if len(out.encode()) > 64:
        raise ValueError("callback data over 64 bytes")
    return out


def parse(raw) -> "tuple | None":
    """`(kind, unit, answer)` of a `q:` press, or None."""
    if not isinstance(raw, str) or not raw.startswith("q:") or len(raw.encode()) > 64:
        return None
    head, _, answer = raw.rpartition(":")
    _q, _, rest = head.partition(":")
    k, _, unit = rest.partition(":")
    kind = next((name for name, c in KINDS.items() if c == k), None)
    if kind is None or answer not in ("y", "n", "u") or "@" not in unit:
        return None
    return kind, unit, answer


def journal_id(unit: str) -> str:
    """The Trade journal's filter of a unit's orders « with it »: `q-t5-intraday` (AD-109)."""
    return "q-" + re.sub(r"[^a-z0-9]+", "-", str(unit).lower()).strip("-")


def journal_url(base: str, unit: str) -> str:
    return f"{base.rstrip('/')}/portfolio/journal/?f={journal_id(unit)}"


def keyboard(p: dict, colour: str, *, answered: bool, base: str) -> dict:
    """Asked, the two answers on one row; answered, « Change answer »; « Open journal » under them in every state (none
    without an origin: a URL Telegram would refuse, the whole edit with it, adversarial review of 83c0e558)."""
    if answered:
        first = [{"text": CHANGE, "callback_data": data(p, "u")}]
    else:
        yes, no = buttons(p, colour)
        first = [{"text": yes, "callback_data": data(p, "y")}, {"text": no, "callback_data": data(p, "n")}]
    if not str(base or "").startswith("https://"):
        return {"inline_keyboard": [first]}
    return {"inline_keyboard": [first, [{"text": JOURNAL, "url": journal_url(base, p["unit"])}]]}


# -- the register ----------------------------------------------------------------------------------------------------

def asked(person_dir) -> list:
    """`asked.jsonl`'s lines, oldest first; a line that does not parse is skipped."""
    try:
        raw = (Path(person_dir) / ASKED).read_text(encoding="utf-8")
    except OSError:
        return []
    out = []
    for line in raw.splitlines():
        try:
            got = json.loads(line)
        except ValueError:
            continue
        if isinstance(got, dict) and isinstance(got.get("unit"), str):
            out.append(got)
    return out


def note(person_dir, line: dict) -> None:
    """One line appended to the register (spotting's run, the only writer)."""
    folder = Path(person_dir)
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / ASKED).open("a", encoding="utf-8") as f:
        f.write(json.dumps(line, sort_keys=True, ensure_ascii=False) + "\n")


def last_sent(lines, unit: str) -> "dict | None":
    """The unit's last question sent (its `message_id`), or None."""
    return next((x for x in reversed(list(lines)) if x.get("unit") == unit and x.get("fate") == SENT
                 and type(x.get("message_id")) is int), None)


def asked_units(person_dir) -> list:
    """Every unit a question was sent for (the journal's filters, AD-109)."""
    return sorted({x["unit"] for x in asked(person_dir) if x.get("fate") == SENT})


def due(proposals, lines, decisions: dict, week: str, week_start_ms: int = 0) -> list:
    """THE PROPOSALS TO SEND THIS WEEK (AD-108), « Show in orange » ones first (the captures' order): askable; none
    with a line this week already; a unit whose last question was sent and is unanswered (no decision names its
    message) never again; one answered since this week's Monday 00:00 UTC not again (the night proposed it before his
    answer: « May ask again after 30 more orders » holds, adversarial review of d78c39e0); a question dropped or
    refused, due again."""
    lines = list(lines)
    out = []
    for p in proposals or ():
        if not askable(p) or any(x.get("unit") == p["unit"] and x.get("week") == week for x in lines):
            continue
        d = (decisions.get("decisions") or {}).get(p["unit"]) or {}
        last = last_sent(lines, p["unit"])
        if last is not None and d.get("message_id") != last["message_id"]:
            continue
        if d and int(d.get("at_ms") or 0) >= week_start_ms:
            continue
        out.append(p)
    return sorted(out, key=lambda p: (p["kind"] != "trace costs", p["unit"]))


def is_time(now_ms: int) -> bool:
    """Monday, at or after 08:04:30 UTC."""
    d = dt.datetime.fromtimestamp(int(now_ms) / 1000, dt.timezone.utc)
    return d.weekday() == 0 and int(now_ms) % 86_400_000 >= ASK_AT_MS


def week_of(now_ms: int) -> str:
    """The ISO week holding `now_ms`: « 2027-W09 »."""
    year, week, _ = dt.datetime.fromtimestamp(int(now_ms) / 1000, dt.timezone.utc).isocalendar()
    return f"{year}-W{week:02d}"


def proposals_of(person_dir, now_ms: int) -> list:
    """The night's proposals in the person's file of the week before (`week-<YYYY>-W<ww>.json`); none when unread."""
    #: `coach.week.week_before`'s name, never imported (the journal's services would reach the night's whole week)
    name = week_of(int(now_ms) - 7 * 86_400_000)
    try:
        doc = json.loads((Path(person_dir) / f"week-{name}.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    got = doc.get("proposals") if isinstance(doc, dict) else None
    return [p for p in got if isinstance(p, dict)] if isinstance(got, list) else []


def message(p: dict, colour: str, chat: int, base: str) -> dict:
    """`sendMessage`'s payload of a question asked."""
    return {"chat_id": chat, "text": text(p, colour), "parse_mode": "HTML", "link_preview_options": {"is_disabled": True},
            "reply_markup": keyboard(p, colour, answered=False, base=base)}


#: ONE MESSAGE A SECOND AT MOST IN THE CHAT (Telegram's limit per chat): a burst never costs an alert a 429
PAUSE_S = 1.0


def ask(person_dir, *, now_ms: int, chat: int, base: str, colour_of, send, remove=None, force: bool = False,
        until_ms: "int | None" = None, clock=None, sleep=None) -> dict:
    """THE WEEK'S QUESTIONS SENT (AD-108), from spotting's run: on Monday at or after 08:04:30 UTC (`force`: now, the
    Testnet trial's `--ask-now`), each proposal due, one message each, `send(payload) -> (fate, reason, message_id)`;
    the register's line « sending » before the call, its fate after. A unit asked again: once the new question is
    sent, its old message's keyboard removed (`remove(message_id)`, at best; « Change answer » stays until the next
    question). None sent once `clock()` reaches `until_ms` (the rest at the next run); `sleep(PAUSE_S)` between two.
    `{asked: n, sent, dropped, refused[, left]}` or `{asked: <why not>}`."""
    if not force and not is_time(now_ms):
        return {"asked": "not monday 08:04:30"}
    try:
        decisions = dc.read(person_dir)
    except dc.Unreadable as exc:
        return {"asked": f"decisions unreadable: {exc}"}
    week_name, lines = week_of(now_ms), asked(person_dir)
    day = int(now_ms) - int(now_ms) % 86_400_000
    monday = day - dt.datetime.fromtimestamp(day / 1000, dt.timezone.utc).weekday() * 86_400_000
    out = {"asked": 0, "sent": 0, "dropped": [], "refused": []}
    todo = due(proposals_of(person_dir, now_ms), lines, decisions, week_name, monday)
    for i, p in enumerate(todo):
        if i and sleep is not None:
            sleep(PAUSE_S)
        if until_ms is not None and clock is not None and clock() >= until_ms:
            out["left"] = len(todo) - i
            break
        colour = colour_of(p["unit"])
        said = {"week": week_name, "unit": p["unit"], "proposal": p, "colour": colour, "base": base}
        note(person_dir, {**said, "t_ms": int(now_ms), "fate": SENDING})
        fate, reason, message_id = send(message(p, colour, chat, base))
        note(person_dir, {**said, "t_ms": int(now_ms), "fate": fate, "reason": reason, "message_id": message_id})
        out["asked"] += 1
        if fate == SENT:
            out["sent"] += 1
            last = last_sent(lines, p["unit"])
            if last is not None and remove is not None:
                try:
                    remove(last["message_id"])
                except Exception:                       # noqa: BLE001 — at best: the old message answers « No longer asked. »
                    pass
        else:
            out[fate if fate in (DROPPED, REFUSED) else DROPPED].append(p["unit"])
    return out


# -- the press (S5.9, AD-102): read by the approval service, before its `no_trader` cut ---------------------------------

NOT_AUTHORIZED, NOT_IN_CHAT = "Not authorized.", "Not authorized in this chat."
NO_LONGER, ALREADY, NOT_RECORDED = "No longer asked.", "Already answered.", "Not recorded."


def _int(x) -> "int | None":
    return x if type(x) is int else None


def answered_text(line: dict, d: dict, applied: bool) -> str:
    """The message of an answered question, drawn from the files: « since » once the night APPLIED the answer
    (`applied`: the served version holds it, `since_edits`; at a press, the decision's own `since`), never at the
    hour alone (adversarial review of #1792 c7225082: a night that failed kept « from »)."""
    return text(line["proposal"], line.get("colour") or "", answer=d["answer"], at_ms=d["at_ms"], applied=applied)


def served_decided(person_dir) -> dict:
    """THE ANSWERS THE NIGHT APPLIED: the person's served version's `decided` (`<person>/catalogue/current.json`, as
    `coach.versions.current` reads it, never imported: the approval service would reach the night's versions), `{unit:
    {kind, state, at_ms}}`; none when unread."""
    try:
        doc = json.loads((Path(person_dir) / "catalogue" / "current.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    got = doc.get("decided") if isinstance(doc, dict) else None
    return got if isinstance(got, dict) else {}


def _applied(unit: str, d: dict, served: dict) -> bool:
    """`d`, his decision on `unit`, is the one the served version applied (same press time, same state)."""
    s = served.get(unit)
    return isinstance(s, dict) and s.get("at_ms") == d["at_ms"] and s.get("state") == d["state"]


def press(callback: dict, *, person_dir, approver: int, chat: int, now_ms: int, edit, answer, remove) -> dict:
    """ONE PRESS ON A QUESTION (AD-102): `edit(message_id, html, reply_markup)`, `answer(text)` (the callback's answer,
    « » for none), `remove(message_id)` (its keyboard). Writes `decisions.json` and nothing else; every edit drawn from
    the files. `{verdict, unit?}`."""
    data = parse(callback.get("data"))
    sender = _int((callback.get("from") or {}).get("id"))
    message = callback.get("message") if isinstance(callback.get("message"), dict) else {}
    where, message_id = _int((message.get("chat") or {}).get("id")), _int(message.get("message_id"))
    if sender is None or sender != approver:
        answer(NOT_AUTHORIZED)
        return {"verdict": "not authorized"}
    if where is None or where != chat:
        answer(NOT_IN_CHAT)
        return {"verdict": "not in chat"}
    if data is None or person_dir is None or message_id is None:
        answer(NO_LONGER)
        return {"verdict": "no longer asked"}
    kind, unit, a = data
    last = last_sent(asked(person_dir), unit)
    if last is None or last["message_id"] != message_id or (last.get("proposal") or {}).get("kind") != kind:
        try:
            remove(message_id)
        except Exception:                               # noqa: BLE001 — at best
            pass
        answer(NO_LONGER)
        return {"verdict": "no longer asked", "unit": unit}
    p, colour, base = last["proposal"], last.get("colour") or "", last.get("base") or ""
    try:
        doc = dc.read(person_dir)
    except dc.Unreadable:
        answer(NOT_RECORDED)
        return {"verdict": "decisions unreadable", "unit": unit}
    d = doc["decisions"].get(unit)
    mine = d is not None and d.get("message_id") == message_id
    if a in ("y", "n") and mine:
        #: A SECOND PRESS, OR ONE REDELIVERED AFTER A RESTART: nothing written; the message drawn again from the files
        #: (an edit that failed after the write is repaired here)
        said = {"verdict": "already answered", "unit": unit}
        try:
            edit(message_id, answered_text(last, d, bool(d.get("since"))),
                 keyboard(p, colour, answered=True, base=base))
        except Exception as exc:                        # noqa: BLE001 — recorded: never « Not recorded. »
            said["edit"] = f"failed: {type(exc).__name__}: {exc}"[:200]
        _answer(answer, ALREADY, said)
        return said
    if a in ("y", "n"):
        doc = dc.answer(doc, unit, kind=kind, answer=a, at_ms=int(now_ms), message_id=message_id)
        dc.write(person_dir, doc)
        said = {"verdict": "answered", "unit": unit, "answer": a}
        new = (answered_text(last, doc["decisions"][unit], False), keyboard(p, colour, answered=True, base=base))
    else:
        if mine:
            dc.write(person_dir, dc.erase(doc, unit))
        said = {"verdict": "changed" if mine else "asked again", "unit": unit}
        new = (text(p, colour), keyboard(p, colour, answered=False, base=base))
    #: WRITTEN: AN EDIT THAT FAILS IS SAID, never « Not recorded. »; the next press draws the message again from the files
    try:
        edit(message_id, *new)
    except Exception as exc:                            # noqa: BLE001
        said["edit"] = f"failed: {type(exc).__name__}: {exc}"[:200]
    _answer(answer, "", said)
    return said


def _answer(answer, words: str, said: dict) -> None:
    """THE CALLBACK'S ANSWER ONCE THE FILES SAY IT, at best: its failure is said, never « Not recorded. » (review of
    83c0e558)."""
    try:
        answer(words)
    except Exception as exc:                            # noqa: BLE001
        said["edit"] = (said.get("edit", "") + f" reply failed: {type(exc).__name__}: {exc}").strip()[:300]


#: THE « SINCE » EDITS OF ONE PASS AT MOST (adversarial review of #1792 c7225082): the pass runs after the presses it
#: read, and Telegram's calls it makes delay the next read by this many at most; the others wait for the next pass
SINCE_EDITS = 2


def since_edits(person_dir, *, now_ms: int, edit, log=None, lock=None, limit: int = SINCE_EDITS) -> int:
    """« from » BECOMES « since » (AD-102): each decision the NIGHT APPLIED (the served version holds it,
    `served_decided`) and not yet marked, its message edited once (with the answered keyboard), then marked whether the
    edit succeeded or not. A decision the night has not applied (it failed, or has not run) keeps « from » and is
    looked at again by the next pass. `limit` edits a pass at most. `lock` (the presses') held to read and to mark
    only, never across Telegram's calls (adversarial review of 83c0e558); a decision a press changed meanwhile is left
    for the next pass. The edits made."""
    import contextlib
    lock = lock if lock is not None else contextlib.nullcontext()
    with lock:
        doc = dc.read(person_dir)
        lines = asked(person_dir)
        served = served_decided(person_dir)
    todo, tried = [], 0
    for u, d in sorted(doc["decisions"].items()):
        if d.get("since") or not _applied(u, d, served):
            continue
        last = last_sent(lines, u)
        mine = last is not None and last["message_id"] == d["message_id"]
        if mine and tried >= limit:
            continue
        todo.append((u, d, last if mine else None))
        tried += 1 if mine else 0
    if not todo:
        return 0
    done = 0
    for u, d, last in todo:
        if last is not None:
            try:
                edit(d["message_id"], answered_text(last, d, True),
                     keyboard(last["proposal"], last.get("colour") or "", answered=True, base=last.get("base") or ""))
                done += 1
            except Exception as exc:                    # noqa: BLE001 — one attempt per decision, said
                if log is not None:
                    log(f"question {u}: « since » not edited: {type(exc).__name__}: {exc}"[:300])
    todo = [(u, d) for u, d, _last in todo]
    with lock:
        now = dc.read(person_dir)
        for u, d in todo:
            if now["decisions"].get(u) == d:
                now["decisions"][u] = dict(d, since=True)
        dc.write(person_dir, now)
    return done
