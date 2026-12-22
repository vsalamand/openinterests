"""EACH REVIEWED ENTRY ON ITS TRADE'S ROW (epic-pre-order-review PO-REQ-87; coach spine AD-54, AD-58; technical design
2.2.0, AD-76): at every history insights pass, day or night, each trade row of the store (`history-insights.json`)
carries `reviews`, one item per reviewed entry that opened or grew it, adds included, `review`, its state, and
`entries`, how many orders opened or grew it.

- THE ENTRIES: the app's journaled entries (`trading.json`'s « journal » and « opened », read as a file: nothing of the
  orders is imported), each `{coin, at, long, cloid}`.
- AN ENTRY'S REVIEW is its state at the press (`preorder.record.press_state`, PO-REQ-59): the last drawn line on its
  market and side before its instant, AT MOST TWO DAYS BEFORE IT (`PRESS_WITHIN_MS`: the route draws again past its
  look-back, so an older line is another ticket's), read from the review records of the months of those two days. The
  limit, accepted: a ticket whose own review was never drawn (the route pending or failed, sent before its answer)
  within two days of an earlier review drawn on its market and side is read at that one. Its item:
  `{cloid, oids, at, drawn_t_ms, catalogue, horizon, reason, alert_id, dropped, fired, colours, shown, ran, facts,
  ticket}` — `facts` each fired fact's figures, values and row kind, `ticket` the drawn line's side and prices (the
  week's question's values, absent from an item kept before them), `reason`
  the horizon's (G1's set, AD-82), `dropped` the facts the selection cut (AD-84), `colours` each fired
  fact's band or colour (I2's band, never its displayed colour), `ran` the facts that applied and were read without
  firing (the effects' « could run and did not », AD-77). No press state: not reviewed (placed before the review
  existed, or its review never drawn) — never « nothing flagged ». The session's outcome is the records', read by the
  night (`coach.measure`), never copied here.
- THE TRADE: the entry's cloid gives its order's oids through the kept `historicalOrders` union — every oid that cloid
  ever named (a Limit modified takes a new oid under the same cloid), brought up at every pass that reads the union;
  the trade is the one any of whose fills carries one of them AND opens or grows it — a reversal's fill belongs to two
  trades, the review to the one it opens, never the one it closes (spine 1.2.0, finding C).
- « NOT READ »: a reviewed entry whose cloid has no oid yet, or, the union unread this pass, whose oids no trade's
  opening fill carries (a Limit modified since: its new oid unread) — the trades that entry may belong to (its market,
  its instant before their close, opened within a week after it: a Limit fills later) are « not read » and keep the
  previous pass's items; the journaled entries unreadable — every trade no kept item joins is « not read »: never
  turned « not reviewed » by a read that failed (UNKNOWN is never FLAT).
- WHAT IS KEPT: every entry looked at, `{cloid: {coin, at, long, item, looked_ms}}` (the record's `joined`, one item per
  order he placed), so an entry leaving the journal's last 64 keeps its item and a month is not read again for it. An entry
  looked at within 5 minutes of its send without a review is looked at again (its drawn line may still be on its way).
Pure but for `read_entries` and `read_lines`."""
from __future__ import annotations

import json
import time
from decimal import Decimal as D
from pathlib import Path

REVIEWED, NOT_REVIEWED, NOT_READ = "reviewed", "not reviewed", "not read"
#: THE RELAY'S STATE FILE AND ITS ENTRIES (`orders.state.FILE`, `State.journaled`), read as a file
TRADING_FILE = "trading.json"
#: A REVIEW LOOKED FOR TOO SOON: its drawn line may be appended just after the entry's send
FRESH_MS = 5 * 60_000
#: A LIMIT ENTRY FILLS AT MOST THIS LONG AFTER ITS SEND (for the trades a « not read » entry may belong to)
FILL_WITHIN_MS = 7 * 86_400_000
#: AN ENTRY'S ORDER IS IN THE UNION READ THIS LONG AFTER ITS SEND, OR IT PLACED NONE
ABSENT_AFTER_MS = 10 * 60_000
#: THE PRESS STATE IS AT MOST THIS OLD: the route writes a drawn line whenever the market's last one is older than its
#: look-back (`preorder.record.LOOKBACK_MS`, two days), so a review shown has one within it — an older line is another
#: ticket's
PRESS_WITHIN_MS = 2 * 86_400_000
FLAGS = ("red", "amber")
ALERT, NO_ALERT = "after an alert", "no alert"
#: THE SELECTION'S STEPS THAT CUT A FACT FROM THE ROWS (`preorder.select`: THREE, FAMILY, COMBINED), read again under
#: « Not shown » (AD-84)
CUT_STEPS = ("three", "family", "combined")
#: THE TICKET'S FIELDS AN ITEM KEEPS (`preorder.review.FIELDS`'s prices and side)
TICKET = ("side", "entry", "stop", "target")


