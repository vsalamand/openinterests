"""AN ASSET'S IDEAS (`docs/machine/IDEAS-MANDATE.md` §5.1, §5.2; maquettes parcours 2): above the trade block — beside the
chart on a desktop, under it on a phone —, one row per idea (its strategy and its side), one open at a time, the one
the user came by open. THE CARD STARTS WITH THE DECISION (Vincent, 2026-11-12): its thesis and side; its plan — Entry
(the plan's bound), Stop, Target, RR · gross at the price now, « Time left »; « Copy trade »; then « Why »,
folded, its trigger in view, unfolded on Context, Setup and Trigger — one indicator a line, its value at the trigger and
now, for information.

A renderer, outside the order path (§7): it reads the ideas it is given, never their folder. No sentence is laid in the
interface; unknown is never a value."""
from __future__ import annotations

import json
from decimal import Decimal as D

from openinterests.app import columns
from openinterests.app import ui

h = ui.h
STEP = {"4h": 4 * 3_600_000, "Daily": 86_400_000}
#: a measure's condition as Markets' chips write it
SYMBOL = {"above": ">", "below": "<", "at_least": "≥", "at_most": "≤"}


def rr_now(idea: dict, mark) -> "tuple[str, bool] | None":
    """THE RR OF THE ORDER « Use this plan » WOULD PREPARE NOW (§5.2, §5.3): at `mark` inside the entry bound — then
    estimated, « ≈ » —, else at the bound; gross, without fees or funding. None without a price."""
    p = idea["plan"]
    bound, stop, target = D(p["entry"]), D(p["stop"]), D(p["target"])
    if mark is None:
        return None
    m, long = D(str(mark)), idea["direction"] == "long"
    inside = m <= bound if long else m >= bound
    at = m if inside else bound
    if (long and at <= stop) or (not long and at >= stop):
        return None
    return f"{(abs(target - at) / abs(at - stop)).quantize(D('0.1'))}", inside


def plan_of(idea: dict) -> dict:
    """WHAT « USE THIS PLAN » PREPARES (Trade Ideas mandate §5.3, §7): a limit at the plan's bound, its stop and Target,
    and the idea's origin — its strategy and its four parts as judged at its birth, their fingerprint — for the trade's
    record. The page sends it; nothing reads the ideas on the way."""
    p = idea["plan"]
    return {"direction": idea["direction"], "kind": "limit", "entry": p["entry"], "stop": p["stop"],
            "target": p["target"],
            #: THE BOUND APART FROM THE ENTRY (Codex adversarial review of f48cdbd5: a price typed while this change was
            #: in flight is merged into it, its Entry overwritten): the one limit allowed at or past the price
            #: (`manual.at_its_bound`) is the Entry still equal to it
            "bound": p["entry"],
            "origin": {"idea": idea["id"], "strategy": idea["strategy"], "name": idea["name"], "version": idea["version"],
                       "sha256": idea["sha256"], "close_ms": idea["close_ms"],
                       #: ITS END, ITS LEVELS, THE NETWORK THAT JUDGES IT (framing 61 §5.2): Mainnet's candles
                       "valid_until_ms": idea["valid_until_ms"], "stop": p["stop"], "target": p["target"],
                       "network": "mainnet",
                       "parts":[{k: v[k] for k in ("role", "element", "params", "comparison", "values", "value")}
                                 for v in idea["values"]]}}


#: THE CARD SAYS THE FUNDING ONLY WHEN IT WEIGHS (Trade Ideas mandate §5.3): from 0.1 R a day of an open position paid
#: — a display rule, never a risk limit
FUNDING_SHOWN = D("0.1")


def _funding(idea: dict, rate) -> str:
    """« −0.5R/day », red, as Hyperliquid says an amount paid (Vincent, UX-I2): the hourly rate × 24 over the risk per unit,
    at the bound — the size cancels out; a long pays a positive rate, a short a negative one. Nothing when it is
    received, under 0.1 R a day, or not read."""
    if rate is None:
        return ""
    p, long = idea["plan"], idea["direction"] == "long"
    bound, stop, x = D(p["entry"]), D(p["stop"]), D(str(rate))
    if x == 0 or (x > 0) != long or bound == stop:
        return ""
    r = (abs(x) * 24 * bound / abs(bound - stop)).quantize(D("0.1"))
    #: « FUNDING », as the ticket says it (Vincent, 2026-11-22: « On n'affiche jamais "Mainnet" dans le produit »)
    return _row("Funding", f"−{r}R/day", "neg") if r >= FUNDING_SHOWN else ""


