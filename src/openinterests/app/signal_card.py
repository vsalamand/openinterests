"""A TRADE SIGNAL ON ITS ASSET'S PAGE — the Break / Bounce engine's hypothesis in view on a market, Watching or Ready,
and its « Copy trade » (framing `openinterests-reviews/81-trading-intelligence/DECISIONS-2026-11-30.md`: « Parcours
Watching (Retail) », « Vivante n'est pas exécutable », « D7 — GO WITH CONDITIONS » — O59, O62, O63 and « Copy trade — la
préparation du ticket et la confirmation explicite de l'utilisateur sont préservées (R8) » —, O71; the validated mockups
`77-trade-like-a-machine/v2/build/W1/`; Vincent, 2026-12-01: « Je te délègue la PR moteur Mainnet et les écrans du
Copy trade, à leur tête revue, dans le respect de R8 »).

THE PAGE REUSED AS IT IS: the card takes the place of the asset's idea card, above the ticket (`asset_page.ideas_html`,
the same `#oiideas` block, redrawn in place by the page's minute — the passage from Watching to Ready on the same page);
its levels on the existing chart as the idea card's (`idea_card.lines`: held lines marked `idea`); the existing ticket,
never prefilled by a Watching (its side the served default).

ONE HEIGHT IN EVERY STATE (O63, design-system rule 6: the ticket below never moves): six rows and an action slot.
- WATCHING: State, Trigger — the exact condition to become Ready, by the engine's rule (`hypotheses.confirmed`): a Break,
  « 4H close above $L »; a Bounce before its contact, « Touch $a–$b » (the level within the contact band the engine read
  at its last close, O65); after it, « 4H close above $x » (the contact candle's high; a short, below its low) —, its ⓘ
  what a Ready needs besides; Invalid, its ⓘ « or the 4H trend turns »; Potential target (« — » without one); Setup;
  Price and its distance to the trigger. The slot empty: no plan, no « Copy trade ».
- READY: State (« Ready · in zone », its ⓘ: the price it is read on, the server checks again before sending), Entry zone
  (two bounds, never « Max buy » or « Min sell » alone), Stop, Target, RR net (from the worst entry, the engine's
  `net_rr`), Ends. The slot: « Copy trade » only in the zone, on current prices, while the ticket prepares on a market the
  order network trades — it prepares the ticket with the plan (a limit at the zone's worst price, its stop and target),
  then waits for the user's own « Place order » (R8); « Out of zone · x % » out of it; « Not checked » on prices not
  current.

THE DISPLAY AUTHORISES NOTHING (O59): the server's pre-send control (`hypotheses_pass.pre_send`, wired on the order path
in `web_decide.Desk._entry_check`) decides at the press and again at the entry's own step, on the price it reads itself.
A renderer: it reads the pass's views (`hypotheses_pass.views_doc`) and the system registry, writes nothing — a manual
trade taken during a Watching is the user's, never linked to the hypothesis nor counted in its theoretical results.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from decimal import Decimal

from openinterests.app import ui
from openinterests.ideas import hypotheses as hx
from openinterests.ideas import hypotheses_pass as hp
from openinterests.ideas import indicators, registry

h = ui.h
D = Decimal
H4 = hx.H4
#: THE PASS'S VIEWS ARE OF THE LAST CLOSE WHILE THE NEXT ONE IS NOT DUE (the Home's own rule, lot H1: the pass writes
#: its views about 15 minutes after a close): older, its Ready are never « in zone »
VIEWS_CURRENT_MS = H4 + 25 * 60_000
#: WHAT A READY NEEDS BESIDES ITS TRIGGER (W1, the Trigger's ⓘ; `hypotheses.plan` and `judge`)
READY_ALSO = ("Ready also needs a plan that holds: net reward to risk from the worst entry at least 1 · stop within "
              "10 % of the worst entry · target beyond the entry zone · no theoretical position already open on this "
              "market")
INVALID_ALSO = "Or the 4H trend turns against it"
#: « IN ZONE »'S ⓘ (D7, O59): the price it is read on, and who decides a send
IN_ZONE_I = "On the price of the minute · the server checks it again before sending"
RR_I = "Net of fees, from the worst entry price"
SYSTEM_SIGNAL = hx.SYSTEM


def _d(x) -> "Decimal | None":
    return None if x is None else D(str(x))


def _when(ms: int) -> str:
    return datetime.fromtimestamp(ms / 1000, timezone.utc).strftime("%a %-d %b %H:%M") + " UTC"


# -- what the page reads -------------------------------------------------------------------------------------------

def read(root, coin: str, *, now_ms: int, four_hours=()) -> "dict | None":
    """THE TRADE SIGNAL OF `coin` AT `now_ms`, or None: the engine's view of the market (`views_doc`, one per market),
    published (`publishable`, the V1 universes `PUBLISHED_UNIVERSES`), its hypothesis living in the registry — the
    registry's state, Watching or Ready, never the view's alone; a Ready past its validity is none (its end is the
    pass's to write). `four_hours`: the market's closed 4h candles, the page's own (a Bounce's contact). Unread: None —
    the page is today's, never a signal guessed."""
    doc = hp.views_doc(root)
    if not isinstance(doc, dict):
        return None
    v = next((x for x in doc.get("views") or () if isinstance(x, dict) and x.get("coin") == coin), None)
    if v is None or v.get("publishable") is not True or v.get("universe") not in hp.PUBLISHED_UNIVERSES:
        return None
    try:
        x = hx.fold(registry.read(root, hx.SYSTEM), coin).get(v.get("identity"))
    except (OSError, ValueError, KeyError, TypeError):
        return None
    if x is None or x["born"] is None or x["ended"] is not None:
        return None
    b = x["born"]
    try:
        sig = {"coin": coin, "identity": v["identity"], "side": b["side"], "scenario": b["scenario"],
               "level": D(b["level"]), "invalidation": D(b["invalidation"]), "objective": _d(b.get("objective")),
               "contacts": [int(t) for t in b.get("contacts") or ()], "born_ms": int(b["born_ms"]),
               "configuration": b.get("configuration"), "close_ms": int(doc["close_ms"]),
               "current": now_ms - int(doc["close_ms"]) <= VIEWS_CURRENT_MS}
        r = x["ready"]
        if r is not None:
            pl = r["plan"]
            if r.get("publishable") is not True:
                return None
            sig["state"] = hx.READY
            sig["ready_ms"] = int(r["close_ms"])
            sig["plan"] = {"close": D(pl["close"]), "worst": D(pl["worst"]), "stop": D(pl["stop"]),
                           "target": D(pl["target"]), "net_rr": _d(pl.get("net_rr")),
                           "valid_until_ms": int(pl["valid_until_ms"])}
            if now_ms >= sig["plan"]["valid_until_ms"]:
                return None
        else:
            sig["state"] = hx.WATCHING
            sig["trigger"] = trigger(sig, four_hours, now_ms=now_ms)
    except (KeyError, TypeError, ValueError, ArithmeticError):
        return None
    return sig


