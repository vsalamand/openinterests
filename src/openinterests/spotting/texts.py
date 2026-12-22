"""THE ALERT'S TEXTS (technical design AD-20): the copywriter's validated templates (ux-epic-spotting-notifications,
copy/COPY.md, section 1, compact form validated by Vincent on 2026-12-16), each figure filled by code. One close gives
one message, or consecutive messages split between two events; the HTML Telegram parses, its URL buttons and a
plain-text form for a parse error."""
from __future__ import annotations

import re
from datetime import datetime, timezone
from decimal import Decimal
from html import escape
from urllib.parse import quote

from openinterests.spotting.detect import BREAK_HOLD, FUNDING_FLIP, RECLAIM

#: `tg.event_emoji`: one per event type, the same for a high and a low, never a side
EMOJI = {RECLAIM: "🧹", BREAK_HOLD: "💥", FUNDING_FLIP: "🔄"}
EVENT_WORDS = {RECLAIM: "swept", BREAK_HOLD: "broke and held"}
#: `tg.fold`: from 5 events, the first 3 shown and the rest folded
FOLD_FROM, SHOWN = 5, 3
#: `tg.button`: 3 at most, one per market shown
BUTTONS = 3
#: `tg.readings`: a detail line breaks between two items once it would pass 36 characters
LINE_CHARS = 36
#: TELEGRAM'S 4,096 CHARACTERS, WITH ROOM: the HTML's own length is counted, longer than what Telegram counts
MESSAGE_CHARS = 3_900
#: SP-REQ-14: no word that advises a direction; the asset page's reading names (« Spot buying », « New longs ») stay as
#: the page writes them, so the list holds the words of an advice, never a side's name
DIRECTION_WORDS = ("bullish", "bearish", "buy", "sell", "long entry", "short entry", "go long", "go short", "enter",
                   "entry", "target", "take profit", "pump", "dump", "moon", "rally", "breakout", "breakdown",
                   "uptrend", "downtrend", "recommended", "recommend", "signal", "opportunity")
#: THE TWO NAMES SP-REQ-14 EXEMPTS (round 29, Vincent's « ok » of 2026-12-22; `market_data.ALERT_DIVERGENCE`): a
#: pattern's standard name, « Bullish RSI div 1h », « Bearish RSI div 4h », exactly so; any other side word stays banned
EXEMPT_NAMES = re.compile(r"(?<![\w])(?:Bullish|Bearish) RSI div (?:1h|4h|1D)(?![\w])")


#: `asset.mark.swept`, `asset.mark.held`, `asset.mark.funding` (COPY.md): the event named, without its level or sign
#: when its record is not read
MARK_KIND = {RECLAIM: "Swept", BREAK_HOLD: "Broke and held", FUNDING_FLIP: "Funding flipped"}


def mark(event: dict) -> str:
    """THE EVENT NAMED (`asset.mark.*`): « Swept PDL », « Broke and held PDH · PWH », « Funding flipped positive »; the
    Home's mark names it so for screen readers (story 7.6)."""
    if event["kind"] == FUNDING_FLIP:
        sign = "negative" if Decimal(str(event["mean_rate"])) < 0 else "positive"
        return f"{MARK_KIND[FUNDING_FLIP]} {sign}"
    return f"{MARK_KIND[event['kind']]} {' · '.join(x['name'] for x in event['levels'])}"


def close_time(close_ms: int) -> str:
    return datetime.fromtimestamp(close_ms / 1000, timezone.utc).strftime("%H:%M")


def asset_url(base: str, coin: str, event_id: str) -> str:
    """Contract `alert_link`: the market and the event id only, never a figure (AD-7). THE ASSET PAGE'S OWN ADDRESS
    (`ui.asset_href`'s slug and its slash): `xyz:GOLD` quoted as `xyz%3AGOLD` was redirected to `xyz-3agold`, « Not
    found » on Mainnet (Vincent, 2026-12-20)."""
    from openinterests.app import ui
    return f"{base.rstrip('/')}/asset/{ui.slug(coin)}/?spot={quote(event_id, safe='')}"


def _price(x) -> str:
    from openinterests.app import ui
    return ui.price_text(Decimal(str(x)))


def _rate(x) -> str:
    from openinterests.app import asset_page
    return asset_page.funding_text(Decimal(str(x)))[0]


def _coin(coin: str, url: "str | None") -> str:
    """`tg.link`: the coin bold; a folded block's coin is its link, underlined."""
    c = escape(coin)
    return f'<a href="{escape(url, quote=True)}"><b><u>{c}</u></b></a>' if url else f"<b>{c}</b>"


def line_one(event: dict, url: "str | None" = None) -> str:
    """`tg.level_line`, `tg.level_line_two`, `tg.funding_line`."""
    coin = _coin(event["coin"], url)
    if event["kind"] == FUNDING_FLIP:
        sign = "negative" if Decimal(event["mean_rate"]) < 0 else "positive"
        return f"{EMOJI[FUNDING_FLIP]} {coin} funding flipped {sign}"
    names = " · ".join(x["name"] for x in event["levels"])
    return f"{EMOJI[event['kind']]} {coin} {EVENT_WORDS[event['kind']]} {names} {_price(event['levels'][0]['price'])}"


#: A FUNDING FLIP'S WINDOW, ITS MEAN'S (`spotting.facts.WINDOW`): its line « 24h: mean x » whatever the style
FUNDING_WINDOW = "24h"


