"""THE STRONGEST HOURS SAID ON TELEGRAM (framing 109-spotting: SOLUTION.md, mock4/BRIEF.md, lot2/READING.md; Vincent,
2026-12-23), THE RULE AND ITS TEXT ALONE. Pure: no file, no network, no clock; `scan` keeps the hours and writes the message,
`ring_send` sends it.

A MARKET RINGS at a close when its hour's strength (`trending.strength`) reaches the bar AND its price reads 2 or more, still
on that side, OR it crossed a level, still held (`stands`); again only after four hours without an hour that does both. Under
$5M over the 24 hours ended at the close, it never does. Of a TradFi company's contracts, the most traded alone rings, the
Home's own choice (`trending.contracts`; lot3/READING.md).

ONE MESSAGE A CLOSE for a class, however many markets ring: that of BTC, or of SP500, when it does (`LEADERS`), else the
strongest's; then « Also », the three strongest of the others. The strength and who leads are those of the end of the scan.
The price's side and the level are judged there, then AGAIN WHEN THE MESSAGE LEAVES, up to `WINDOW_MS` after the close
(`current`): the level that no longer holds loses its line, the name that no longer stands goes, and the leader's end is
the message's. Dropped so, it still holds the markets it named quiet for four hours: their hours rang when it was built.

THE BAR of a class is set each night: the one that would have given nearest to `A_DAY` messages a day over the last 14 days,
every hour counted, whatever its price did and whichever contract of its company it is.

KNOWN AND ACCEPTED (reviews of 842c4d3f). After hours without a scan, the closes caught up are not said, and their hours hold
their markets quiet for four hours like any other. The bar set at midnight reads the hours before it anew: a market kept
quiet under the old bar may ring under the new one, or the reverse. Through a Binance outage the hours kept are weaker, the
flows missing, and the bar over them a little lower."""
from __future__ import annotations

from decimal import Decimal
from html import escape

from openinterests.spotting import detect as dt
from openinterests.spotting import texts as tx
from openinterests.spotting import trending as tr

H, DAY = tr.H, tr.DAY
KIND = dt.TRENDING
#: EACH CLASS'S OWN MARKET, first in its message whenever it rings: the class's move said as such
LEADERS = ("BTC", "xyz:SP500")
A_DAY = {tr.CRYPTO: 4, tr.TRADFI: 2}
DAY_USD = 5e6
AGAIN_HOURS = 4
ALSO = 3
#: THE BARS TRIED, in hundredths, the lowest of equals; an hour under the lowest is not kept
BARS = range(500, 1600, 5)
LOWEST = BARS[0] / 100
#: OVER THIS MANY DAYS, from this many kept on; the hours pruned one day past them
BAR_DAYS, BAR_FROM_DAYS, KEPT_DAYS = 14, 7, 15
#: THE BAR UNTIL THEN: the last the replay gives, the night of 23 December 2026, over the 14 days before it (the framing's
#: scenes/telegram.py, `bar`, the market without the condition; 4.0 messages a day in crypto, 2.0 in TradFi)
REPLAY_BAR = {tr.CRYPTO: 9.5, tr.TRADFI: 10.6}
#: A CLOSE'S MESSAGE LEAVES WITHIN THIS LONG OF IT. The scan starts at :05 and ends between :10 and :25, at :28 at the
#: latest (its 23 minutes); the job that sends runs at :01:15, :06:15 and every five minutes: from the latest end, :31:15
#: and :36:15 are left
WINDOW_MS = 40 * 60_000
#: AN HOUR CAUGHT UP LATER IS JUDGED AS SEEN THIS LONG AFTER ITS CLOSE, the replay's own delay
SEEN_MS = 8 * 60_000


# -- the hours kept ----------------------------------------------------------------------------------------------------------

def as_closed(market: dict, hour: dict) -> dict:
    """`market` as it stood at the close of `hour`: its price, its open contracts then."""
    pct = hour["now"][tr.OI]
    return dict(market, now=hour["c"], oi_now=hour["oi_from"] * (1 + pct / 100) if hour["oi_from"] and pct is not None else None)


def told(market: dict, hour: dict, see: int) -> "list | None":
    """`[its close, its strength at `see`, may it ring]`; None for an hour no bar would count."""
    #: ITS 24 HOURS' DOLLARS NOT KEPT, counted: the hours judged before this rule was served, its first day alone
    if (hour.get("usd_24h") or DAY_USD) < DAY_USD:
        return None
    s = tr.strength(market, hour, see)[0]
    return None if s < LOWEST else [hour["t"], s, any(stands(proof(hour), hour["t"], market["now"], see))]