def trigger(sig: dict, four_hours, *, now_ms: int) -> dict:
    """THE CONDITION TO BECOME READY NOW, by the engine's rule (`hypotheses.confirmed`): `{kind, price, band}` — a Break,
    `close` beyond its level; a Bounce whose level a closed 4h candle since its birth touched within the contact band
    (a long's low at most the level + the band; a short's high at least the level − the band), `close` beyond that
    candle's extreme (its high, a short's low); untouched, `touch` of the band around the level. The band is the
    engine's at its last close: half the 4h ATR of that close (O65), computed by the engine's own functions on the
    page's closed candles; not read, `kind` « not_read »."""
    s = hx.SIDES[sig["side"]]
    if sig["scenario"] == hx.BREAK:
        return {"kind": "close", "price": sig["level"]}
    k = [c for c in four_hours or () if c["t"] + H4 <= now_ms]
    try:
        p = hx.parameters(hp.rules_in_force())
        atr = indicators.atr_last(k[-indicators.WINDOW:], p["atr_period"]) if k else None
    except (indicators.TooShort, OSError, KeyError, ValueError):
        atr = None
    if atr is None:
        return {"kind": "not_read", "price": None}
    band = p["bounce_tolerance_atr_4h"] * D(str(atr))
    level = sig["level"]
    far, ext = ("l", "h") if s > 0 else ("h", "l")
    touches = [c for c in k if c["t"] + H4 > sig["born_ms"] and not hx._beyond(D(str(c[far])), level + s * band, s)]
    if touches:
        return {"kind": "close", "price": D(str(touches[-1][ext])), "band": band}
    lo, hi = sorted((level - band, level + band))
    #: NEVER PAST THE INVALIDATION (UX review of e033eb34, finding 3): the band is read at each close (O65), the
    #: invalidation frozen at birth — the band shown stops at it
    inv = sig["invalidation"]
    lo, hi = (max(lo, inv), hi) if s > 0 else (lo, min(hi, inv))
    return {"kind": "touch", "price": hi if s > 0 else lo, "band": band, "low": lo, "high": hi}