# -- the reads: files only -----------------------------------------------------------------------------------------------

def read_entries(path) -> "list | None":
    """THE APP'S JOURNALED ENTRIES of the account (`State.journaled`'s union of « journal » and « opened »), each
    `{coin, at, long, cloid}` with a cloid; no file, []; unreadable, None — never « no entry »."""
    try:
        doc = json.loads(Path(path).read_text())
    except FileNotFoundError:
        return []
    except (OSError, ValueError):
        return None
    if not isinstance(doc, dict):
        return None
    got = {k: dict(v) for k, v in (doc.get("journal") or {}).items() if isinstance(v, dict)}
    for coin, r in (doc.get("opened") or {}).items():
        if isinstance(r, dict) and r.get("at") is not None:
            key = f"{coin}@{r['at']}"
            got[key] = {**got.get(key, {}), **r, "coin": coin}
    out = []
    for r in got.values():
        if r.get("cloid") and r.get("coin") and r.get("at") is not None:
            out.append({"coin": r["coin"], "at": int(r["at"]), "long": bool(r.get("long")), "cloid": r["cloid"],
                        "gtc": bool(r.get("gtc"))})
    return sorted(out, key=lambda e: e["at"])


def read_lines(folder, months, coins=None) -> list:
    """The account's drawn review lines of `months` (`YYYY-MM`), whole, in their order, only those of `coins` when named
    (a line of another market is never parsed); a line unreadable skipped."""
    marks = None if coins is None else [json.dumps({"coin": c})[1:-1].encode() for c in coins]
    out = []
    for m in sorted(months):
        path = Path(folder) / "preorder" / f"reviews-{m}.jsonl"
        try:
            raw = path.read_bytes()
        except FileNotFoundError:
            continue
        for line in raw.splitlines():
            if b'"drawn"' not in line or (marks is not None and not any(k in line for k in marks)):
                continue
            try:
                x = json.loads(line)
            except ValueError:
                continue
            if isinstance(x, dict) and x.get("kind") == "drawn" and isinstance(x.get("t_ms"), int):
                out.append(x)
    return sorted(out, key=lambda x: x["t_ms"])