# -- what is still true --------------------------------------------------------------------------------------------------------

def proof(hour: dict) -> dict:
    """WHAT AN HOUR RINGS ON, enough to judge it again: the price it opened and closed at, whether it reads 2 or more, its
    level."""
    z = hour["z"][tr.PRICE]
    return {"o": hour["o"], "c": hour["c"], "price": z is not None and abs(round(z, 1)) >= tr.UNUSUAL,
            "level": hour["level"] and {k: hour["level"][k] for k in ("x", "over", "name")}}


def stands(x: dict, close: int, now: "float | None", see: int) -> "tuple[bool, bool]":
    """Are they still true at `see`: `(the price's reading, on the hour's side; the level, held)`."""
    return (x["price"] and now is not None and (now - x["o"]) * (x["c"] - x["o"]) > 0,
            tr.holds(x["level"], close, now, see))


def current(m: dict, prices: dict, see: int) -> "dict | None":
    """THE MESSAGE AS IT IS STILL TRUE AT `see`, its figures as built; None when its first market no longer stands, whose
    place no other takes. `prices`: `{coin: its price now}`; a name whose price is not known goes."""
    price, level = stands(m["still"], m["close_ms"], prices.get(m["coin"]), see)
    if not (price or level):
        return None
    return dict(m, level=m["level"] if level else None,
                also=[x for x in m["also"] if any(stands(x["still"], m["close_ms"], prices.get(x["coin"]), see))])


def roll(kept: dict, markets: dict, close: int, see: int) -> dict:
    """THE HOURS KEPT FOR THE BAR, with those judged since: `{close_ms, from_ms, bars, markets: {coin: {class, day_usd, to,
    hours}}}`, `day_usd` as last read (`trending.day_usd`), `to` the last hour told, `from_ms` since when no hour is missing.
    `markets`: as `trending.strength` reads them. The hour of
    `close` is told as it stands at `see`, one caught up as at its own close. The first run takes the last 24 hours; a hole
    longer than that starts the days again."""
    last = kept.get("close_ms")
    whole = last is not None and close - last <= tr.SHOWN_HOURS * H
    out, was = {}, kept.get("markets") or {}
    for coin in was.keys() | markets.keys():
        m, old = markets.get(coin), was.get(coin) or {}
        to = old.get("to") or 0
        hours = [h for h in old.get("hours") or () if h[0] > close - KEPT_DAYS * DAY]
        for h in sorted(m["hours"] if m else (), key=lambda h: h["t"]):
            if to < h["t"] <= close:
                at_close = h["t"] < close
                got = told(as_closed(m, h) if at_close else m, h, h["t"] + SEEN_MS if at_close else see)
                hours += [got] if got else []
                to = h["t"]
        if hours or to > close - tr.SHOWN_HOURS * H:
            of = m or old
            out[coin] = {"class": of["class"], "day_usd": of.get("day_usd"), "to": to, "hours": hours}
    return {"v": 1, "close_ms": close, "from_ms": kept["from_ms"] if whole else close - tr.SHOWN_HOURS * H,
            "bars": kept.get("bars") or {}, "markets": out}


# -- who rings ---------------------------------------------------------------------------------------------------------------

def rings(markets: dict, bar: float, after: int, until: int, *, only_told: bool) -> dict:
    """`{close: [(strength, coin)]}`, the leader first, of the closes in (after, until]. `markets`: one class's, `{coin:
    [[close, strength, may it ring]]}`, each in time order; `only_told` False counts an hour whatever its price did."""
    out = {}
    for coin, hours in markets.items():
        last = 0
        for t, s, may in hours:
            if s >= bar and (may or not only_told):
                if t - last > AGAIN_HOURS * H and after < t <= until:
                    out.setdefault(t, []).append((s, coin))
                last = t
    return {t: sorted(got, key=lambda x: (x[1] not in LEADERS, -x[0], x[1])) for t, got in out.items()}


def bar(markets: dict, cls: str, day: int, from_ms: int) -> float:
    """THE BAR OF THE DAY THAT STARTS AT `day`: nearest to `A_DAY` messages a day over the days kept before it."""
    first = max(from_ms, day - BAR_DAYS * DAY)
    want = A_DAY[cls] * (day - first) / DAY
    return min(BARS, key=lambda k: (abs(len(rings(markets, k / 100, first, day, only_told=False)) - want), k)) / 100


def of_class(kept: dict, cls: str) -> dict:
    """The hours the class's bar is set on: every market's."""
    return {c: m["hours"] for c, m in kept["markets"].items() if m["class"] == cls}