def _row(name: str, value: str, cls: str = "", tip: str = "") -> str:
    """A ROW: its name — and `tip`, its precision, behind a ⓘ beside the name — then its figure, exact: never a « ≤ »,
    « ≈ » nor a ⓘ before it (Vincent, 2026-11-30: « soit tu mets un chiffre, soit tu le mets pas »)."""
    return (f'<div class="cr"><span>{h(name)}{ui.info(tip) if tip else ""}</span>'
            f'<b{f" class={chr(34)}{cls}{chr(34)}" if cls else ""}>{value}</b></div>')


#: WHAT « ≤ » SAID, IN THE ROW'S NAME (review 85, under Vincent's rule of 2026-11-30: « soit tu mets un chiffre, soit tu
#: le mets pas » — no sign before a figure; the bound in the row's name is this review's choice): the plan's entry
#: is a bound — « Copy trade » prepares a limit there, filled at once at the price inside it —, named as the chart names
#: a bound (« Max buy » / « Min sell », the four journeys' review, 2026-10-29). WHAT « ≈ » SAID, BEHIND ITS ⓘ: the RR,
#: inside the bound, read at the price now
BOUND = {True: "Max buy", False: "Min sell"}
RR_TIP = "At the price now"


def zone_of(plan: dict) -> "tuple | None":
    """AN ENTRY ZONE OF TWO BOUNDS, LOW THEN HIGH (Vincent, 2026-12-01, GO of review 85: the Break / Bounce signals'
    zone « avec deux bornes » — never read as a maximum or a minimum alone): the plan's `zone` {near, far}, else None —
    the plan's one bound, « Max buy » / « Min sell »."""
    z = plan.get("zone")
    if not z:
        return None
    return tuple(sorted((D(str(z["near"])), D(str(z["far"])))))


def _value(metric: str, x) -> str:
    return "—" if x is None else h(columns.value_text(metric, D(str(x))))


def _cond(metric: str, op: str, v, window: str) -> str:
    from openinterests.app import markets_filters as mf
    from openinterests.market import readings
    amt = "0" if columns.number(v[0]) == 0 else mf.amount(metric, v[0])
    unit = readings.unit_of(metric, window)
    return f"{unit} · {SYMBOL[op]} {amt}" if unit else f"{SYMBOL[op]} {amt}"


def _line(metric: str, cond: str, then, now, *, label: "str | None" = None, live: bool = True) -> str:
    """ONE INDICATOR, ONE LINE: its name and condition — or a condition's words, `label` (HTML) —, its value at the
    trigger and, `live`, now."""
    said = label if label is not None else f'{h(columns.METRICS[metric]["name"])}<small>{h(cond)}</small>'
    return (f'<div class="il"><span>{said}</span>'
            f'<b>{_value(metric, then)}' + (f'<small>now {_value(metric, now)}</small>' if live else "") + '</b></div>')


def _part(v: dict, row: dict, live: bool = True) -> str:
    """A CONDITION AS THE LIBRARY AND THE STRATEGY'S PAGE WRITE IT (lot 4 review, round 5: never a setup's name as if it
    were a reading — `condition_words.words`, `strategies.picker`'s), then its values at the trigger and now: a reading's
    words over each of its measures; a measure's or a level's words on its own line."""
    from openinterests.ideas import condition_words
    from openinterests.market import readings
    words = f'<span class="cw">{h(condition_words.words(v))}</span>'
    if v["element"] == "m.reading":
        w = v["params"]["window"]
        then = {m["metric"]: m["value"] for m in v.get("measures") or ()}
        return f'<div class="iw">{words}</div>' + "".join(
            _line(c["metric"], _cond(c["metric"], c["op"], c["v"], w), then.get(c["metric"]),
                  columns.value(row, c["metric"], w), live=live) for c in readings.where(v["params"]["reading"]))
    p = v["params"]
    if v["element"] == "m.level":
        #: THE PRICE AGAINST A LEVEL OF DATA, as Data says it: « price −4.4 % »
        def pc(x):
            return "—" if x is None else h(f"{D(str(x)):+.1f}%")
        return (f'<div class="il"><span>{words}</span>'
                f'<b>{pc(v["value"])}' + (f'<small>now {pc(readings.level_gap(row, p["level"]))}</small>' if live else "")
                + '</b></div>')
    return _line(p["metric"], "", v["value"], readings.measure(row, p["metric"], p["window"]), label=words, live=live)


