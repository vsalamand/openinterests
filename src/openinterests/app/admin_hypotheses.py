"""THE ADMIN'S HYPOTHESIS REGISTRY AND ONE HYPOTHESIS'S PAGE — the A1 mockups validated by Vincent on 2026-11-30, night
(`openinterests-reviews/77-trade-like-a-machine/v2/build/A1/`; `81-trading-intelligence/DECISIONS-2026-11-30.md`:
« Registre Admin et page individuelle d'une hypothèse : GO. Conserve la clarification O71 sur le statut In view. »;
O71, « Objections O67 à O72 »: the hypothesis retained for its market is told apart from those shown in the Home's
selection, and what either means for an ended one).
The engine settings of A1 are not here: A2 takes them over, not validated yet.

- The registry (`registry_page`): the cards Watching (now), Ready (living, how many in zone) and Ended (the period);
  the filters Market, Side, Scenario, State, End reason (the engine's reasons, grouped by the state they end, each
  counted over the period, zeros included), Version and Selection (O71: Retained, On Home); the rows sorted by their
  last registry line, « Last UTC ▾ », and nothing else; each with its marks « On Home » or « Retained » (A1's « In
  view », told apart by O71) and « Not published ».
- One hypothesis (`hypothesis_page`): the product's chart (the asset page's, `market_page.chart_html`) with its level
  and contacts, birth, confirmation, the plan from the worst entry (stop, target, zone), the idea's end, the
  theoretical position's fill and exit; the cards Hypothesis, Plan (« Net RR from worst entry ») and Position
  (« Net R from fill »); the registry lines as the engine wrote them, each with its version.

Rendered from what `ideas/hypothesis_registry.py` reads back from the files the passes write; decides nothing, writes
nothing. Every figure a label or a ⓘ states is read in the hypothesis's own version (O56). UNKNOWN IS NEVER FLAT: a
file not read is said « Not read », never shown as zero or « No ». Interface text in English; no explanatory text;
secondary information behind a ⓘ; never « ≤ » nor « ≈ » before a figure.
"""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from urllib.parse import quote, urlencode

from openinterests.app import asset_page, ui
from openinterests.ideas import hypotheses as hx
from openinterests.ideas import system_rules
from openinterests.market import chart

D = Decimal
H, H4, DAY = hx.H, hx.H4, hx.DAY
h = ui.h

#: WHERE THE ADMIN SERVES ITS PAGES (`scripts/machine/hypotheses_admin.py`)
BASE = "/hypotheses/"
STYLE_FILE = "admin.css"
#: A SYSTEM'S NAME AS THE ADMIN SAYS IT (A1)
SYSTEM_NAMES = {hx.SYSTEM: "Break / Bounce"}
#: THE PERIODS OF THE REGISTRY (A1: 7d · 30d · 90d · All time), the first the default
PERIODS = (("7d", "7d", 7 * DAY, "7 days"), ("30d", "30d", 30 * DAY, "30 days"), ("90d", "90d", 90 * DAY, "90 days"),
           ("all", "All time", None, "All time"))
#: THE ROWS SHOWN BEFORE « See all » (A1)
SHOWN = 24
#: A JUDGMENT OLDER THAN THIS IS SAID: the passes run each hour, three minutes after its close, and retry within it
STALE_MS = 2 * H

#: THE ENGINE'S END REASONS (`ideas/hypotheses.py`), BY THE STATE THE HYPOTHESIS ENDED IN — every one it can write,
#: counted even when zero (A1)
ENDS_WATCHING = (hx.INVALIDATED, hx.TREND_TURNED, hx.OUT_OF_WINDOW, hx.EVENT_NOT_JUDGED,
                 "plan refused: " + hx.NOT_READ_PLAN, "plan refused: " + hx.RR_BELOW,
                 "plan refused: " + hx.TARGET_IN_ZONE, "plan refused: " + hx.STOP_TOO_FAR,
                 "plan refused: " + hx.NO_TARGET, hx.MARKET_TAKEN)
ENDS_READY = (hx.LATE, hx.STOP, hx.TARGET, hx.VALIDITY, hx.INVALIDATED)
#: THE ENGINE'S OBJECTIVES IN SHORT WORDS (`hypotheses._target`)
TARGET_WORDS = {"next strong level": "next level", "credible higher-scale level": "higher-scale level",
                "projection: level + height to the floor": "projection", "the range's other edge": "range edge"}

RR_TIP = "Reward over risk, both from the worst entry of the zone · fees included"
NET_R_TIP = "Exit minus fill, over 1 R · 1 R = worst entry to stop · fees and funding included"
RETAINED_TIP = "The engine's one hypothesis for its market at a 4H close · its living Ready, else its trigger nearest the price"
ON_HOME_TIP = "In the Home's Retail selection at a 4H close · the Ready of the published universes, then the first five Watching"
ZONE_TIP = "Event's close → worst entry"


# -- « In view », told apart (O71): ONE PLACE ------------------------------------------------------------------------

RETAINED, ON_HOME = "retained", "on_home"
#: THE HOME NOW (product review): on the Home at the last close, and alive — the Retail selection as it stands
HOME_NOW = "home_now"


def selection(x: dict, known: bool = True) -> "dict | None":
    """A1'S « IN VIEW », AS O71 TELLS IT APART — THE ONE PLACE ITS MEANING IS DECIDED (Vincent, 2026-11-30, night:
    « Distingue l'hypothèse retenue par marché de celles effectivement affichées dans la sélection Retail de la Home.
    Clarifie également la signification historique de ce statut pour les hypothèses terminées. »):
    - `retained` (« Retained for its market »): the engine's one hypothesis for its market at a 4h close
      (`hypotheses.view`: its living Ready, else its trigger nearest the price), Stocks and Indices included;
    - `on_home` (« Shown on the Home »): in the Home's Retail selection at a 4h close (`hypotheses.home`: the Ready of
      the published universes, then the first five Watching); shown implies retained, never the reverse;
    each at THE LAST 4h CLOSE IT WAS ALIVE AT — the last close kept for a living one, the last 4h close before its end
    for an ended one (`hypothesis_registry.hypotheses`, `last_alive_close`) —: True, False, or None when that close has
    no selection line (« not read », never « no »); and the 4h closes it held, its history. None altogether when the
    selection lines could not be read at all (`known` False)."""
    if not known:
        return None

    def at(v):
        return None if v is None else v is True
    return {RETAINED: at(x.get("retained_at_last_close")), ON_HOME: at(x.get("on_home_at_last_close")),
            "retained_closes": sorted(x.get("retained_closes") or ()),
            "on_home_closes": sorted(x.get("on_home_closes") or ()), "last": x.get("last_alive_close")}


def selection_text(s: "dict | None", key: str, at_end: str) -> str:
    """A STATUS AND ITS HISTORY, IN WORDS (O71): « Yes at its end · 12 closes · 21 Nov 16:00 → 30 Nov 12:00 UTC »; the
    status not read said so, never « No »."""
    if s is None:
        return "Not read"
    word = "Not read" if s[key] is None else "Yes" if s[key] else "No"
    closes = s[f"{key}_closes"]
    n = len(closes)
    out = f'{word} {at_end} · {n} close{"" if n == 1 else "s"}'
    if n:
        #: FIRST AND LAST, NEVER A RANGE: the closes it held need not follow each other (second product pass)
        out += (f" · {when(closes[0])} UTC" if n == 1 else f" · first {when(closes[0])} · last {when(closes[-1])} UTC")
    return out


def selected(x: dict, which: str, known: bool = True) -> bool:
    """The Selection filter: `retained` keeps every hypothesis retained at its last living close (those on the Home
    included), `on_home` those on the Home."""
    if which == HOME_NOW:
        return x.get("state") != hx.ENDED and selected(x, ON_HOME, known)
    s = selection(x, known)
    return bool(s and s[which] is True)


# -- words ----------------------------------------------------------------------------------------------------------

