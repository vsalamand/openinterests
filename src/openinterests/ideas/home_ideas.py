"""THE HOME'S TRADE IDEAS, FROM THE ENGINE'S OUTPUT (lot H1; framing
`openinterests-reviews/81-trading-intelligence/DECISIONS-2026-11-30.md`, « Vivante n'est pas exécutable », the D7 brief
and « D7 — GO WITH CONDITIONS »: O62, O63, O59; `81-trading-intelligence/O56-O58.md`: O57, O60; the validated mockups
`77-trade-like-a-machine/v2/build/D7/`).

WHAT IT READS: the engine's views of the last judged close — one per market, `hypotheses.view` as `hypotheses.judge`
returns it (its `publishable` and `held` set) — persisted by the pass that runs the engine at each 4h close under
`<root>/VIEWS` (`views_doc`, the contract below). No such pass runs yet: no file, no idea — the Home says it has none,
never an invented one.

WHAT IT DECIDES: nothing of trading. THE SELECTION IS THE ENGINE'S (`hypotheses.home`, spec §6, O57: every Ready in view
ranked, then the first five Watching of the same ranking) — never changed for a graphic reason. THE DISPLAY (coordinator's
decision, 2026-11-30): the Ready executable now first, then those out of their zone or not checked, each group in the
engine's order; the five Watching sorted by the distance of the price to their trigger in %, nearest first, then — behind
« See all » — the others of the engine's ranking, sorted the same way. O62 is `hypotheses.ready_counts`, on the prices
given. Each Ready's zone is `hypotheses.execution` on the price the page shows (O59: the server's pre-send control reads
the same function and decides; the display never does): « in », « out » with its distance to the zone in % and its side,
or « not checked » — the price not current (a late capture) or not read: never « in ».

THE CONTRACT ASKED OF THE ENGINE'S PASS (`VIEWS`, written whole, atomically, at each close it judges):
    {"system_id": "break-bounce", "version": <int>, "close_ms": <the close judged>, "at_ms": <written>,
     "views": [<hypotheses.view(...)> with "publishable" and "held", its Decimals as strings, one per market judged]}

No clock, no network; no order, account, execution, notify or page module (`tests/test_home_page.py`)."""
from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path

from . import hypotheses as hx

D = Decimal
SYSTEM = hx.SYSTEM
#: WHERE THE PASS WRITES THE LAST CLOSE'S VIEWS (the contract above), under the state root
VIEWS = f"hypotheses/{SYSTEM}-views.json"
IN, OUT, NOT_CHECKED = "in", "out", "not_checked"
#: THE PASS'S DOCUMENT IS OF THE LAST CLOSE WHILE THE NEXT ONE IS NOT DUE: a close, and the minutes the pass takes after
#: it. Older, the pass missed a close: its Ready are never « in zone » (they may have ended since), the page says the
#: data is late (correctness review of 3dada4b0, finding 1)
VIEWS_CURRENT_MS = hx.H4 + 15 * 60_000


def views_doc(root) -> dict:
    """The pass's last document (`VIEWS`), or `{"views": [], "unread": True}` — absent or unreadable: UNKNOWN, never
    « nothing qualified » (ergonomics review of faff0cc0, finding 2; CLAUDE.md: `UNKNOWN` n'est jamais `FLAT`)."""
    try:
        doc = json.loads((Path(root) / VIEWS).read_text())
        if isinstance(doc, dict) and isinstance(doc.get("views"), list):
            return doc
    except (OSError, ValueError):
        pass
    return {"views": [], "unread": True}


def _thawed(v: dict) -> dict:
    """A view read back: its level and distance as Decimals, its plan's prices too."""
    out = dict(v)
    for k in ("level", "distance_atr_daily"):
        out[k] = None if v.get(k) is None else D(str(v[k]))
    if v.get("plan"):
        out["plan"] = {k: (None if v["plan"].get(k) is None else D(str(v["plan"][k])))
                       for k in ("close", "worst", "stop", "target", "net_rr")}
        until = v["plan"].get("valid_until_ms")
        out["plan"]["valid_until_ms"] = None if until is None else int(until)
    out.setdefault("elements", {})
    return out


def _pct(price, level) -> "Decimal | None":
    """The distance of the price to a level, in % of the price; None without a price."""
    if price is None or level is None or D(str(price)) == 0:
        return None
    return abs(D(str(price)) - D(str(level))) / D(str(price)) * 100


def _zone(plan: dict, side: str, price, current: bool) -> dict:
    """A living Ready's zone at `price` (`hypotheses.execution`): `{state, toward, gap}`, `gap` the distance of the
    price to the zone in % (0 inside). Not current or not read: « not checked », never « in »."""
    if price is None or not current:
        return {"state": NOT_CHECKED, "toward": None, "gap": None}
    ex = hx.execution(plan, side, price)
    if ex["state"] == hx.EXECUTABLE:
        return {"state": IN, "toward": None, "gap": D(0)}
    lo, hi = sorted((plan["close"], plan["worst"]))
    p = D(str(price))
    return {"state": OUT, "toward": ex["toward"], "gap": min(abs(p - lo), abs(p - hi)) / p * 100}


def _by_distance(items: list) -> list:
    """O60 display: the distance shown (one decimal), nearest first; a price not read last; the engine's order kept
    between equals (a stable sort)."""
    return sorted(items, key=lambda x: (x["pct"] is None, round(x["pct"], 1) if x["pct"] is not None else 0))