def _trigger_words(idea: dict) -> str:
    t, long = idea["trigger"], idea["direction"] == "long"
    #: THE CLOSE'S AGE, « 3h ago » (pump.fun), its exact time on hover
    return f"{h(ui.UNIT_WORDS[idea['unit']])} close {ui.ago(idea['close_ms'])} · {'above' if long else 'below'} " \
           f"{h(ui.price_text(t['level']))}"


def _chev() -> str:
    from openinterests.app.asset_page import CHEV
    return CHEV


def card(idea: dict, row: dict, *, mark, open_: bool, use: bool, price=None) -> str:
    """ONE IDEA: its row, and when open its card (§5.2). `mark`, the order network's price, judges its RR and its plan
    (§5.4); `price`, Mainnet's, its « Price » row on Testnet."""
    long = idea["direction"] == "long"
    side = f'<span class="{"pos" if long else "neg"}">{"Long" if long else "Short"}</span>'
    head = (f'<button type="button" class="ih" data-idea="{h(idea["id"])}" aria-expanded="{"true" if open_ else "false"}">'
            f'<b>{h(idea["name"])}</b><span>{side}<i class="chev">{_chev()}</i></span></button>')
    if not open_:
        return f'<div class="idea shut">{head}</div>'
    rr = rr_now(idea, mark)
    #: ITS PRICE, MAINNET'S, ON TESTNET (Vincent, 2026-11-14): the price its RR is read at, live on Mainnet's stream —
    #: beside the ticket's « Testnet price »; said « Price », Mainnet never shown (Vincent, 2026-11-22)
    from openinterests.execution import network
    two = network.two_networks()
    price = (f'<div data-net="main" data-coin="{h(idea["coin"])}">'
             + _row("Price", f'<span data-px>{h(ui.price_text(price))}</span>' if price is not None
                    else ui.skeleton("span", attrs=" data-px")) + "</div>") if two else ""
    plan = (price + _levels(idea)
            + _row("RR · gross", h(rr[0]) if rr else "—", tip=RR_TIP if rr and rr[1] else "")
            + _funding(idea, row.get("funding"))
            + _row("Time left", ui.left(idea["valid_until_ms"], bare=True)))
    #: THE PRICE BEYOND THE STOP, NO PLAN TO USE (mandate §5.4; independent review, UX-I2): « Use this plan » is not offered
    use = use and rr is not None
    #: « COPY TRADE », IN THE IDEA'S SIDE'S COLOUR (Vincent, 2026-11-15: « Le CTA devrait s'appeler autrement, peut-être
    #: Copy trade ? », « aligne la couleur sur la direction du trade »): it fills the ticket; « Place order » sends
    button = (f'<button type="button" class="btn go wide{"" if long else " sh"}" data-use="{h(idea["id"])}" '
              f'data-plan="{h(json.dumps(plan_of(idea)))}">Copy trade</button>' if use else "")
    why = _why(idea, row)
    return f'<div class="idea">{head}<div class="ib">{plan}{button}{why}</div></div>'


def _levels(idea: dict) -> str:
    """ITS PLAN: Entry, Stop, Target — the open card's rows, and the ended card's (Vincent, 2026-11-15)."""
    p, long = idea["plan"], idea["direction"] == "long"
    z = zone_of(p)
    entry = (_row("Entry zone", f"{h(ui.price_text(z[0]))} – {h(ui.price_text(z[1]))}") if z
             else _row(BOUND[long], h(ui.price_text(p["entry"]))))
    return (entry
            + _row("Stop", h(ui.price_text(p["stop"]))) + _row("Target", h(ui.price_text(p["target"]))))