def when(ms_, fmt: str = "%-d %b %H:%M") -> str:
    return datetime.fromtimestamp(int(ms_) / 1000, timezone.utc).strftime(fmt)


def price(x) -> str:
    return "—" if x is None else ui.price_text(x)


def r_text(x) -> str:
    """An R figure, signed, to two decimals (the engine's value rounded); more, up to six, when two would read
    « 0.00 » for a figure that is not zero (an hour's funding in R)."""
    v = D(str(x))
    places = 2
    q = abs(v).quantize(D(1).scaleb(-places))
    while v and not q and places < 6:
        places += 1
        q = abs(v).quantize(D(1).scaleb(-places))
    return f'{"+" if v > 0 else "−" if v < 0 else ""}{q}'


_PARAMS: dict = {}


def params(system_id: str, version) -> dict:
    """A version's parameters (`hypotheses.parameters`), {} when the version cannot be loaded: a figure not read is
    left out of its words, never guessed."""
    key = (system_id, version)
    if key not in _PARAMS:
        try:
            _PARAMS[key] = hx.parameters(system_rules.load(system_id, int(version)))
        except (system_rules.RulesRefusal, TypeError, ValueError):
            _PARAMS[key] = {}
    return _PARAMS[key]


def reason_label(reason: str, p: "dict | None" = None) -> str:
    p = p or {}
    rr = p.get("min_net_rr")
    return {hx.INVALIDATED: "Invalidated", hx.TREND_TURNED: "4H trend reversed",
            hx.OUT_OF_WINDOW: "Level out of window", hx.EVENT_NOT_JUDGED: "Event close not judged",
            "plan refused: " + hx.NOT_READ_PLAN: "Refused · not read",
            "plan refused: " + hx.RR_BELOW: f"Refused · net RR under {rr}" if rr is not None
            else "Refused · net RR under minimum",
            "plan refused: " + hx.TARGET_IN_ZONE: "Refused · target in zone",
            "plan refused: " + hx.STOP_TOO_FAR: "Refused · stop too far",
            "plan refused: " + hx.NO_TARGET: "Refused · no target", hx.MARKET_TAKEN: "Market taken",
            hx.LATE: "Late", hx.STOP: "Stop", hx.TARGET: "Target", hx.VALIDITY: "Validity"}.get(reason, reason)


def reason_tip(reason: str, p: "dict | None" = None) -> str:
    """ONE LINE BEHIND A ⓘ, IN PLAIN WORDS (A1; O58 for « Market taken », D6 for « Late », `hypotheses.plan` for the
    stop), its figures read in the hypothesis's version — a figure not read leaves its line out."""
    p = p or {}
    out = {hx.MARKET_TAKEN: "An earlier Ready's theoretical position still holds this market",
           hx.LATE: "Price past the entry zone's far edge, toward the target",
           hx.TREND_TURNED: "4H trend turned against its side",
           hx.EVENT_NOT_JUDGED: "Its Break's first close beyond the level fell on a close not judged · never confirmed later",
           "plan refused: " + hx.NOT_READ_PLAN: "Daily candles not read at confirmation · no target could be chosen",
           "plan refused: " + hx.TARGET_IN_ZONE: "Target inside the entry zone",
           "plan refused: " + hx.NO_TARGET: "No level nor projection beyond the entry"}
    if p.get("window_candles") is not None:
        out[hx.OUT_OF_WINDOW] = f'Last contact older than the {p["window_candles"]} candles of 4 hours read'
    if p.get("ready_validity_4h") is not None:
        out[hx.VALIDITY] = f'{p["ready_validity_4h"]} candles of 4 hours without another end'
    if p.get("min_net_rr") is not None:
        out["plan refused: " + hx.RR_BELOW] = f'Net RR from worst entry under {p["min_net_rr"]}'
    if p.get("max_stop_distance") is not None:
        pct = (D(str(p["max_stop_distance"])) * 100).normalize()
        out["plan refused: " + hx.STOP_TOO_FAR] = (f"Stop over {pct:f} % from the event's close, on the wrong side of "
                                                   "it, or a Break without a fine pivot")
    return out.get(reason, "")


def target_words(kind, side: str) -> str:
    """The engine's `target_kind` in short words; the extreme since the last contact is a high for a long, a low for a
    short (`hypotheses._target`)."""
    if kind == "extreme since the level's last contact":
        return "high since last contact" if side == "long" else "low since last contact"
    return TARGET_WORDS.get(kind, kind or "")


def state_text(x: dict) -> "tuple[str, str]":
    """A hypothesis's state, its words and its class: Watching; Ready while it lives — In zone, Out of zone, or Not read
    when no view carries its execution state (never « In zone »); else Ended with the engine's reason."""
    if x["state"] == hx.WATCHING:
        return "Watching", "w"
    if x["state"] == hx.READY:
        e = (x.get("execution") or {}).get("state")
        word = {hx.EXECUTABLE: "In zone", hx.OUT_OF_ZONE: "Out of zone"}.get(e, "Not read")
        return f"Ready · {word}", "r"
    return f'Ended · {reason_label(x["ended"]["reason"], params(x["system_id"], x["version"]))}', "e"


def position_cell(x: dict) -> str:
    """The position as the registry says it: net R from the fill and its exit, Open, Pending (its idea lives, not
    filled), Not filled, or « — » (no Ready, no position)."""
    p = x.get("position")
    if not p:
        return "—"
    if p["status"] == "exited":
        kind = str(p.get("exit_kind") or "").capitalize()
        if p.get("evaluated") and p.get("net_r") is not None:
            return f'{r_text(p["net_r"])} · {kind}'
        return f"— · {kind}"
    return {"open": "Open", "pending": pending_word(x), "unfilled": "Not filled"}.get(p["status"], "—")


def pending_word(x: dict) -> str:
    """NO POSITION LINE YET: « Pending » while its idea lives; once its idea ended — an end an hourly pass wrote — its
    position is judged at the next 4h close, unknown until then, never « Pending » (review of d4178e61, finding 5)."""
    return "Not judged yet" if x.get("state") == hx.ENDED else "Pending"


def published(x: dict) -> "bool | None":
    """A Ready's publication: False for a universe held (spec §9.4), None before any Ready."""
    return None if "ready" not in x else x["ready"].get("publishable") is not False


def marks(x: dict, known: bool = True) -> str:
    s = selection(x, known)
    #: TWO MARKS, NEVER ONE FOR THE OTHER (O71): retained, shown on the Home; a status not read said so
    if s is None or s[RETAINED] is None:
        out = '<i class="nst">Selection not read</i>'
    else:
        #: AN ENDED ONE'S MARKS IN THE PAST (O71, its historical meaning; product review): at its last living close
        was = x.get("state") == hx.ENDED
        out = ((f'<i class="nst">{"Was retained" if was else "Retained"}</i>' if s[RETAINED] else "")
               + (f'<i class="nst">{"Was on Home" if was else "On Home"}</i>' if s[ON_HOME] else ""))
    if published(x) is False:
        out += '<i class="nst">Not published</i>'
    return out


def side_pill(side: str) -> str:
    return asset_page.pill("Short" if side == "short" else "Long")


def info(text: str) -> str:
    return ui.info(text) if text else ""


def href_of(identity: str, q: "dict | None" = None) -> str:
    """A hypothesis's address, carrying the registry's period and filters it was opened from, so that « Hypotheses »
    leads back to the registry as it was left."""
    kept = link(q or {})[len(BASE):]
    return BASE + quote(identity, safe="") + kept


def row_anchor(identity: str) -> str:
    """A row's anchor in the registry: the way back lands on the row it left (product review)."""
    import re
    return "r-" + re.sub(r"[^A-Za-z0-9_-]", "-", identity)


# -- the registry ---------------------------------------------------------------------------------------------------

def period_of(q: dict) -> tuple:
    return next((p for p in PERIODS if p[0] == q.get("period")), PERIODS[0])