def month(t_ms: int) -> str:
    return time.strftime("%Y-%m", time.gmtime(int(t_ms) // 1000))


# -- an entry's review ---------------------------------------------------------------------------------------------------

def _band(f: dict) -> "str | None":
    return (f.get("values") or {}).get("band") or f.get("colour")


def item_of(entry: dict, lines) -> "dict | None":
    """THE ITEM OF `entry`'s REVIEW, from its state at the press within the hour before it; None when no review was drawn
    for it."""
    from openinterests.preorder import record
    drawn = [x for x in lines if x.get("kind") == "drawn" and x.get("coin") == entry["coin"]]
    press = record.press_state(drawn, entry)
    if press is None or int(entry["at"]) - int(press["t_ms"]) > PRESS_WITHIN_MS:
        return None
    facts = [f for f in press.get("facts") or () if isinstance(f, dict) and f.get("id")]
    return {"cloid": entry["cloid"], "oids": [], "at": int(entry["at"]), "drawn_t_ms": int(press["t_ms"]),
            "catalogue": press.get("catalogue"), "horizon": (press.get("horizon") or {}).get("value"),
            #: THE HORIZON'S REASON (G1's set, AD-82: a reviewed opening entry's `target_near` or `target_far` decides)
            "reason": (press.get("horizon") or {}).get("reason"),
            "alert_id": press.get("alert_id"),
            #: THE FACTS THE SELECTION CUT (AD-84: « Not shown » on the closed trade): steps `three`, `family` and
            #: `combined` only, never `repeat` nor « already said »
            "dropped": [d["id"] for d in press.get("dropped") or ()
                        if isinstance(d, dict) and d.get("step") in CUT_STEPS],
            "fired": sorted({f["id"] for f in facts if f.get("fired")}),
            "colours": {f["id"]: _band(f) for f in facts if f.get("fired")},
            "shown": [r["id"] for r in press.get("shown") or () if isinstance(r, dict) and r.get("colour") in FLAGS],
            "ran": sorted({f["id"] for f in facts if f.get("applicable") and f.get("read") and not f.get("fired")}),
            #: WHAT EACH FIRED FACT READ ON THIS ORDER (the week's question, « Your last: SOL long, Feb 25, −1.0R » and
            #: the values under it, 99-pre-order-review-s5 `metric/rows.py`): its figures, its values, its row's kind
            "facts": {f["id"]: {"figures": dict(f.get("figures") or {}), "values": dict(f.get("values") or {}),
                                "left_kind": f.get("left_kind")} for f in facts if f.get("fired")},
            #: THE DRAWN LINE'S TICKET, the prices the question's lines measure from
            "ticket": {k: (press.get("ticket") or {}).get(k) for k in TICKET}}


def oids_by_cloid(rows) -> dict:
    """`{cloid: {every oid it named}}` of the kept `historicalOrders` union (a modified order: a new oid, its cloid)."""
    out: dict = {}
    for r in rows or ():
        o = (r or {}).get("order") or {}
        if o.get("cloid") and o.get("oid") is not None:
            out.setdefault(o["cloid"], set()).add(o["oid"])
    return out


def opens_or_grows(trade: dict, fill: dict) -> bool:
    """`fill` opens or grows `trade`'s position (on its side): a reversal's fill grows the trade it opens, never the
    one it closes."""
    sign = D(1) if trade["side"] == "Long" else D(-1)
    start = D(str(fill["startPosition"]))
    end = start + (D(str(fill["sz"])) if fill["side"] == "B" else -D(str(fill["sz"])))
    return max(sign * end, D(0)) > max(sign * start, D(0))


# -- the join ------------------------------------------------------------------------------------------------------------

def join(entries, kept: dict, lines_of, oids: "dict | None", now_ms: int, orders_read_ms: "int | None" = None) -> dict:
    """THE ENTRIES LOOKED AT, `kept` brought up: each entry not looked at yet (or looked at too soon, `FRESH_MS`, with no
    review) gets its item from `lines_of(months, coins)`; each item takes every oid of its cloid from `oids` (None: the
    union not read). An item whose cloid the union still lacks when it was read `ABSENT_AFTER_MS` after the entry's send
    placed no order (refused at the exchange): `absent`, joined to no trade and never « not read » again. Every entry
    looked at is kept (one item per order he placed: the row of its trade keeps its review for good). Returns the new
    `{cloid: {coin, at, long, item, looked_ms}}`."""
    out = {k: dict(v, item=dict(v["item"]) if v.get("item") else None) for k, v in (kept or {}).items()}
    new = [e for e in entries or () if e["cloid"] not in out or (
        out[e["cloid"]].get("item") is None and int(out[e["cloid"]].get("looked_ms") or 0) - e["at"] < FRESH_MS)]
    if new:
        months = {month(e["at"]) for e in new} | {month(e["at"] - PRESS_WITHIN_MS) for e in new}
        lines = lines_of(months, {e["coin"] for e in new})
        for e in new:
            out[e["cloid"]] = {"coin": e["coin"], "at": e["at"], "long": e["long"], "gtc": bool(e.get("gtc")),
                               "item": item_of(e, lines), "looked_ms": int(now_ms)}
    if oids is not None:
        for v in out.values():
            it = v.get("item")
            if it is None:
                continue
            got = set(it.get("oids") or ()) | set(oids.get(it["cloid"]) or ())
            it["oids"] = sorted(got)
            if got:
                it.pop("absent", None)
            elif orders_read_ms is not None and int(orders_read_ms) >= it["at"] + ABSENT_AFTER_MS:
                it["absent"] = True
    return out


def attach(rows: list, trades: list, joined: dict, previous: "list | None", key, *, entries_read: bool = True,
           orders_read: bool = True) -> list:
    """EACH ROW OF THE STORE WITH ITS `reviews`, `review` AND `entries` (`rows` the pass's `kept_trades`, `trades` the
    same trades with their fills, `key` the row's key of a trade). A trade any reviewed entry of unknown oids may belong
    to — no oid yet, or, the union not read this pass, oids no trade's opening fill carries (a Limit modified since:
    its new oid not read) —, or any trade no item joins while the entries were not read: « not read », the previous
    pass's items kept."""
    by_key = {key(t): t for t in trades}
    before = {r.get("k"): r for r in previous or () if isinstance(r, dict)}
    items = [v["item"] for v in joined.values() if v.get("item") is not None]
    known = [it for it in items if it.get("oids")]
    filled = {f.get("oid") for t in trades for f in t.get("fills") or () if opens_or_grows(t, f)}
    unknown = [v for v in joined.values() if v.get("item") is not None and not v["item"].get("absent")
               and (not v["item"].get("oids") or (not orders_read and not filled & set(v["item"]["oids"])))]
    out = []
    for row in rows:
        t = by_key.get(row["k"])
        mine, opening = [], set()
        if t is not None:
            opening = {f.get("oid") for f in t.get("fills") or () if opens_or_grows(t, f)}
            mine = [it for it in known if opening & set(it["oids"])]
        unread = t is not None and any(
            v["coin"] == t["coin"] and v["at"] <= t["closed_ms"] and t["opened_ms"] <= v["at"] + FILL_WITHIN_MS
            for v in unknown)
        unread = unread or (not entries_read and not mine)
        if unread:
            old = (before.get(row["k"]) or {}).get("reviews") or []
            seen = {it["cloid"] for it in mine}
            mine = mine + [it for it in old if it.get("cloid") not in seen]
        mine = sorted(mine, key=lambda it: it["at"])
        state = NOT_READ if unread else REVIEWED if mine else NOT_REVIEWED
        #: `entries`: the orders that opened or grew the trade, the app's or not (a change's effect enters only for a
        #: trade of a single entry, AD-79); None when the trade's fills are not at hand
        out.append(dict(row, reviews=mine, review=state, entries=len(opening) if t is not None else None))
    return out


def carried(rows: list, previous: "list | None") -> list:
    """THE ROWS AS THE PREVIOUS PASS JOINED THEM, before this pass's join (S1's record written first: its tiles never wait
    on the records' reads): each row its previous items and state; a new row « not read » until joined. ITS « TARGET
    UNDER A DAY'S MOVE » TOO, when the previous row had one (adversarial review of #1825: a night stopped between S1's
    write and the context's left rows without it, and the next pass, its context pending, emptied G1's set)."""
    before = {r.get("k"): r for r in previous or () if isinstance(r, dict)}
    out = []
    for r in rows:
        b = before.get(r["k"]) or {}
        out.append(dict(r, reviews=b.get("reviews") or [], review=b.get("review") or NOT_READ,
                        entries=b.get("entries"), **({"target_near": b["target_near"]} if "target_near" in b else {})))
    return out


def dimensions(row: dict) -> "dict | None":
    """THE REVIEW'S DIMENSIONS OF A TRADE ROW (PO-REQ-87), the grouping the effects read: `flags` the facts fired at any
    of its reviewed entries' press, `planned` the horizon read at its first reviewed entry, `alert` « after an alert »
    when any came from one, else « no alert »; None when the trade is not reviewed or not read."""
    if row.get("review") != REVIEWED or not row.get("reviews"):
        return None
    reviews = row["reviews"]
    return {"flags": sorted({f for it in reviews for f in it.get("fired") or ()}),
            "planned": reviews[0].get("horizon"),
            "alert": ALERT if any(it.get("alert_id") for it in reviews) else NO_ALERT}


def run(folder, trading_path, order_rows, trades: list, rows: list, previous_rows, kept: dict, now_ms: int,
        orders_read_ms: "int | None" = None) -> tuple:
    """ONE PASS'S JOIN: `(rows with their reviews, joined kept, what the pass says)`. `order_rows` the kept union, None
    when not read, `orders_read_ms` its last read; the entries unreadable: every entry kept as it was, the trades no
    kept item joins « not read »."""
    entries = read_entries(trading_path)
    joined = join(entries or [], kept, lambda months, coins: read_lines(folder, months, coins),
                  None if order_rows is None else oids_by_cloid(order_rows), now_ms,
                  None if order_rows is None else orders_read_ms)
    from openinterests.account import context
    out = attach(rows, trades, joined, previous_rows, context.key, entries_read=entries is not None,
                 orders_read=order_rows is not None)
    said = {"entries": None if entries is None else len(entries), "orders": order_rows is not None,
            "reviewed": sum(1 for r in out if r["review"] == REVIEWED),
            "not_read": sum(1 for r in out if r["review"] == NOT_READ)}
    return out, joined, said