def _why(idea: dict, row: dict, live: bool = True) -> str:
    """ITS WHY, FOLDED: its conditions by data's family, its trigger; an idea ended, its values at the trigger only
    (independent review of fef4c809: a value now beside a dead signal reads as a result)."""
    long = idea["direction"] == "long"
    t = idea["trigger"]
    #: ITS CONDITIONS BY DATA'S FAMILY (Vincent, 2026-11-13: Context and Setup one part, « Conditions ») — an idea born
    #: before reads the same: its values keep their roles, both are conditions
    from openinterests.market import readings
    conds = [v for v in idea["values"] if v["role"] in ("context", "precondition")]
    #: BY DATA'S FAMILY, ITS NAME ALONE (lot 4 review, round 5: « Spot / perps pressure · Spot bid » wrote a setup's name
    #: as if it were a reading), each condition in the library's and the strategy page's words (`_part`)
    cond = "".join(f'<div class="if">{h(fam)}</div>' + "".join(_part(v, row, live) for v in vs)
                   for fam, vs in readings.by_family(conds))
    trig = (f'<div class="il"><span>{h(ui.UNIT_WORDS[idea["unit"]])} close · {ui.ago(idea["close_ms"])}'
            f'<small>{"above" if long else "below"} the {h(t["n"])}-candle {"high" if long else "low"}</small></span>'
            f'<b>{h(ui.price_text(t["close"]))}<small>{"&gt;" if long else "&lt;"} {h(ui.price_text(t["level"]))}</small></b></div>')
    return (f'<details class="iwhy"><summary><span>Why</span><b>{_trigger_words(idea)}</b></summary>'
            f'<div class="ig">Conditions</div>{cond}<div class="ig">Trigger</div>{trig}</details>')


#: AN IDEA'S END IN A SIGNAL'S WORDS (Strategies › Ideas mandate §3.5); its result, in R only, beside it (`result_of`,
#: Vincent 2026-11-15) — never a P&L. An idea not live, neither taken nor ended in its book, is its strategy's switched off, not yet judged
END_WORDS = {"stop": "Stop touched", "target": "Target touched", "validity": "Expired", "strategy_off": "Strategy off"}