def in_period(x: dict, *, now_ms: int, span) -> bool:
    """Living, or ended within the period."""
    return span is None or x["state"] != hx.ENDED or x["ended"]["at"] >= now_ms - span


def end_key(x: dict) -> "str | None":
    return f'{x["ended"].get("state")}:{x["ended"]["reason"]}' if x["state"] == hx.ENDED else None


def _chosen(q: dict, name: str) -> list:
    return [v for v in str(q.get(name) or "").split(",") if v]


def filtered(rows: list, q: dict, *, known: bool = True) -> list:
    """The rows the filters keep: the market searched, the side, scenario, state, end reasons, version, in view."""
    text = str(q.get("q") or "").strip().upper()
    reasons = set(_chosen(q, "reason"))
    out = []
    for x in rows:
        if text and text not in x["coin"].upper():
            continue
        if q.get("side") and x["side"] != q["side"]:
            continue
        if q.get("scenario") and x["scenario"] != q["scenario"]:
            continue
        if q.get("state") and x["state"] != q["state"]:
            continue
        if reasons and end_key(x) not in reasons:
            continue
        if q.get("version") and str(x["version"]) != str(q["version"]):
            continue
        if known and q.get("selection") in (RETAINED, ON_HOME, HOME_NOW) and not selected(x, q["selection"], known):
            continue
        out.append(x)
    return out


def link(q: dict, **changes) -> str:
    """The registry's address with `changes` applied (None removes a key); the period and filters kept."""
    k = {**q, **changes}
    k = {a: v for a, v in k.items() if v not in (None, "") and a in ("period", "q", "side", "scenario", "state",
                                                                      "reason", "version", "selection", "all")}
    return BASE + ("?" + urlencode(sorted(k.items())) if k else "")


CHEV = '<svg viewBox="0 0 24 24" class="chev" aria-hidden="true"><path d="M6 9l6 6 6-6"/></svg>'


def _menu(name: str, word: str, title: str, items: str, on: bool) -> str:
    """A FILTER AND ITS MENU — the product's menu (`.cpop`, a sheet on a phone), opened in place (`<details>`)."""
    return (f'<details class="fw1"><summary class="flt{" on" if on else ""}"><em>{h(name)}</em><b>{h(word)}</b>{CHEV}'
            f'</summary><div class="cscrim"></div><div class="cpop" role="dialog" aria-label="{h(title)}">'
            f'<div class="ph3">{h(title)}</div><div class="plist sw">{items}</div></div></details>')


def info_span(text: str) -> str:
    """A ⓘ INSIDE A LINK (a menu's item): the product's ⓘ as a span — never a button inside a link (A1's `tipi`)."""
    return (f'<span class="oii" role="button" tabindex="0" aria-label="More" data-tip="{h(text)}">{ui.ICON_INFO}</span>'
            if text else "")


def _item(label: str, href: str, on: bool, count=None, tip: str = "") -> str:
    n = f'<span class="ed">{count}</span>' if count is not None else ""
    return (f'<a class="pi{" on" if on else ""}" href="{h(href)}"><span class="mi1">{h(label)}{info_span(tip)}</span>{n}</a>')


def filters(q: dict, period_rows: list, versions: list, *, known: bool) -> str:
    #: THE MENU'S FIGURES, the version in force's (the last one a hypothesis carries): each row's own on its line
    p_ = params(hx.SYSTEM, versions[-1]) if versions else {}
    def one(name, key, choices, tips=None):
        cur = q.get(key) or ""
        word = next((lab for val, lab in choices if val == cur), "All")
        items = _item("All", link(q, **{key: None, "all": None}), not cur)
        items += "".join(_item(lab, link(q, **{key: val, "all": None}), cur == val, tip=(tips or {}).get(val, ""))
                         for val, lab in choices)
        return _menu(name, word, name, items, bool(cur))
    counts: dict = {}
    for x in period_rows:
        k = end_key(x)
        if k:
            counts[k] = counts.get(k, 0) + 1
    chosen = _chosen(q, "reason")

    def reason(st, r):
        key = f"{st}:{r}"
        nxt = [c for c in chosen if c != key] if key in chosen else chosen + [key]
        return _item(reason_label(r, p_), link(q, reason=",".join(nxt) or None, all=None), key in chosen,
                     counts.get(key, 0), reason_tip(r, p_))
    ended = sum(counts.values())
    # a reason the engine writes but this list does not know is still counted and offered, never dropped
    known_keys = {f"{hx.WATCHING}:{r}" for r in ENDS_WATCHING} | {f"{hx.READY}:{r}" for r in ENDS_READY}
    other = sorted(k for k in counts if k not in known_keys)
    items = (_item("All", link(q, reason=None, all=None), not chosen, ended)
             + '<div class="pgrp">Watching</div>' + "".join(reason(hx.WATCHING, r) for r in ENDS_WATCHING)
             + '<div class="pgrp">Ready</div>' + "".join(reason(hx.READY, r) for r in ENDS_READY)
             + "".join(reason(*k.split(":", 1)) for k in other))
    reason_menu = _menu("End reason", f"{len(chosen)} selected" if chosen else "All", "End reason", items, bool(chosen))
    chosen_sel = one("Selection", "selection", ((HOME_NOW, "On Home now"), (RETAINED, "Retained"), (ON_HOME, "On Home")),
                     {HOME_NOW: "Alive and in the Home's selection at the last close",
                      RETAINED: "At its last living close · ended ones included",
                      ON_HOME: "At its last living close · ended ones included"}) if known else ""
    search = (f'<form class="srch" method="get" action="{BASE}" role="search">{ui.ICON_SEARCH}'
              f'<input name="q" value="{h(q.get("q") or "")}" placeholder="Market" autocomplete="off" aria-label="Market">'
              + "".join(f'<input type="hidden" name="{k}" value="{h(v)}">' for k, v in sorted(q.items())
                        if k in ("period", "side", "scenario", "state", "reason", "version", "selection") and v)
              + '</form>')
    return ('<div class="filt">' + search
            + one("Side", "side", (("long", "Long"), ("short", "Short")))
            + one("Scenario", "scenario", ((hx.BREAK, "Break"), (hx.BOUNCE, "Bounce")))
            + one("State", "state", ((hx.WATCHING, "Watching"), (hx.READY, "Ready"), (hx.ENDED, "Ended")))
            + reason_menu
            + one("Version", "version", tuple((str(v), str(v)) for v in versions))
            + chosen_sel + '</div>')


def card(title: str, value: str, sub: str, tip: str, *, stale: bool = False) -> str:
    return (f'<div class="kc{" stale" if stale else ""}"><span class="kt">{h(title)}{info(tip)}</span>'
            f'<b class="kv2">{value}</b><span class="ks"><span class="dl">{sub}</span></span></div>')


def judged_at(views: "dict | None") -> "int | None":
    """The last close or hour the passes judged (the views written last), None when not read."""
    if not views:
        return None
    got = [v for v in (views.get("close_ms"), views.get("hour_ms")) if isinstance(v, int)]
    return max(got) if got else None


def next_close(now_ms: int) -> int:
    return now_ms // H4 * H4 + H4