def zone(sig: dict, price, current: bool) -> dict:
    """A READY'S EXECUTION AT `price` (`hypotheses.execution`, the one function the server's pre-send control reads):
    `{state, gap}` — « in », « out » with the distance of the price to the zone in % of the price, or « not_checked »
    when the price is not read or not current: never « in »."""
    if price is None or not current or not sig.get("current"):
        return {"state": "not_checked", "gap": None}
    pl = sig["plan"]
    ex = hx.execution(pl, sig["side"], price)
    if ex["state"] == hx.EXECUTABLE:
        return {"state": "in", "gap": D(0)}
    p = D(str(price))
    lo, hi = sorted((pl["close"], pl["worst"]))
    return {"state": "out", "gap": min(abs(p - lo), abs(p - hi)) / p * 100, "toward": ex["toward"]}


def context(root, coin: str, close_ms: int) -> str:
    """THE MARKET'S CONTEXT, FROM THE MARKET OUTLOOK (the interpretation brick, `market.interpretation`, its own reader
    and its stale rule): « Mon 30 Nov 00:00 UTC close · Downtrend 1D · Commodities: Mixed » — the close the signal was
    judged at, the market's Daily state, its class's word; a part not read is left out, never guessed."""
    from openinterests.market import interpretation as it
    parts = [f"{_when(close_ms)} close"]
    doc = it.load(root)
    if doc is not None and not it.shown(doc, close_ms + VIEWS_CURRENT_MS).get("stale"):
        row = (doc.get("markets") or {}).get(coin) or {}
        if row.get("state") and row["state"] != it.NOT_READ:
            parts.append(f"{row['state']} 1D")
        cls = row.get("class")
        word = ((doc.get("classes") or {}).get(cls) or {}).get("word") if cls else None
        if word and word != it.NOT_READ:
            parts.append(f"{cls}: {word}")
    return f'<div class="sigl sctx">{h(" · ".join(parts))}</div>'


# -- the card ------------------------------------------------------------------------------------------------------

def words(sig: dict) -> str:
    """The scenario in the Retail language (spec §7, the Home's words): a Watching « Break above $281 », « Bounce from
    $4.55 », « Rejection at $88.60 »; a Ready « Broke above $281 », « Held $4.55 », « Rejected at $88.60 »."""
    lv, long = ui.price_text(sig["level"]), sig["side"] == "long"
    if sig["state"] == hx.READY:
        if sig["scenario"] == hx.BREAK:
            return f"Broke {'above' if long else 'below'} {lv}"
        return f"Held {lv}" if long else f"Rejected at {lv}"
    if sig["scenario"] == hx.BREAK:
        return f"Break {'above' if long else 'below'} {lv}"
    return f"Bounce from {lv}" if long else f"Rejection at {lv}"


def condition(sig: dict) -> str:
    """The Trigger row's words: « 4H close above $3,690.0 », « Touch $0.043177–$0.043997 », « — » not read."""
    t, long = sig["trigger"], sig["side"] == "long"
    if t["kind"] == "touch":
        return f"Touch {ui.price_text(t['low'])}–{ui.price_text(t['high'])}"
    if t["kind"] == "close":
        return f"4H close {'above' if long else 'below'} {ui.price_text(t['price'])}"
    return "—"


def plan_of(sig: dict) -> dict:
    """WHAT « COPY TRADE » PREPARES (the existing gesture, `asset_page.SCRIPT` `[data-use]`: one change to the ticket's
    preparation, nothing sent): a limit at the zone's worst price — inside the zone it fills at once, never beyond W, the
    price the RR is counted from (O58) —, the plan's stop and target, the bound beside its entry (`manual.at_its_bound`:
    the one limit allowed at or past the price, the bound as the server holds it, `Desk._at_its_bound`) and the signal it
    comes from (`manual._origin`): what the server's pre-send control judges at the press and at the entry's own step."""
    pl = sig["plan"]
    w = f"{pl['worst'].normalize():f}"
    return {"direction": sig["side"], "kind": "limit", "entry": w, "bound": w,
            "stop": f"{pl['stop'].normalize():f}", "target": f"{pl['target'].normalize():f}",
            "origin": {"signal": sig["identity"], "system": SYSTEM_SIGNAL}}


def _row(name: str, value: str, tip: str = "") -> str:
    return (f'<div class="cr r1"><span>{h(name)}{ui.info(tip) if tip else ""}</span><b>{value}</b></div>')


def _pct(x) -> str:
    return f"{D(str(x)):.1f} %"