def ringing(kept: dict, cls: str) -> dict:
    """The hours of its markets that may ring. The most traded contract is chosen among all those kept, quiet now or not:
    a small one never rings because the large one had a quiet day."""
    return {c: m["hours"] for c, m in tr.contracts(
        cls, {c: m for c, m in kept["markets"].items() if m["class"] == cls}).items()}


def set_bar(kept: dict, cls: str) -> float:
    """The bar in force at `kept`'s close, set once a day and kept in it. 00:00 UTC is the day before's last close."""
    day = (kept["close_ms"] - 1) // DAY * DAY
    got = kept["bars"].get(cls)
    if not got or got["day_ms"] != day:
        enough = day - kept["from_ms"] >= BAR_FROM_DAYS * DAY
        got = {"day_ms": day, "own": enough,
               "strength": bar(of_class(kept, cls), cls, day, kept["from_ms"]) if enough else REPLAY_BAR[cls]}
        kept["bars"][cls] = got
    return got["strength"]


# -- the message -------------------------------------------------------------------------------------------------------------

def message(kept: dict, cls: str, markets: dict, see: int, *, written_ms: int) -> "dict | None":
    """THE MESSAGE OF `kept`'S CLOSE, all its facts, no address; None when no market rings. `id`: the message's, one for all
    the markets it names."""
    close, at = kept["close_ms"], set_bar(kept, cls)
    got = rings(ringing(kept, cls), at, close - H, close, only_told=True).get(close)
    if not got:
        return None

    def of(coin):
        hour = next(h for h in markets[coin]["hours"] if h["t"] == close)
        #: ITS LEVEL ONLY WHERE IT HOLDS NOW: one lost by the scan's end is not said again
        x = proof(hour)
        if not stands(x, close, markets[coin]["now"], see)[1]:
            x["level"] = None
        return hour, tr.strip(hour), x

    def change(five):
        return next(x["value"] for x in five if x["label"] == "Price")
    s, coin = got[0]
    hour, five, still = of(coin)
    level = hour["level"] if still["level"] else None
    also = [(c, x, *of(c)[1:]) for x, c in got[1:1 + ALSO]]
    return {"id": dt.event_id(coin, KIND, [], close), "kind": KIND, "class": cls, "coin": coin, "close_ms": close,
            "written_ms": written_ms, "strength": s, "bar": at, "change": change(five), "price": tr.price_text(hour["c"]),
            "level": level and {"words": level["words"], "price": level["price"]}, "strip": five,
            "still": still, "also": [{"coin": c, "change": change(theirs), "strength": x, "still": y}
                                     for c, x, theirs, y in also]}


def _priced(coin: str, text: str) -> str:
    """A price as the Home writes it: a currency's is a rate, no dollar sign."""
    from openinterests.app import ui
    return f"{'' if coin in ui.TAPE_FX else '$'}{Decimal(text):,f}"


def _z(x: float) -> str:
    return "z\u00a0" + ("\u2212" if x < 0 else "") + f"{abs(x):.1f}"


def _name(coin: str) -> str:
    return coin.split(":")[-1]


def text(m: dict, base: str) -> str:
    """AS VINCENT VALIDATED IT: the market's hour, its z and its price; the level; a line a reading at 2 or more; « Also »."""
    price = next(x for x in m["strip"] if x["label"] == "Price")
    lines = [f"<b>{escape(_name(m['coin']))} {m['change']} in 1h</b>" + (f", {_z(price['z'])}" if price["strong"] else "")
             + f", {_priced(m['coin'], m['price'])}"]
    if m["level"]:
        lines.append(f"{m['level']['words']}, {_priced(m['coin'], m['level']['price'])}")
    lines += [f"{x['label']} {x['value']}, {_z(x['z'])}" for x in m["strip"] if x["strong"] and x is not price]
    if m["also"]:
        lines += ["", "Also " + ", ".join(
            f'<a href="{escape(tx.asset_url(base, x["coin"], m["id"]), quote=True)}">{escape(_name(x["coin"]))}</a>'
            f"\u00a0{x['change']}" for x in m["also"])]
    return "\n".join(lines)


def messages(_close_ms: int, lines: list, base: str) -> list:
    """`send.deliver`'s `compose`: a line, a message."""
    return [{"text": text(m, base), "buttons": [(f"View {_name(m['coin'])}", tx.asset_url(base, m["coin"], m["id"]))],
             "events": [m["id"]]} for m in (x["event"] for x in lines)]