def end_of(idea: dict) -> tuple:
    """`(its reason's words, its hour)`: the hour of the 1h candle that showed the end — no minute invented, « Fri 14:00 »
    —, or "" when its book says none yet."""
    end = idea.get("end") or {}
    at = end.get("at_ms")
    return (END_WORDS.get(end.get("reason"), END_WORDS["strategy_off"]),
            ui.at(int(at) // 3_600_000 * 3_600_000, "dhm") if at is not None else "")


#: ITS RESULT'S CONVENTION, BEHIND A ⓘ (Vincent, 2026-11-09: secondary information behind a ⓘ)
RESULT_TIP = "Taken at its Entry when the idea was given; fees and funding aside."


def result_of(idea: dict) -> "tuple | None":
    """AN ENDED IDEA'S RESULT IN R (Vincent, 2026-11-15: « ce serait bien de voir le résultat du trade »): taken at its
    Entry when the idea was given, its Target touched gives its plan's R, its stop −1R; an expiry or a strategy off,
    no trade's end: None. `(« +2.0R », its tone)` — nothing invented, no size, no fill."""
    reason = (idea.get("end") or {}).get("reason")
    if reason not in ("stop", "target"):
        return None
    p = idea["plan"]
    e, s, t = D(str(p["entry"])), D(str(p["stop"])), D(str(p["target"]))
    if e == s:
        return None
    r = abs(t - e) / abs(e - s) if reason == "target" else D(-1)
    return (("+" if r >= 0 else "−") + f"{abs(r):.1f}R", "pos" if r >= 0 else "neg")


def ended_card(idea: dict, row: "dict | None" = None) -> str:
    """THE CARD OF THE IDEA ASKED, ENDED (§5.2): its strategy and side, « Ended », its reason and hour; then, to read,
    its result in R (`result_of`), its plan and its why (Vincent, 2026-11-15: « quel intérêt d'afficher un bloc Idea
    Ended si on ne peut pas voir le contenu du trade ? », « ce serait bien de voir le résultat du trade ») — no price, no
    RR, no time left, no button."""
    words, at = end_of(idea)
    return (f'<div class="idea ended" role="status"><div class="ih"><b>{h(idea["name"])}</b>'
            f'<span>{"Long" if idea["direction"] == "long" else "Short"}</span></div>'
            f'<div class="ib">{_row("Ended", h(words) + (f" · {at}" if at else ""))}'
            + (_row("Result", f'<span class="{res[1]}">{res[0]}</span>', tip=RESULT_TIP) if (res := result_of(idea)) else "")
            + f'{_levels(idea)}'
            f'{_why(idea, row or {}, live=False)}</div></div>')


def block(coin: str, ideas, row: "dict | None", *, mark, chosen: "str | None", use: bool, lost: bool = False,
          ended: "dict | None" = None, price=None) -> str:
    """THE ASSET'S IDEAS ABOVE ITS TRADE BLOCK, the newest first; the one named by `chosen` open, none named the first;
    none: nothing — the page is today's. `lost`, the idea the address names is no idea of this asset's (Strategies ›
    Ideas mandate §5.2): « Idea not found » in place of its card, the others folded. Its `data-sig`, what it says —
    its ideas, the one open, « not found » —: a page left open redraws it only when that changes. `ended`, the idea the
    address names, ended: its « Ended » card in place of its card (lot E), the others folded."""
    mine = [i for i in ideas or () if i["coin"] == coin]
    if not mine and not lost and not ended:
        return ""
    first = opened(mine, chosen)
    on = (first or {}).get("id")
    #: THE PLAN OFFERED OR NOT, IN ITS SIGNATURE (Codex on fb81d6ea): the order network's price missed, then read, draws
    #: « Use this plan » again in place — a price that only moves leaves the card as it is
    offered = use and first is not None and rr_now(first, mark) is not None
    sig = ("|".join(i["id"] for i in mine) + f"/{on or ''}" + ("/lost" if lost else "") + ("/use" if offered else "")
           + (f"/ended:{(ended.get('end') or {}).get('reason')}" if ended else ""))
    gone = ('<div class="idea gone" role="status"><div class="ih"><b>Idea not found</b></div></div>' if lost
            else ended_card(ended, row) if ended else "")
    return (f'<div class="ideas" id="oiideas" data-sig="{h(sig)}">' + gone
            + "".join(card(i, row or {}, mark=mark, open_=i["id"] == on, use=use, price=price) for i in mine) + "</div>")


def opened(mine: list, chosen: "str | None") -> "dict | None":
    """THE IDEA OPEN ON THE PAGE: the one the link names (`?idea=`); none named, the first. A link naming an idea no
    longer live — taken by a trade, ended, judged too late, unknown — opens none, never another (issue #1320)."""
    if chosen is None:
        return mine[0] if mine else None
    return next((i for i in mine if i["id"] == chosen), None)


def lines(idea: "dict | None") -> list:
    """THE OPEN IDEA ON THE CHART (§5.2): its trigger's level, its entry, its stop, its Target. ITS LEVELS NAMED THE
    IDEA'S (Vincent, 2026-11-21: « Idea stop », « Idea target » — the ticket's lines keep « Stop loss » and « Target »),
    each marked `idea`: the page draws them only while the idea's card is open (`asset_page.SCRIPT`, `oiIdeaShown`).
    ITS ENTRY TOO (review 85, Vincent, 2026-12-01: « je vois mal où se trouve le entry price sur le chart »): its bound,
    drawn and named as a bound — « Idea max buy », « Idea min sell » —, never as a limit resting: inside it, « Copy
    trade »'s limit fills at once at the price (`manual.at_its_bound`; independent review of review 85)."""
    if not idea:
        return []
    long, p = idea["direction"] == "long", idea["plan"]
    z = zone_of(p)
    #: A ZONE, ITS TWO BOUNDS, EACH NAMED THE ZONE'S; ONE BOUND, ITS NAME (GO of review 85)
    entry = ([{"price": float(x), "title": f"Idea entry {k}", "color": "#58a6ff", "idea": True, "role": "bound",
               "name": "Idea entry zone"} for k, x in zip(("low", "high"), z)] if z else
             [{"price": float(p["entry"]), "title": "Idea entry", "color": "#58a6ff", "idea": True, "role": "bound",
               "name": f"Idea {BOUND[long].lower()}"}])
    return [{"price": float(idea["trigger"]["level"]), "title": "Level", "color": "#8B8B93", "idea": True,
             "name": f"{idea['trigger']['n']}-candle {'high' if long else 'low'}"}] + entry + [
            {"price": float(p["stop"]), "title": "Idea stop", "color": "#FB7185", "idea": True, "name": "Idea stop"},
            {"price": float(p["target"]), "title": "Idea target", "color": "#4ADE80", "idea": True,
             "name": "Idea target"}]


#: THE IDEA'S UNIT, WHAT A PAGE OPENED FROM IT OPENS ON (Vincent, 2026-11-21): the chart's timeframe, Data's window
CHART_TF = {"4h": "4h", "Daily": "1d"}
DATA_PERIOD = {"4h": "4h", "Daily": "24h"}


def named(live, coin: str, chosen: "str | None") -> "dict | None":
    """THE IDEA THE PAGE WAS OPENED FROM (Vincent, 2026-11-21): the live idea of this asset its address names
    (`?idea=`). No idea named — the first card open by default —, another asset's, or one no longer live: none."""
    if not chosen:
        return None
    return next((i for i in live or () if i["id"] == chosen and i["coin"] == coin), None)


CSS = """
.ideas{display:flex;flex-direction:column;gap:8px;margin-bottom:12px}
/* ON A PHONE, THE TICKET'S EDGES (served a77eac4f, 2026-11-14: the cards ran edge to edge): 16 px from the screen's, as
   `.v6 .tb`; on a desktop, the side column's */
@media(max-width:899px){.v6 .ideas{margin:10px 16px 12px}}
.iwhy .iw{margin:6px 0 0;font-size:var(--oi-fs-sm);color:var(--oi-text)}.iwhy .il .cw{color:var(--oi-text)}
/* THE TRADE BLOCK'S CARD (`trade_view` .tb, Vincent UX-I2: « je ne veux pas multiplier les composants UI ») */
.idea{border:1px solid #26262B;border-radius:16px;background:#121214}
.idea .ih{display:flex;width:100%;justify-content:space-between;align-items:center;gap:8px;min-height:44px;padding:0 14px;
 border:0;background:none;color:var(--oi-text);font:inherit;text-align:left;cursor:pointer}
.idea .ih span{display:inline-flex;gap:8px;align-items:center}.idea .ih .chev{display:inline-flex;font-style:normal;color:var(--oi-sub)}
.idea:not(.shut) .ih .chev svg{transform:rotate(180deg)}
.idea.ended .ih{cursor:default}.idea.ended .ih span{color:var(--oi-sub)}.idea.ended .ib{padding-bottom:6px}
.idea.gone{border-style:dashed;background:none}.idea.gone .ih{cursor:default}.idea.gone .ih b{font-weight:500;color:var(--oi-sub)}.idea .ib{padding:0 14px 12px}.idea .cr{display:flex;justify-content:space-between;padding:6px 0;font-size:var(--oi-fs-md)}
.idea .cr>span{color:var(--oi-sub)}.idea .btn.go{width:100%;margin:10px 0 6px}
.idea .btn.go.sh{background:var(--oi-down);border-color:var(--oi-down);color:#2A0710}
.iwhy summary{display:flex;justify-content:space-between;gap:8px;padding:8px 0;cursor:pointer;list-style:none;
 color:var(--oi-sub);font-size:var(--oi-fs-sm)}.iwhy summary::-webkit-details-marker{display:none}
.iwhy summary b{font-weight:500;color:var(--oi-text)}.iwhy .ig{margin:8px 0 2px;color:var(--oi-sub);font-size:var(--oi-fs-xs)}.idea.used .ib{display:none}.idea.used .ih .chev{transform:rotate(180deg)}.iwhy .if{margin:4px 0 0;color:var(--oi-dim);font-size:var(--oi-fs-xs)}
.iwhy .il{display:flex;justify-content:space-between;gap:8px;padding:5px 0;font-size:var(--oi-fs-sm)}
.iwhy .il small{display:block;color:var(--oi-dim);font-size:var(--oi-fs-xs);font-weight:400}.iwhy .il b{text-align:right}
"""