def read(views: list, prices: dict, rules: dict, *, current: bool, now_ms: "int | None" = None,
         closed_ms: "int | None" = None, shown: "int | None" = None) -> dict:
    """THE HOME'S TRADE IDEAS from the engine's `views` (`views_doc`) and `prices` `{coin: price}` (the price the page
    shows, None not read); `current`, whether those prices are current (a capture within `columns.CAPTURE_STALE_MS`);
    `now_ms` and `closed_ms`, the render's instant and the close the views judged (none given, neither is judged).

    A READY PAST ITS VALIDITY at `now_ms` is no Ready (its end, `validity`, the engine writes at its next pass). VIEWS
    OLDER THAN `VIEWS_CURRENT_MS` (the pass missed a close): every Ready « not checked », never « in », and `late`
    said. An end touched on a closed hour since the last close (stop, target, `late`) is the pass's to write: until it
    runs hourly, the server's pre-send control (`hypotheses.send_check`) is what refuses such an idea (O59).

    `{"ready", "watching", "shown", "counts", "late"}`: every Ready of the engine's selection, executable first; the
    Watching — the engine's first `shown` (its rules' `home_watching`), then the rest of its ranking —, each part by
    distance; each item `{coin, identity, side, scenario, level, price, pct, universe}`, a Ready with its `plan` and
    `zone`; O62's `counts` `{ready, executable}`."""
    late = now_ms is not None and closed_ms is not None and now_ms - int(closed_ms) > VIEWS_CURRENT_MS
    current = current and not late
    vs = [_thawed(v) for v in views if isinstance(v, dict) and v.get("coin")]
    if now_ms is not None:
        vs = [v for v in vs if not (v.get("state") == hx.READY and v.get("plan")
                                    and v["plan"].get("valid_until_ms") is not None
                                    and now_ms >= v["plan"]["valid_until_ms"])]
    sel = hx.home(vs, rules)
    n = hx.parameters(rules)["home_watching"] if shown is None else shown

    def item(v):
        price = prices.get(v["coin"])
        return {"coin": v["coin"], "identity": v.get("identity"), "side": v["side"], "scenario": v["scenario"],
                "level": v["level"], "price": price, "pct": _pct(price, v["level"]), "universe": v.get("universe")}

    #: AN END THE CURRENT PRICE ALREADY SAYS IS NO READY (ergonomics review of faff0cc0, finding 1; D6: « Terminée →
    #: plus une Ready ; on ne court pas après le prix »): past the zone's far edge toward the target — the hour's candle
    #: touched past W, it ends `late` — or at or past its stop — touched. Only on a current price: a stale one judges
    #: nothing (« not checked »)
    kept = [v for v in sel["ready"] if not (current and prices.get(v["coin"]) is not None
                                            and _ended(v["plan"], v["side"], prices[v["coin"]]))]
    ready = [dict(item(v), plan=v["plan"], zone=_zone(v["plan"], v["side"], prices.get(v["coin"]), current))
             for v in kept]
    ready.sort(key=lambda x: x["zone"]["state"] != IN)                     # stable: the engine's order in each group
    first = sel["watching"][:n]
    #: « SEE ALL »: THE REST OF THE ENGINE'S RANKING (`hypotheses.rank`, the one `home` cuts), never another order
    taken = {(v["coin"], v.get("identity")) for v in first}
    rest = [v for v in hx.rank([v for v in vs if v.get("publishable", True)])
            if v["state"] == hx.WATCHING and (v["coin"], v.get("identity")) not in taken]
    watching = _by_distance([item(v) for v in first]) + _by_distance([item(v) for v in rest])
    #: O62, ON THE PRICES GIVEN AND ONLY WHEN CURRENT — never the state of the last close for a price not checked
    live = {x["coin"]: x["price"] for x in ready if x["price"] is not None} if current else {}
    counts = hx.ready_counts([dict(v, execution=None) for v in kept], live)["overall"]
    return {"ready": ready, "watching": watching, "shown": n, "counts": counts, "late": late}


def _ended(plan: dict, side: str, price) -> bool:
    """Does the price say this Ready has ended: past its zone's far edge toward the target (`hypotheses.execution`'s
    « toward the target »: `late`), or at or past its stop?"""
    if hx.execution(plan, side, price)["toward"] == "target":
        return True
    p, stop = D(str(price)), plan.get("stop")
    return stop is not None and (p <= stop if side == "long" else p >= stop)


def watch_words(x: dict, price_text) -> str:
    """A Watching's scenario in the Retail language (spec §7): « Break above $281 », « Break below $3,860 »,
    « Bounce from $4.55 », « Rejection at $88.60 »."""
    lv = price_text(x["level"])
    if x["scenario"] == hx.BREAK:
        return f"Break {'above' if x['side'] == 'long' else 'below'} {lv}"
    return f"Bounce from {lv}" if x["side"] == "long" else f"Rejection at {lv}"


def ready_words(x: dict, price_text) -> str:
    """A Ready's scenario (spec §7): « Broke above $281 », « Broke below $3,860 », « Held $4.55 », « Rejected at
    $88.60 »."""
    lv = price_text(x["level"])
    if x["scenario"] == hx.BREAK:
        return f"Broke {'above' if x['side'] == 'long' else 'below'} {lv}"
    return f"Held {lv}" if x["side"] == "long" else f"Rejected at {lv}"