def card(sig: dict, *, price, current: bool, use: bool, folded: bool = True) -> str:
    """THE SIGNAL'S CARD, `#oiideas` as the idea card's block: its header (the asset, its side, its scenario), six rows,
    the action slot. `price`: the signal's market's price the page shows (its row's mark, the engine's prices);
    `current`: that price is of the minute; `use`: the ticket prepares on a market the order network trades. Its
    `data-sig` what it says, so that a page left open redraws it only when that changes. FOLDED AT THE ARRIVAL
    (`folded`; Vincent, 2026-12-06: « Trade ID replié à arrivée et recherche/changement actif »): its header — the asset,
    its side, its scenario and state — alone, its rows and its levels on the chart one press away (`asset_page.SCRIPT`,
    `fold`, which keeps the trader's choice across its redraws, by its `data-id`). ITS STATE IN WORDS, « Show » or
    « Hide », never a fold sign (Vincent, 2026-12-06: « Je ne veux jamais voir ce petit signe-là de déplier/plier »)."""
    long = sig["side"] == "long"
    side = f'<i class="{"pos" if long else "neg"}">{"Long" if long else "Short"}</i>'
    head = (f'<button type="button" class="ih" aria-expanded="{"false" if folded else "true"}"><span class="n2">{ui.logo(sig["coin"])}'
            f'<span><b>{h(ui.short(sig["coin"]))} {side}</b><em>{h(words(sig))}</em></span></span>'
            f'<span class="shw">{"Show" if folded else "Hide"}</span></button>')
    mute, slot, said = "", "", sig["state"]
    if sig["state"] == hx.WATCHING:
        t = sig["trigger"]
        if price is None or t.get("price") is None:
            where = "—"
        else:
            p = D(str(price))
            #: A CLOSE IS AWAITED BEYOND ITS PRICE (above for a long); A TOUCH, THE PRICE COMING BACK INTO THE BAND (down
            #: to its high for a long). The price already beyond a close's price says by how much — a trader reads how far
            #: past it the bar under way runs (UX review of 8f3ff675, finding 4) —; already in the band, « In band »
            up = long if t["kind"] == "close" else not long
            passed = (p >= t["price"]) if up else (p <= t["price"])
            d = _pct(abs(p - t["price"]) / p * 100)
            if t["kind"] == "touch" and passed:
                #: IN THE BAND ONLY BETWEEN ITS BOUNDS (finding 4): past its far bound, by how much
                edge = t["low"] if long else t["high"]
                beyond = (p < edge) if long else (p > edge)
                gap = (f"{_pct(abs(p - edge) / p * 100)} {'below' if long else 'above'} the band" if beyond
                       else "In band")
            else:
                gap = f"{d} {'above' if long else 'below'}" if passed else f"{d} away"
            where = f"{h(ui.price_text(p))} · {gap}"
        o = sig.get("objective")
        rows = (_row("State", "Watching") + _row("Trigger", h(condition(sig)), READY_ALSO)
                + _row("Invalid", h(f"4H close {'under' if long else 'over'} {ui.price_text(sig['invalidation'])}"),
                       INVALID_ALSO)
                + _row("Potential target", h(ui.price_text(o)) if o is not None else "—")
                + _row("Setup", h(sig.get("configuration") or "—")) + _row("Price", where))
    else:
        pl = sig["plan"]
        z = zone(sig, price, current)
        said += f"/{z['state']}"
        lo, hi = sorted((pl["close"], pl["worst"]))
        state = (f'Ready · in zone{ui.info(IN_ZONE_I)}' if z["state"] == "in" else "Ready")
        rows = (_row("State", state) + _row("Entry zone", h(f"{ui.price_text(lo)}–{ui.price_text(hi)}"))
                + _row("Stop", h(ui.price_text(pl["stop"]))) + _row("Target", h(ui.price_text(pl["target"])))
                + _row("RR net", "—" if pl["net_rr"] is None else h(f"{pl['net_rr']:.1f}"), RR_I)
                + _row("Ends", h(_when(pl["valid_until_ms"]))))
        if z["state"] == "in":
            if use:
                said += "/use"
                slot = (f'<button type="button" class="btn go wide{"" if long else " sh"}" data-use="{h(sig["identity"])}"'
                        f' data-plan="{h(json.dumps(plan_of(sig)))}">Copy trade</button>')
        elif z["state"] == "out":
            mute = " mute"
            slot = f'<span class="oz1">Out of zone · {_pct(z["gap"])}</span>'
        else:
            mute = " mute"
            slot = '<span class="oz1">Not checked</span>'
    sig_ = f"{sig['identity']}/{said}"
    return (f'<div class="ideas" id="oiideas" data-sig="{h(sig_)}"><div class="idea sg1{" used" if folded else ""}"'
            f' data-id="{h(sig["identity"])}">{head}'
            f'<div class="ib{mute}">{rows}<div class="sl1">{slot}</div></div></div></div>')