def registry_page(hyps: "dict | None", *, now_ms: int, q: "dict | None" = None, views: "dict | None" = None,
                  known: bool = True) -> str:
    """THE REGISTRY (A1). `hyps`: `hypothesis_registry.hypotheses`, None when the registry could not be read (« Not
    read », never an empty registry); `views`: the views written last (`hypotheses_pass.views_doc`), whose instant
    says whether the passes are late (« At … UTC », the cards dimmed) or not read; `known`: whether the in-view lines
    were read."""
    q = dict(q or {})
    key, word, span, said = period_of(q)
    bar = "".join(f'<a class="{"on" if k == key else ""}" href="{h(link(q, period=None if k == PERIODS[0][0] else k, all=None))}">{w}</a>'
                  for k, w, _s, _d in PERIODS)
    head = f'<div class="phead"><h1>Hypotheses</h1><span class="grow"></span><div class="pbar">{bar}</div></div>'
    if hyps is None:
        cards = "".join(card(t, "—", "Not read", "") for t in ("Watching", "Ready", "Ended"))
        return head + f'<div class="kg k3">{cards}</div><div class="cempty">Registry not read</div>'
    rows_all = list(hyps.values())
    period_rows = [x for x in rows_all if in_period(x, now_ms=now_ms, span=span)]
    versions = sorted({x["version"] for x in rows_all})
    flt = filters(q, period_rows, versions, known=known)
    if not rows_all:
        cards = "".join(card(t, "0", s, "") for t, s in (("Watching", "Now"), ("Ready", "0 in zone"), ("Ended", said)))
        return (head + flt + f'<div class="kg k3">{cards}</div>'
                f'<div class="cempty">No hypothesis · first close {when(next_close(now_ms), "%H:%M")} UTC</div>')
    at = judged_at(views)
    stale = at is None or now_ms - at > STALE_MS
    living = [x for x in rows_all if x["state"] == hx.READY]
    in_zone = sum((x.get("execution") or {}).get("state") == hx.EXECUTABLE for x in living)
    unread = sum((x.get("execution") or {}).get("state") not in (hx.EXECUTABLE, hx.OUT_OF_ZONE) for x in living)
    #: LATE PASSES SAID WITH THEIR DELAY (product review): the close judged last and how long ago
    now_word = ("Last close not read" if at is None
                else f"At {when(at)} UTC · {(now_ms - at) // H} h ago" if stale else "Now")
    ready_word = f"{in_zone} in zone" + (f" · {unread} not read" if unread else "")
    cards = (card("Watching", str(sum(x["state"] == hx.WATCHING for x in rows_all)), now_word, "Alive at the last close",
                  stale=stale)
             + card("Ready", str(len(living)), ready_word, "Confirmed and not ended · in zone at the last close",
                    stale=stale)
             + card("Ended", str(sum(x["state"] == hx.ENDED for x in period_rows)), said,
                    "Ended in the period, with the engine's reason"))
    rows = filtered(period_rows, q, known=known)
    #: THE SORT THE HEADER SAYS, AND NO OTHER: « Last UTC ▾ », the hypothesis's last registry line, newest first
    rows.sort(key=lambda x: (-x["last"], x["coin"], x["id"]))
    shown = rows if q.get("all") else rows[:SHOWN]
    body = "".join(
        f'<a class="hr1" id="{h(row_anchor(x["id"]))}" href="{h(href_of(x["id"], q))}">{ui.logo(x["coin"])}<b>{h(ui.short(x["coin"]))}</b>{side_pill(x["side"])}'
        f'<span class="sc1">{h(x["scenario"].capitalize())}</span><span class="tn hm2">{h(x["version"])}</span>'
        f'<span class="st1 {state_text(x)[1]}">{h(state_text(x)[0])}{marks(x, known)}</span>'
        f'<span class="tn lv1">{price(x.get("level"))}</span><span class="tn hm2">{when(x["last"])}</span>'
        f'<span class="tn ps1">{h(position_cell(x))}</span></a>' for x in shown)
    table = ('<div class="tbl"><div class="hr1 th"><span></span><span>Market</span><span></span><span>Scenario</span>'
             '<span class="tn hm2">Version</span><span>State</span><span class="tn">Level</span>'
             '<span class="tn hm2">Last UTC ▾</span><span class="tn">Position · net R</span></div>'
             + (body or '<div class="cempty">No hypothesis</div>') + '</div>'
             + (f'<a class="all1" href="{h(link(q, all="1"))}">See all {len(rows)}<i>›</i></a>' if len(rows) > len(shown) else ""))
    return (head + flt + f'<div class="kg k3">{cards}</div>'
            f'<section class="mod"><div class="mhd"><h2>Registry</h2></div>{table}</section>')


# -- one hypothesis -------------------------------------------------------------------------------------------------

def _f(x) -> float:
    return float(D(str(x)))


def _candle(ms_: int) -> int:
    """The 4h candle (its start, in seconds) an instant falls in; an end instant (a close) falls in the candle it ends."""
    return (int(ms_) - 1) // H4 * H4 // 1000


def plan_from(ready: dict, drawn: dict) -> int:
    """WHERE THE PLAN'S BOX STARTS (`chart.DRAW_JS`: at the candle of `from`, on every unit): its confirmation close, the
    plan's birth — on 4H the candle after the confirmation's, on 1H and 15m the hour and the quarter that open at it.
    Confirmed at the last close kept, that candle is still forming and not drawn: one second before the close, so that
    the 4H box starts on the confirmation candle (review of d4178e61, finding 1), on 1H and 15m one candle early."""
    close_s = int(ready["close_ms"]) // 1000
    return close_s if close_s in drawn else close_s - 1