def detail(event: dict, readings: list, window: "str | None" = None) -> list:
    """`tg.level_close` or `tg.funding_mean`, then `tg.readings`: items joined by « · », a new line before an item that
    would take the line past 36 characters. THE READINGS' WINDOW LEADS THEM ONCE, AS A LABEL (epic-pre-order-review S5,
    PO-OQ-3; framing 99-pre-order-review-s5, validated by Vincent on 2026-12-20): a level event read on another window
    than its closed hour (`window`, the account's Swing: « 24h »): « Close $x » alone on its line, then « 24h: » and
    the readings; a funding flip: « 24h: mean x », its readings after it on that line, whatever the style. The closed
    hour (`window` None, Intraday): « Close $x · readings », as served."""
    if event["kind"] == FUNDING_FLIP:
        lines, rest = [f"{FUNDING_WINDOW}: mean {_rate(event['mean_rate'])}"], list(readings)
    elif window and readings:
        lines, rest = [f"Close {_price(event['close'])}", f"{window}: {readings[0]}"], list(readings[1:])
    else:
        lines, rest = [f"Close {_price(event['close'])}"], list(readings)
    for words in rest:
        if len(lines[-1]) + 3 + len(words) > LINE_CHARS:
            lines.append(words)
        else:
            lines[-1] += f" · {words}"
    return [escape(x) for x in lines]


def block(line: dict, url: "str | None" = None) -> str:
    return "\n".join([line_one(line["event"], url), *detail(line["event"], line["readings"], line.get("window"))])


def header(close_ms: int, events: list, *, continued: bool = False) -> str:
    """`tg.header`, `tg.header_split`: the close time, and the count of each event type of the whole close when it holds
    more than one event."""
    head = f"1h close · {close_time(close_ms)} UTC"
    if continued:
        return f"<b>{head} · continued</b>"
    if len(events) > 1:
        counts = [f"{EMOJI[k]}{n}" for k in (RECLAIM, BREAK_HOLD, FUNDING_FLIP)
                  if (n := sum(1 for e in events if e["kind"] == k))]
        head += " · " + " ".join(counts)
    return f"<b>{head}</b>"


def messages(close_ms: int, lines: list, base: str) -> list:
    """THE MESSAGES OF ONE CLOSE, in the lines' order (already sorted): `[{text, buttons: [(label, url)], events: [ids]}]`.
    `lines`: `[{event, readings: [words], window?}]` (`window`: the readings' when not the closed hour, S5). Nothing
    dropped (SP-REQ-23): every line is in one message."""
    if not lines:
        return []
    events = [x["event"] for x in lines]
    url = {x["event"]["id"]: asset_url(base, x["event"]["coin"], x["event"]["id"]) for x in lines}
    shown = lines if len(lines) < FOLD_FROM else lines[:SHOWN]
    folded = [] if len(lines) < FOLD_FROM else lines[SHOWN:]
    buttons, coins = [], []
    for x in shown:
        coin = x["event"]["coin"]
        if coin not in coins and len(buttons) < BUTTONS:
            coins.append(coin)
            buttons.append((f"Open {coin}", url[x["event"]["id"]]))
    #: A SHOWN BLOCK WHOSE MARKET HAS NO BUTTON (a fourth market in a four-event close) keeps its coin's link
    shown_blocks = [block(x, None if x["event"]["coin"] in coins else url[x["event"]["id"]]) for x in shown]
    folded_blocks = [block(x, url[x["event"]["id"]]) for x in folded]
    out, head = [], header(close_ms, events)
    body = "\n\n".join(shown_blocks)
    ids = [x["event"]["id"] for x in shown]
    quote_open = "<blockquote expandable>"
    current, current_ids = [], []

    def text(head_, body_, folded_):
        parts = [head_] + ([body_] if body_ else [])
        if folded_:
            parts.append(quote_open + "\n\n".join(folded_) + "</blockquote>")
        return "\n\n".join(parts)
    for x, b in zip(folded, folded_blocks):
        if current and len(text(head, body, current + [b])) > MESSAGE_CHARS:
            out.append({"text": text(head, body, current), "buttons": buttons, "events": ids + current_ids})
            head, body, ids, buttons, current, current_ids = header(close_ms, events, continued=True), "", [], [], [], []
        current.append(b)
        current_ids.append(x["event"]["id"])
    out.append({"text": text(head, body, current), "buttons": buttons, "events": ids + current_ids})
    return out


def plain(html: str) -> str:
    """The message without its HTML, for Telegram's parse error (AD-9): the tags dropped, the entities read."""
    from html import unescape
    return unescape(re.sub(r"<[^>]+>", "", html))


def direction_words(text: str) -> list:
    """The words of the direction list a text holds (AD-20's negative test), the two exempt names (`EXEMPT_NAMES`) left
    out."""
    low = EXEMPT_NAMES.sub(" ", plain(text)).lower()
    return [w for w in DIRECTION_WORDS if re.search(rf"(?<![\w]){re.escape(w)}(?![\w])", low)]


#: `tg.linked` (COPY.md §1, round 11): the chat linked, its account named, the alerts on and when they come, then the
#: legend of the three emojis in the alert lines' own words, three short lines
LINKED_TITLE, LINKED_2 = "Connected", "Watchlist alerts on · each 1h close"
LEGEND = (f"{EMOJI[RECLAIM]} Swept", f"{EMOJI[BREAK_HOLD]} Broke and held", f"{EMOJI[FUNDING_FLIP]} Funding flipped")


def short(address: str) -> str:
    """An address as the account menu shows it: « 0x2e50…6ba7 »."""
    a = str(address or "")
    return f"{a[:6]}…{a[-4:]}" if len(a) > 12 else a


def linked(address: str) -> str:
    """`tg.linked`: « <b>Connected</b> · 0x2e50…6ba7 », « Watchlist alerts on · each 1h close », a blank line, the
    legend."""
    return (f"<b>{LINKED_TITLE}</b> · {escape(short(address))}\n{escape(LINKED_2)}\n\n"
            + "\n".join(escape(x) for x in LEGEND))