def lines(sig: "dict | None") -> list:
    """THE SIGNAL'S LEVELS ON THE CHART, as the idea card's (`idea_card.lines`: held lines marked `idea`, drawn while its
    card is open): the level watched, its invalidation; a Watching its potential target and, a Bounce touched, its
    trigger; a Ready its entry zone's two bounds, its stop and its target."""
    if not sig:
        return []
    grey = "#8B8B93"
    out = [{"price": float(sig["level"]), "title": "Level", "color": grey, "idea": True, "name": "Level"},
           {"price": float(sig["invalidation"]), "title": "Invalid", "color": grey, "idea": True, "role": "bound",
            "name": "Invalid"}]
    if sig["state"] == hx.READY:
        pl = sig["plan"]
        lo, hi = sorted((pl["close"], pl["worst"]))
        out += [{"price": float(x), "title": f"Idea entry {k}", "color": "#58a6ff", "idea": True, "role": "bound",
                 "name": "Idea entry zone"} for k, x in (("low", lo), ("high", hi))]
        out += [{"price": float(pl["stop"]), "title": "Idea stop", "color": "#FB7185", "idea": True, "name": "Idea stop"},
                {"price": float(pl["target"]), "title": "Idea target", "color": "#4ADE80", "idea": True,
                 "name": "Idea target"}]
        return out
    if sig.get("objective") is not None:
        out.append({"price": float(sig["objective"]), "title": "Potential target", "color": grey, "idea": True,
                    "name": "Potential target"})
    t = sig.get("trigger") or {}
    if sig["scenario"] == hx.BOUNCE and t.get("kind") == "close":
        out.append({"price": float(t["price"]), "title": "Trigger", "color": grey, "idea": True, "role": "bound",
                    "name": "Trigger"})
    return out


def marks(sig: "dict | None") -> list:
    """THE LEVEL'S CONTACTS, ONE MARK EACH ON ITS CANDLE (W1: the level and its contacts), as the chart marks a pivot
    (`chart.oiAbcMarkers`, on 4h candles), no letter."""
    if not sig:
        return []
    return [{"name": "", "price": float(sig["level"]), "time": t // 1000} for t in sig.get("contacts") or ()]


#: THE CARD'S OWN RULES, OVER THE IDEA CARD'S (`idea_card.CSS`, served with it): the header's asset and scenario, six
#: rows of one height, the action slot reserved in every state (W1: the ticket below never moves), « Out of zone »
CSS = """
.idea.sg1 .ih{min-height:56px}.idea.sg1 .ih .n2{display:flex;align-items:center;gap:10px;padding:6px 0;min-width:0}
.idea.sg1 .ih .n2 .logo{width:24px;height:24px}
.idea.sg1 .n2>span{display:flex;flex-direction:column;align-items:flex-start;gap:1px;min-width:0}
.idea.sg1 .n2 b{font-weight:600}.idea.sg1 .n2 b i{font-style:normal;font-weight:500;margin-left:4px}
.idea.sg1 .n2 em{font-style:normal;color:var(--oi-sub);font-size:var(--oi-fs-sm);font-weight:400}
.idea.sg1 .cr.r1{min-height:33px;align-items:center;padding:0}.idea.sg1 .cr.r1 span{white-space:nowrap;display:inline-flex;align-items:center;gap:2px}
.idea.sg1 .cr.r1 b{font-weight:500;font-variant-numeric:tabular-nums;text-align:right;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;display:inline-flex;align-items:center;gap:2px}
.idea.sg1 .sl1{height:44px;margin:12px 0 4px;display:flex;align-items:center}
.idea.sg1 .sl1 .btn.go{margin:0;width:100%}
.idea.sg1 .oz1{width:100%;height:44px;display:flex;align-items:center;justify-content:center;border-radius:10px;
 border:1px solid var(--oi-line2);color:var(--oi-sub);font-size:var(--oi-fs-sm)}
.idea.sg1 .ib.mute .cr b{color:var(--oi-soft)}
/* ITS CONTEXT UNDER THE HEADER, ON A PHONE AT THE PAGE'S EDGES (16 px, as the header and the chart) */
@media(max-width:899px){.v6 .dchart>.sigl{padding:8px 16px 0}
 /* TWO LINES RESERVED (W1: its length changes between two closes — the card and the ticket under it never move) */
 .v6 .dchart>.sigl.sctx{min-height:calc(2 * 1.45em + 8px);box-sizing:border-box;line-height:1.45}}
"""