def chart_payload(x: dict, candles: list, *, now_ms: int) -> dict:
    """THE HYPOTHESIS ON THE PRODUCT'S CHART (the asset page's: `chart.DRAW_JS` through `market_page.chart_html`): its
    4h candles kept; the level, the invalidation, and — once Ready — the zone's event close, the worst entry, the stop
    and the target, named; the plan's risk and reward from the worst entry (« Net RR from worst entry »), from the
    confirmation to the position's exit or the idea's end; each contact, the birth, the confirmation, the idea's end
    and the exit marked on their candle; the theoretical fill a mark at its price."""
    bars = [{"time": int(k["t"]) // 1000, "open": _f(k["o"]), "high": _f(k["h"]), "low": _f(k["l"]),
             "close": _f(k["c"]), **({"volume": _f(k["v"])} if k.get("v") is not None else {})}
            for k in candles if int(k["t"]) + H4 <= now_ms]
    rd, pos, en = x.get("ready"), x.get("position") or {}, x.get("ended")
    pl = (rd or {}).get("plan") or {}
    held = [{"title": "Level", "price": _f(x["level"]), "color": "#C8C8C4", "role": "plan", "name": "Level"}]
    if x.get("invalidation") is not None:
        held.append({"title": "Invalidation", "price": _f(x["invalidation"]), "color": "#8b98a7", "role": "bound",
                     "name": "Invalidation"})
    complete = all(pl.get(k) is not None for k in ("close", "worst", "stop", "target"))
    if complete:
        held += [{"title": "Zone", "price": _f(pl["close"]), "color": "#58a6ff", "role": "plan"},
                 {"title": "Entry", "price": _f(pl["worst"]), "color": "#58a6ff", "role": "bound"},
                 {"title": "Stop", "price": _f(pl["stop"]), "color": "#FB7185", "role": "plan", "name": "Stop"},
                 {"title": "Target", "price": _f(pl["target"]), "color": "#4ADE80", "role": "plan", "name": "Target"}]
    marks_ = [{"name": "", "price": _f(x["level"]), "time": int(t) // H4 * H4 // 1000} for t in x.get("contacts") or ()]
    by_time = {b["time"]: b for b in bars}

    def mark(name, ms_):
        t = _candle(ms_)
        b = by_time.get(t)
        marks_.append({"name": name, "price": b["high"] if b else _f(x["level"]), "time": t})
    mark("Born", x["born"])
    if rd:
        mark("Confirmed", rd["close_ms"])
    if en:
        mark(reason_label(en["reason"], params(x["system_id"], x["version"])), en["at"])
    if pos.get("exit_at"):
        mark("Exit", pos["exit_at"])
    #: ITS PERIOD'S END: the position's exit; else the idea's end when no position holds after it (unfilled, or the
    #: idea ended at a Watching); a position open or not judged yet keeps the chart up to the last close
    end_ms = (pos.get("exit_at") if pos.get("status") == "exited"
              else None if pos.get("status") in ("open", "pending") else (en or {}).get("at"))
    p = {"coin": x["coin"], "mode": "pre", "bars": bars, "tf": "4H", "tf_s": 14400,
         "stop": _f(pl["stop"]) if complete else None, "target": _f(pl["target"]) if complete else None,
         "target_kind": "price", "entry": _f(pl["worst"]) if complete else None, "entry_label": "Worst entry",
         "limit": None, "from": plan_from(rd, by_time) if rd else int(x["born"]) // 1000,
         "dec": chart.price_decimals(D(str(x["level"]))), "levels": [], "keys": [], "abc": marks_,
         #: THE MARKS ON THE 4H CHART ONLY: a contact, a birth or an end is a 4h candle's — on a shorter unit no hour
         #: carries it (review of d4178e61, finding 3)
         "abc_tf_s": 14400,
         "fills": ([{"time": int(pos["fill_hour_t"]) // 1000, "price": _f(pos["fill_price"])}]
                   if pos.get("fill_price") is not None else []),
         "net": "main", "held": held, "legend": True}
    first = min([int(t) for t in x.get("contacts") or ()] + [int(x["born"]) - 12 * H4]) // 1000
    times = [b["time"] for b in bars]
    if times and times[0] > p["from"]:
        #: OLDER THAN THE CANDLES KEPT (340 of 4 hours): none drawn under it — the chart reads its period from
        #: Hyperliquid, as a closed trade's (`chart.SWITCH_JS`) — never the first kept, weeks later (finding 2)
        p["bars"], times = [], []
        p.update(to=_candle(end_ms) if end_ms else _candle(now_ms),
                 end=(int(end_ms) if end_ms else now_ms // H4 * H4) // 1000)
    if times:
        last = _candle(end_ms) if end_ms else times[-1]
        i0 = next((i for i, t in enumerate(times) if t >= first), 0)
        i1 = next((i for i, t in enumerate(times) if t >= last), len(times) - 1)
        p["frame"] = {"from": max(0, min(i0, i1 - 100) if i1 - i0 > 100 else i0 - 1), "to": i1 + 6}
        #: FROZEN ON ITS PERIOD, as a closed trade's chart (`chart.closed`): up to its end, or to the last candle kept —
        #: the close the registry judged last — for a living one; never redrawn on later candles, whose count would move
        #: the frame off its candles
        p.update(to=last, end=int(end_ms) // 1000 if end_ms else times[-1] + H4 // 1000)
    return p


def kv(name: str, value: str, tip: str = "") -> str:
    return f'<div class="rl"><em>{h(name)}{info(tip)}</em><b>{value}</b></div>'


def _universe(x: dict) -> "str | None":
    return next((l.get("universe") for l in x["lines"] if l.get("kind") == "signal" and l.get("universe")), None)


def _aligned(x: dict) -> "bool | None":
    return next((l.get("aligned") for l in x["lines"] if l.get("kind") == hx.KIND and l.get("event") == hx.BORN), None)


def _instant(ln: dict) -> int:
    """When a line's fact happened (its end, its fill, its exit), else its close: the order of one close's lines."""
    for k, plus in (("ended_ms", 0), ("fill_hour_t", 0), ("exit_hour_t", H)):
        if ln.get(k) is not None:
            return int(ln[k]) + plus
    return int(ln.get("close_ms") or 0)


def _line_row(x: dict, i: int, ln: dict, lines: list) -> str:
    """ONE REGISTRY LINE, as the engine wrote it, in words; the signal line repeats the plan and the end line is said in
    its exit's row: neither is a row of its own."""
    k, ev, p = ln.get("kind"), ln.get("event"), params(ln.get("system_id") or x["system_id"], ln.get("version"))
    tip = ""
    if k == hx.KIND and ev == hx.BORN:
        n = len(ln.get("contacts") or ())
        name, vals = "Born · Watching", (f'Level {price(ln.get("level"))} · invalid {price(ln.get("invalidation"))} · '
                                         f'{n} contact{"s" if n != 1 else ""}')
    elif k == hx.KIND and ev == hx.CONFIRMED:
        pl = ln.get("plan") or {}
        rr = f' · net RR {D(str(pl["net_rr"])):.2f} from worst entry' if pl.get("net_rr") is not None else ""
        name, vals = "Confirmed · Ready", (f'Zone {price(pl.get("close"))} → {price(pl.get("worst"))} · stop '
                                           f'{price(pl.get("stop"))} · target {price(pl.get("target"))}{rr}')
    elif k == hx.KIND and ev == hx.END:
        name = f'Ended · {reason_label(ln["reason"], p)}'
        vals, tip = f'At {when(ln.get("ended_ms") or ln["close_ms"])} UTC', reason_tip(ln["reason"], p)
    elif k == "step" and ev == "filled":
        name, vals = "Position · Filled", f'{price(ln.get("fill_price"))} · {when(ln["fill_hour_t"])} UTC'
    elif k == "unfilled":
        name, vals = "Position · Not filled", "—"
    elif k == "step" and ev == "exited":
        #: THE LAST RESULT WRITTEN: a result not evaluable at one close may be evaluated at a later one
        ends = [y for y in lines[i + 1:] if y.get("kind") == "end"]
        end = ends[-1] if ends else None
        res = (f' · net {r_text(end["net_r"])} R from fill' if end and end.get("net_r") is not None
               else " · net R not evaluable" if end else "")
        name = f'Position · Exit · {str(ln.get("exit_kind") or "").capitalize()}'
        vals = f'{price(ln.get("exit_price"))} · {when(int(ln["exit_hour_t"]) + H)} UTC{res}'
    else:
        return ""
    return (f'<div class="rg1"><span class="tn">{when(ln["close_ms"])}</span><b>{h(name)}{info(tip)}</b>'
            f'<span class="tn v1">{h(ln.get("version"))}</span><span>{h(vals)}</span></div>')


def hypothesis_page(x: dict, *, candles: list, now_ms: int, known: bool = True, q: "dict | None" = None) -> str:
    """ONE HYPOTHESIS (A1): its header and marks, the chart, the cards Hypothesis, Plan and Position, its registry
    lines."""
    from openinterests.app.market_page import chart_html
    p_ = params(x["system_id"], x["version"])
    st, cls = state_text(x)
    rd, pos, en = x.get("ready"), x.get("position") or {}, x.get("ended")
    coin = ui.short(x["coin"])
    head = (f'<div class="crumb"><a href="{h(link(q or {}) + "#" + row_anchor(x["id"]))}">Hypotheses</a> › {h(coin)}</div>'
            f'<div class="whyh">{ui.logo(x["coin"])}<b>{h(coin)}</b>{side_pill(x["side"])}'
            f'<span class="nst">{h(x["scenario"].capitalize())}</span>'
            + (f'<span class="nst">{h(x["configuration"])}</span>' if x.get("configuration") else "")
            + f'<span class="nst">Version {h(x["version"])}</span><span class="st1 {cls}">{h(st)}</span>'
            f'{marks(x, known)}</div>')
    contacts = x.get("contacts") or []
    universe, aligned, s = x.get("universe") or _universe(x), _aligned(x), selection(x, known)
    ident = "".join(kv(a, b) for a, b in (
        ("Version", f'{h(SYSTEM_NAMES.get(x["system_id"], x["system_id"]))} · {h(x["version"])} · '
                    f'<code>{h(str(x.get("sha256") or "")[:7])}</code>'),
        ("Identity", f'<code>{h(coin)} · {h(x["side"])} · {h(x["scenario"])} · '
                     f'{when(x["first_contact"]) if x.get("first_contact") else "—"}</code>'),
        ("Universe", h(universe) if universe else "—"), ("Level", price(x.get("level"))),
        ("Contacts", str(len(contacts))),
        ("First contact", f'{when(contacts[0])} UTC' if contacts else "—"),
        ("Last contact", f'{when(contacts[-1])} UTC' if contacts else "—"),
        ("Invalidation", price(x.get("invalidation"))),
        ("4H trend in its side", "—" if aligned is None else "Yes" if aligned else "No")))
    at_end = "at its end" if x["state"] == hx.ENDED else "at the last close"
    for name, key, tip in (("Retained for its market", RETAINED, RETAINED_TIP), ("Shown on the Home", ON_HOME, ON_HOME_TIP)):
        ident += kv(name, selection_text(s, key, at_end), tip)
    if published(x) is False:
        ident += kv("Published", "No", x["ready"].get("held") or "")
    if rd and rd.get("plan"):
        pl = rd["plan"]
        rr = f'{D(str(pl["net_rr"])):.2f}' if pl.get("net_rr") is not None else "—"
        plan = (kv("Entry zone", f'{price(pl.get("close"))} → {price(pl.get("worst"))}', ZONE_TIP)
                + kv("Stop", price(pl.get("stop")))
                + kv("Target", f'{price(pl.get("target"))} · {h(target_words(pl.get("target_kind"), x["side"]))}')
                + kv("Net RR from worst entry", rr, RR_TIP)
                + kv("Valid until", f'{when(pl["valid_until_ms"])} UTC' if pl.get("valid_until_ms") else "—")
                + (kv("Idea end", f'{h(reason_label(en["reason"], p_))} · {when(en["at"])} UTC',
                      reason_tip(en["reason"], p_)) if en else ""))
        if pos.get("fill_price") is not None:
            posn = kv("Fill", f'{price(pos["fill_price"])} · {when(pos["fill_hour_t"])} UTC')
            if pos["status"] == "exited":
                posn += kv("Exit", f'{price(pos.get("exit_price"))} · {h(str(pos.get("exit_kind") or "").capitalize())}'
                                   f' · {when(pos["exit_at"])} UTC')
                if pos.get("evaluated") and pos.get("net_r") is not None:
                    posn += (kv("Gross R", r_text(pos["gross_r"])) + kv("Fees", r_text(-D(str(pos["fees_r"]))) + " R")
                             + kv("Funding", r_text(pos["funding_r"]) + " R")
                             + kv("Net R from fill", f'<span class="big1">{r_text(pos["net_r"])}</span>', NET_R_TIP))
                else:
                    posn += kv("Net R from fill", "—", "Not evaluable · funding rate or hour price missing")
            else:
                posn += kv("Exit", "Open")
        else:
            posn = kv("Fill", {"pending": pending_word(x), "unfilled": "Not filled"}.get(pos.get("status"), "—"))
        right = (f'<section class="mod"><div class="mhd"><h2>Plan</h2></div><div class="kvs">{plan}</div></section>'
                 f'<section class="mod"><div class="mhd"><h2>Position</h2><span class="pill tag opill">Theoretical</span>'
                 f'</div><div class="kvs">{posn}</div></section>')
    else:
        right = '<section class="mod"><div class="mhd"><h2>Plan</h2></div><div class="cempty sm2">No plan</div></section>'
    #: ONE CLOSE'S LINES IN THE ORDER THEY HAPPENED (product review): a fill before the end written at the same close
    lines = sorted(x["lines"], key=lambda ln: (int(ln.get("close_ms") or 0), _instant(ln)))
    reg = "".join(_line_row(x, i, ln, lines) for i, ln in enumerate(lines))
    reg = ('<div class="rg1 th"><span>Close UTC</span><span>Line</span><span class="v1">Version</span>'
           '<span>Values</span></div>' + reg)
    chart_block = (chart_html(chart_payload(x, candles, now_ms=now_ms)) if candles
                   else '<div class="chartcard"><div class="cempty">Candles not read</div></div>')
    return (head + chart_block
            + f'<div class="two"><section class="mod"><div class="mhd"><h2>Hypothesis</h2></div><div class="kvs">{ident}</div></section>'
            + f'<div>{right}</div></div>'
            + f'<section class="mod"><div class="mhd"><h2>Registry lines</h2><span class="hm">Add only</span></div>'
              f'<div class="tbl rgl">{reg}</div></section>')


def not_found(identity: str) -> str:
    return (f'<div class="crumb"><a href="{BASE}">Hypotheses</a></div>'
            f'<div class="cempty">No hypothesis {h(identity)}</div>')


# -- the frame ------------------------------------------------------------------------------------------------------

#: THE ⓘ AND THE MENUS (the product's `.oii` and `.oitip`; the menus `<details>`, one open at a time, closed by a tap
#: outside or Escape) — nothing else runs on these pages but the chart's own script
SCRIPT = r"""
(function(){var T=null;
function shut(){if(T){T.remove();T=null;}}
function tip(b){shut();T=document.createElement("div");T.className="oitip";T.setAttribute("role","tooltip");
  T.textContent=b.dataset.tip;document.body.appendChild(T);T.oiFrom=b;var r=b.getBoundingClientRect(),w=T.offsetWidth;
  T.style.top=(window.scrollY+r.bottom+6)+"px";T.style.left=Math.max(8,Math.min(window.scrollX+r.left+r.width/2-w/2,window.scrollX+innerWidth-w-8))+"px";}
function menus(keep){[].forEach.call(document.querySelectorAll("details.fw1[open]"),function(d){if(d!==keep)d.open=false;});}
document.addEventListener("click",function(e){var b=e.target.closest&&e.target.closest(".oii");
  if(b){e.preventDefault();e.stopPropagation();if(T&&T.oiFrom===b)return shut();return tip(b);}
  shut();if(e.target.closest&&e.target.closest(".cscrim")){e.preventDefault();return menus(null);}
  var d=e.target.closest&&e.target.closest("details.fw1");menus(d);},true);
document.addEventListener("keydown",function(e){if(e.key==="Escape"){shut();menus(null);}});
})();
"""

#: THE ADMIN'S FRAME AND ITS ROWS — the A1 mockups' layout, on the product's tokens (`--oi-*`) and components (`.cpop`,
#: `.plist`, `.oii`, `.oitip`, `.pill`, `.logo`, the chart's `.chartcard`): an assembly, no token and no component changed
CSS = """
body.adm{padding-bottom:0}
.adm .app{display:grid;grid-template-columns:248px minmax(0,1fr);min-height:100vh}
.adm .sbar{position:sticky;top:0;height:100vh;display:flex;flex-direction:column;align-items:stretch;text-align:left;border-right:1px solid var(--oi-line);padding:16px 12px}
.adm .brand{display:flex;align-items:center;gap:8px;padding:4px 8px 16px}
.adm .sbar nav{display:flex;flex-direction:column;align-items:stretch;gap:2px;margin:0;padding:0}
.adm .ni{display:flex;align-items:center;min-height:40px;padding:0 10px;border-radius:10px;color:var(--oi-sub);font-weight:500}
.adm .ni:hover{color:var(--oi-text)}.adm .ni.on{background:var(--oi-chip);color:var(--oi-text)}
.adm .main{min-width:0}
.adm .content{max-width:1000px;padding:28px 40px 64px}
.adm h1{margin:0;font-size:var(--oi-fs-xl);font-weight:600}
.adm .ptop{display:none}
.adm .phead{display:flex;align-items:center;gap:16px;margin:0 0 8px;padding:0}
.adm .pbar{display:inline-flex;padding:3px;border-radius:10px;background:var(--oi-panel);border:1px solid var(--oi-line)}
.adm .pbar a{padding:6px 12px;border-radius:8px;color:var(--oi-sub);font-size:var(--oi-fs-sm);font-weight:500}
.adm .pbar a.on{background:var(--oi-chip);color:var(--oi-text)}
.adm .filt{display:flex;flex-wrap:wrap;gap:8px;margin:12px 0 16px}
.adm .flt{display:inline-flex;align-items:center;gap:6px;height:36px;padding:0 10px 0 12px;border-radius:10px;border:1px solid var(--oi-line2);background:none;color:var(--oi-text);font-size:var(--oi-fs-sm);cursor:pointer;list-style:none}
.adm .flt::-webkit-details-marker{display:none}
.adm .flt em{color:var(--oi-sub);font-style:normal}.adm .flt b{font-weight:500}
.adm .flt .chev{width:14px;height:14px;stroke:var(--oi-sub);fill:none;stroke-width:2}
.adm .flt.on{background:var(--oi-chip);border-color:#3A3A42}
.adm .srch{display:inline-flex;align-items:center;gap:8px;height:36px;padding:0 12px;border-radius:10px;border:1px solid var(--oi-line2);color:var(--oi-sub);width:150px;margin:0}
.adm .srch svg{width:15px;height:15px;flex:none;fill:none;stroke:currentColor;stroke-width:1.8}
.adm .srch input{border:0;background:none;outline:0;color:var(--oi-text);font:inherit;font-size:var(--oi-fs-sm);width:100%;min-width:0}
.adm .fw1{position:relative;display:inline-flex}
.adm .fw1 .cpop{top:42px;left:0}.adm .fw1 .cscrim{display:none}
.adm .fw1:not([open]) .cpop{display:none}
.adm .fw1:last-of-type .cpop,.adm .fw1:nth-last-of-type(2) .cpop{left:auto;right:0}
.adm .plist a.pi{display:flex;justify-content:space-between;align-items:center;min-height:40px;padding:0 12px;border-radius:10px;border:1px solid var(--oi-line2);color:var(--oi-text);font-weight:500}
.adm .plist a.pi.on{border-color:var(--oi-up);color:var(--oi-up);background:rgba(74,222,128,.08)}
.adm .plist .ed{color:var(--oi-sub);font-variant-numeric:tabular-nums}
.adm .plist .pgrp{margin:8px 0 2px;color:var(--oi-sub);font-size:var(--oi-fs-sm)}
.adm .mi1{display:inline-flex;align-items:center;gap:4px}.adm .mi1 .oii{margin:-6px 0}
.adm .kg.k3{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px}
.adm .kc{display:flex;flex-direction:column;gap:6px;min-height:118px;padding:16px;border-radius:16px;background:var(--oi-panel);border:1px solid var(--oi-line);color:var(--oi-text)}
.adm .kt{display:flex;align-items:center;gap:2px;color:var(--oi-sub);font-size:var(--oi-fs-sm);font-weight:500}
.adm .kt .oii{margin:-6px 0}
.adm .kv2{font-size:var(--oi-fs-xxl);font-weight:600;line-height:1.1;letter-spacing:-.01em}
.adm .ks{color:var(--oi-sub);font-size:var(--oi-fs-sm);font-variant-numeric:tabular-nums}
.adm .kc.stale .kv2{color:var(--oi-dim)}.adm .kc.stale .dl{color:var(--oi-amber)}
.adm .mod{margin:28px 0 0}
.adm .mhd{display:flex;align-items:center;gap:10px;margin:0 0 12px}
.adm .mhd h2{margin:0;font-size:var(--oi-fs-lg);font-weight:600}
.adm .mhd .hm{margin-left:auto;color:var(--oi-sub);font-size:var(--oi-fs-sm)}
.adm .tbl{border-radius:16px;background:var(--oi-panel);border:1px solid var(--oi-line);overflow:hidden}
.adm .cempty{padding:28px 0;color:var(--oi-sub);text-align:center}
.adm .cempty.sm2{padding:8px 0;text-align:left}
.adm .nst{font-size:var(--oi-fs-xs);font-weight:500;color:var(--oi-soft);padding:2px 8px;border-radius:999px;background:var(--oi-chip);font-style:normal;white-space:nowrap}
.adm .hr1{display:grid;grid-template-columns:20px 76px 56px 56px 52px minmax(0,1fr) 80px 84px 112px;gap:8px;align-items:center;min-height:44px;padding:0 16px;border-bottom:1px solid var(--oi-line);font-size:var(--oi-fs-sm);color:var(--oi-soft)}
.adm .hr1 .logo{width:20px;height:20px}
.adm .hr1 b{color:var(--oi-text);font-weight:500}
.adm .hr1 .pill{justify-self:start}
.adm .hr1.th{min-height:32px;color:var(--oi-dim);font-size:var(--oi-fs-xs)}
.adm .tn{text-align:right;font-variant-numeric:tabular-nums}
.adm .st1{display:flex;flex-wrap:wrap;align-items:center;gap:4px 6px}
.adm .st1.w{color:var(--oi-soft)}.adm .st1.r{color:var(--oi-text);font-weight:500}.adm .st1.e{color:var(--oi-sub)}
.adm .all1{display:flex;justify-content:space-between;min-height:44px;align-items:center;padding:0 16px;color:var(--oi-soft);font-size:var(--oi-fs-sm)}
.adm .all1 i{font-style:normal;color:var(--oi-sub)}
.adm .crumb{color:var(--oi-sub);font-size:var(--oi-fs-sm);margin:0 0 10px}.adm .crumb a{color:var(--oi-sub)}
.adm .whyh{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
.adm .whyh b{font-size:var(--oi-fs-xl)}.adm .whyh .logo{width:28px;height:28px}
.adm .whyh .st1{font-size:var(--oi-fs-sm);display:inline}
.adm .chartcard{margin:12px 0 0}
.adm .chartcard .cempty{padding:120px 0}
.adm .two{display:grid;grid-template-columns:minmax(0,1.3fr) minmax(0,1fr);gap:12px}
.adm .kvs{border-top:1px solid var(--oi-line)}
.adm .rl{display:flex;flex-direction:column;gap:2px;padding:9px 0;border-bottom:1px solid var(--oi-line)}
.adm .rl:last-child{border-bottom:0}
.adm .rl em{display:inline-flex;align-items:center;gap:4px;font-style:normal;color:var(--oi-sub);font-size:var(--oi-fs-xs)}
.adm .rl em .oii{margin:-8px 0}
.adm .rl b{font-weight:500;font-size:var(--oi-fs-sm);font-variant-numeric:tabular-nums}
.adm .rl code,.adm .rg1 code{font-size:var(--oi-fs-sm)}
.adm .big1{font-size:var(--oi-fs-md);font-weight:600}
.adm .rg1{display:grid;grid-template-columns:96px 210px 56px minmax(0,1fr);gap:12px;align-items:center;min-height:44px;padding:0 16px;border-bottom:1px solid var(--oi-line);font-size:var(--oi-fs-sm)}
.adm .rg1.th{min-height:32px;color:var(--oi-dim);font-size:var(--oi-fs-xs)}
.adm .rg1 b{font-weight:500;display:inline-flex;align-items:center;gap:4px}.adm .rg1 b .oii{margin:-6px 0}
.adm .rg1 span:last-child{color:var(--oi-soft);font-variant-numeric:tabular-nums}
.adm .rg1 .tn{color:var(--oi-sub);text-align:left}.adm .rg1 .v1{text-align:right}
.adm .whyh code{color:var(--oi-sub)}
.adm .sum2{display:flex;flex-wrap:wrap;gap:6px 20px;margin:18px 0 0;padding:12px 16px;border-radius:12px;background:var(--oi-panel);border:1px solid var(--oi-line);font-size:var(--oi-fs-sm)}
.adm .sum2 span{display:inline-flex;gap:6px;align-items:baseline}.adm .sum2 em{font-style:normal;color:var(--oi-sub)}.adm .sum2 b{font-weight:500;font-variant-numeric:tabular-nums}
.adm .pm2{display:grid;grid-template-columns:280px minmax(0,1fr);gap:12px;align-items:center;min-height:44px;padding:0 16px;border-bottom:1px solid var(--oi-line);font-size:var(--oi-fs-sm)}
.adm .pm2:last-child{border-bottom:0}.adm .pm2.th{min-height:32px;color:var(--oi-dim);font-size:var(--oi-fs-xs)}
.adm .pm2 b{font-weight:500;display:inline-flex;align-items:center;gap:4px}.adm .pm2 b .oii{margin:-6px 0}
.adm .pm2 i{font-style:normal;color:var(--oi-sub)}.adm .pm2 .tn{text-align:left}
.adm .sum2 b.late,.adm .cempty.warn{color:var(--oi-amber)}
.adm .tf3{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px}
.adm .tf3>div{display:flex;flex-direction:column;gap:2px;padding:12px 16px;border-radius:12px;background:var(--oi-panel);border:1px solid var(--oi-line)}
.adm .tf3 b{font-size:var(--oi-fs-lg);font-weight:600}.adm .tf3 em{font-style:normal;font-size:var(--oi-fs-sm)}.adm .tf3 span{color:var(--oi-sub);font-size:var(--oi-fs-xs)}
.adm .md2{border-bottom:1px solid var(--oi-line)}.adm .md2:last-child{border-bottom:0}
.adm .md2 summary{display:flex;align-items:center;gap:12px;min-height:48px;padding:0 16px;cursor:pointer;list-style:none;font-size:var(--oi-fs-sm)}
.adm .md2 summary::-webkit-details-marker{display:none}.adm .md2 summary b{font-weight:500;min-width:120px}.adm .md2 summary span{flex:1;color:var(--oi-sub)}
.adm .cv2{width:16px;height:16px;flex:none;fill:none;stroke:var(--oi-sub);stroke-width:2;transition:transform .15s}.adm .md2[open] .cv2{transform:rotate(180deg)}
.adm .mdb{padding:0 16px 12px}.adm .mdb .tbl{margin-top:4px}.adm .rl .sub2{color:var(--oi-sub);font-weight:400}
.adm .fx2{display:grid;grid-template-columns:150px minmax(0,1fr) 160px;gap:12px;align-items:center;min-height:40px;padding:0 16px;border-bottom:1px solid var(--oi-line);font-size:var(--oi-fs-sm)}
.adm .fx2:last-child{border-bottom:0}.adm .fx2.th{min-height:30px;color:var(--oi-dim);font-size:var(--oi-fs-xs)}.adm .fx2 b{font-weight:500}.adm .fx2 .hm2{color:var(--oi-sub)}
.adm .nav1 .mnb{display:flex;align-items:center;justify-content:center;width:36px;height:36px;margin-left:-8px;border-radius:10px;cursor:pointer;list-style:none}
.adm .nav1 .mnb::-webkit-details-marker{display:none}
.adm .mnu1{width:20px;height:20px;fill:none;stroke:var(--oi-text);stroke-width:1.8;stroke-linecap:round}
.adm .nav1 .plist{display:flex;flex-direction:column;gap:8px}
@media (max-width:899px){
 .adm .app{display:block}.adm .sbar{display:none}
 .adm .ptop{position:sticky;top:0;z-index:30;display:flex;align-items:center;gap:10px;height:52px;padding:0 16px;background:var(--oi-bg);border-bottom:1px solid rgba(255,255,255,.06)}
 .adm .ptop b{font-size:var(--oi-fs-lg)}
 .adm .content{padding:16px 16px 48px}
 .adm .phead{flex-wrap:wrap}.adm .phead h1{display:none}.adm .pbar{width:100%}.adm .pbar a{flex:1;text-align:center}
 .adm .srch{width:100%}
 .adm .fw1 .cscrim{display:block}
 .adm .fw1 .cpop{position:fixed;left:0;right:0;bottom:0;top:auto;width:auto;max-width:none;max-height:86vh;overflow:auto;border-radius:16px 16px 0 0;padding:16px}
 .adm .kg.k3{gap:10px}.adm .kc{min-height:108px;padding:14px}.adm .kv2{font-size:var(--oi-fs-xl)}
 .adm .hr1{grid-template-columns:20px auto auto 1fr auto;grid-template-rows:auto auto;padding:8px 14px;gap:2px 8px}.adm .hr1.th{display:none}
 .adm .hr1 .hm2{display:none}
 .adm .hr1>.logo{grid-row:1/3}
 .adm .hr1>b{grid-column:2;grid-row:1}.adm .hr1 .pill{grid-column:3;grid-row:1}.adm .hr1 .sc1{grid-column:4;grid-row:1}
 .adm .hr1 .st1{grid-column:2/5;grid-row:2;white-space:normal}.adm .hr1 .lv1{grid-column:5;grid-row:1}.adm .hr1 .ps1{grid-column:5;grid-row:2;color:var(--oi-text)}
 .adm .two{grid-template-columns:1fr;gap:0}
 .adm .rg1{grid-template-columns:96px minmax(0,1fr) auto;padding:8px 14px;gap:2px 12px}.adm .rg1.th{display:none}.adm .rg1 span:last-child{grid-column:1/4}
 .adm .ptop .nav1 .cpop{left:0;right:0}
 .adm .sum2{gap:4px 14px;padding:10px 12px}
 .adm .pm2{grid-template-columns:minmax(0,1fr) auto;padding:0 14px}.adm .pm2 .tn{text-align:right}
 .adm .tf3{grid-template-columns:1fr;gap:8px}.adm .tf3>div{flex-direction:row;align-items:baseline;flex-wrap:wrap;gap:4px 10px;padding:10px 12px}
 .adm .md2 summary{flex-wrap:wrap;gap:2px 10px;padding:10px 14px}.adm .md2 summary span{flex-basis:100%;order:3}.adm .md2 summary b{flex:1}
 .adm .mdb{padding:0 14px 12px}.adm .fx2{grid-template-columns:1fr auto;padding:8px 12px}.adm .fx2 .hm2,.adm .fx2.th{display:none}
}
"""


def assets() -> dict:
    """The admin's two files: its style — the product's own sheet (`ui.assets`, the asset page's chart and legend
    included), then the admin's layout — and the chart's library (`chart.library`, the asset page's)."""
    return {STYLE_FILE: ui.assets()[ui.STYLE_FILE] + CSS, chart.LIBRARY_FILE: chart.library()}


#: THE ADMIN'S SECTIONS, in the sidebar's order: the registry (A1) and the engine settings (A2's Consultation,
#: `admin_engine.BASE`)
ENGINE = "/engine/"
SECTIONS = (("Trade Ideas", BASE), ("Engine settings", ENGINE))
MENU = ('<svg viewBox="0 0 24 24" class="mnu1" aria-hidden="true"><path d="M4 7h16M4 12h16M4 17h16"/></svg>')


def frame(title: str, body: str, active: str = BASE) -> str:
    """AN ADMIN PAGE (A1): the sidebar — OpenInterests, « Admin », its sections, the one shown marked — at the
    computer; on a phone a top bar naming the page, its menu the same sections in the product's sheet. The product's
    fonts, tokens and chart; the ⓘ's script."""
    side = "".join(f'<a class="ni{" on" if href == active else ""}" href="{href}">{h(name)}</a>' for name, href in SECTIONS)
    sheet = "".join(f'<a class="pi{" on" if href == active else ""}" href="{href}">{h(name)}</a>' for name, href in SECTIONS)
    return (f'<!doctype html><html lang="en"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover"><base href="/">'
            f'<title>{h(title)} · Admin · Open Interests</title>{ui.ICON_LINK}<link rel="stylesheet" href="{ui.FONTS}">'
            f'<link rel="stylesheet" href="{STYLE_FILE}"></head><body class="adm"><div class="app">'
            f'<aside class="sbar"><div class="brand"><b>OpenInterests</b><span class="pill tag opill">Admin</span></div>'
            f'<nav>{side}</nav></aside>'
            f'<div class="main"><header class="ptop"><details class="fw1 nav1"><summary class="mnb" aria-label="Menu">'
            f'{MENU}</summary><div class="cscrim"></div><div class="cpop" role="dialog" aria-label="Admin">'
            f'<div class="ph3">Admin</div><div class="plist sw">{sheet}</div></div></details><b>{h(title)}</b></header>'
            f'<div class="content">{body}</div></div>'
            f'</div><script>{SCRIPT}</script></body></html>')
