"""THE WEEK'S FILE AND THE MONTH'S, PER PERSON AND ACCOUNT (epic-pre-order-review PRD 4.5, PO-REQ-98, PO-REQ-109;
technical design 2.3.0, AD-81, AD-83): what the review did, as sums of the outcomes register (`coach.measure.sums`),
written by the night, read by the day's digest each Monday (the week before) and at the month's first session (the
month before), later by Portfolio: one figure, two readers.

`<root>/<network>/coach/<person>/week-<YYYY>-W<ww>.json` (ISO week, Monday 00:00 UTC to Monday) and
`month-<YYYY-MM>.json`: per account the orders reviewed and flagged (counted by press: a journaled entry with a review
drawn before it, an abandoned session at its original), « Measure » of the outcomes ended in the window, the trades
opened from an alert and closed in it; « Learned », the versions written in the window with their effect and sample;
the proposals waiting on Vincent's words (recorded, never printed as a line, PO-REQ-113); and the digest's lines, so
that it prints them as written. One R format, « −0.42R »; dollars from the trades' and replays' own nets. Pure but for
`write`."""
from __future__ import annotations

import datetime as dt
import json
import os
from decimal import Decimal as D
from pathlib import Path

V = 1
DAY_MS = 86_400_000
WEEK_MS = 7 * DAY_MS
MINUS = "\u2212"


# -- windows -----------------------------------------------------------------------------------------------------------

def _utc(t_ms: int) -> dt.datetime:
    return dt.datetime.fromtimestamp(int(t_ms) / 1000, dt.timezone.utc)


def _ms(d: dt.datetime) -> int:
    return int(d.timestamp() * 1000)


def week_before(now_ms: int) -> tuple:
    """`(name, start_ms, end_ms)` of the ISO week before the one holding `now_ms`: « 2026-W50 », Monday to Monday."""
    today = _utc(now_ms).date()
    monday = today - dt.timedelta(days=today.weekday())
    start = monday - dt.timedelta(days=7)
    year, week, _ = start.isocalendar()
    s = dt.datetime.combine(start, dt.time(), dt.timezone.utc)
    return f"{year}-W{week:02d}", _ms(s), _ms(s) + WEEK_MS


def month_before(now_ms: int) -> tuple:
    """`(name, start_ms, end_ms)` of the UTC month before the one holding `now_ms`: « 2026-11 »."""
    first = _utc(now_ms).date().replace(day=1)
    start = (first - dt.timedelta(days=1)).replace(day=1)
    return (start.strftime("%Y-%m"), _ms(dt.datetime.combine(start, dt.time(), dt.timezone.utc)),
            _ms(dt.datetime.combine(first, dt.time(), dt.timezone.utc)))


# -- the figures -------------------------------------------------------------------------------------------------------

def pressed(lines, entries, start_ms: int, end_ms: int) -> dict:
    """THE ORDERS REVIEWED AND FLAGGED, counted by press (PO-REQ-109): each journaled entry in the window with a review
    drawn before it (`preorder.record.press_state`, within `coach.join.PRESS_WITHIN_MS`), flagged when its state at the
    press showed a flag; each session abandoned, at its original's instant, flagged (a session opens on a flag)."""
    from openinterests.coach import join
    from openinterests.preorder import record
    drawn = [x for x in lines or () if x.get("kind") == record.DRAWN]
    orders = flagged = 0
    for e in entries or ():
        if not int(start_ms) <= int(e["at"]) < int(end_ms):
            continue
        press = record.press_state([x for x in drawn if x.get("coin") == e["coin"]], e)
        if press is None or int(e["at"]) - int(press["t_ms"]) > join.PRESS_WITHIN_MS:
            continue
        orders += 1
        flagged += record.flagged(press.get("shown"))
    for x in lines or ():
        if x.get("kind") == record.OUTCOME and x.get("outcome") == record.ABANDONED \
                and int(start_ms) <= int(x.get("original_t_ms") or 0) < int(end_ms):
            orders += 1
            flagged += 1
    return {"orders": orders, "flagged": flagged}


def from_alerts(rows, start_ms: int, end_ms: int) -> dict:
    """HIS TRADES OPENED FROM AN ALERT, closed in the window (the opening item's `alert_id`, AD-76): count, won, the net
    in dollars, the R summed over those with a stop known, with its count."""
    out = {"trades": 0, "won": 0, "usd": D(0), "r": D(0), "r_count": 0}
    for row in rows or ():
        its = row.get("reviews") or ()
        if not its or not its[0].get("alert_id") or not int(start_ms) <= int(row["closed_ms"]) < int(end_ms):
            continue
        out["trades"] += 1
        out["won"] += D(str(row["net"])) > 0
        out["usd"] += D(str(row["net"]))
        if row.get("r") is not None:
            out["r"] += D(str(row["r"]))
            out["r_count"] += 1
    return {k: (str(v.quantize(D("0.01"))) if isinstance(v, D) else v) for k, v in out.items()}


def versions_in(person_dir, start_ms: int, end_ms: int) -> list:
    """The person's catalogue versions written in the window (`<person>/catalogue/*.json`, `current.json` aside), by
    their instant."""
    out = []
    for p in sorted((Path(person_dir) / "catalogue").glob("*.json")):
        if p.name == "current.json":
            continue
        try:
            doc = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(doc, dict) and int(start_ms) <= int(doc.get("at_ms") or 0) < int(end_ms):
            out.append(doc)
    return sorted(out, key=lambda d: int(d["at_ms"]))


def _first(doc: dict, ranks: dict, unit: str) -> bool:
    """`unit` first of its family on its horizon by `ranks` (the most costly kept effect first, then the catalogue's
    order), as `preorder.select` orders the rows."""
    from openinterests.coach import effects as fx
    rows = {r["id"]: r for r in doc.get("rows") or ()}
    me = rows.get(fx.base(unit))
    if me is None:
        return False
    h = fx.horizon_of(unit)
    mates = [r for r in rows.values() if r.get("family") == me.get("family") and h in (r.get("horizons") or ())
             and not r.get("trace_only")]

    def key(r):
        got = ranks.get(fx.unit(r["id"], h)) if ranks else None
        return (D(str(got)) if got is not None else D(0), r.get("order") or 0)
    return bool(mates) and min(mates, key=key)["id"] == me["id"]


def learned(versions, usd_effects: "dict | None" = None) -> list:
    """« LEARNED » (PO-REQ-98): each change the window's versions made that moves what he sees — a fact now first in its
    family, a colour, a threshold, a candidate promoted —, `{kind, unit | id, title, family, said, kept, usd, n1, n0}`,
    `usd` the effect kept on the trades' nets (`usd_effects`, the night's), None when not computed."""
    from openinterests.coach import effects as fx
    out = []
    for doc in versions or ():
        rows = {r["id"]: r for r in doc.get("rows") or ()}
        before_ranks: dict = {}
        for c in doc.get("changes") or ():
            if c.get("kind") == "rank":
                before_ranks[c["unit"]] = c.get("before")
        for c in doc.get("changes") or ():
            unit = c.get("unit") or c.get("id")
            #: A CHANGE OF NO UNIT (« base », « decided »: his answer, already his words) says nothing here (review
            #: of 75271a0b: `fx.base(None)` stopped the week's file for a whole week after each decision)
            if not isinstance(unit, str):
                continue
            row = rows.get(fx.base(unit)) if c.get("kind") != "candidate" else None
            title = _title(row) if row else unit
            family = (row or {}).get("family")
            said = None
            if c["kind"] == "rank":
                old = dict(doc.get("ranks") or {}, **before_ranks)
                old = {u: v for u, v in old.items() if v is not None}
                if _first(doc, doc.get("ranks") or {}, unit) and not _first(doc, old, unit):
                    said = f"{title} now first in {family}"
            elif c["kind"] == "colour":
                said = f"{title} now {c['after']}"
            elif c["kind"] == "threshold":
                said = f"{title} from {c['before']} to {c['after']}"
            elif c["kind"] == "candidate" and c.get("after") == "promoted":
                said = f"{unit} promoted"
            if said is None:
                continue
            e = (usd_effects or {}).get(unit) or {}
            out.append({"kind": c["kind"], "unit": unit, "title": title, "family": family, "said": said,
                        #: A RANK'S CHANGE CARRIES ITS NEW EFFECT KEPT AS `after`
                        "kept": c.get("kept") if c.get("kept") is not None else c.get("after")
                        if c["kind"] == "rank" else None, "usd": e.get("kept"), "n1": c.get("n1"), "n0": c.get("n0"),
                        "version": doc.get("version")})
    return out


def _title(row: dict) -> str:
    left = (row.get("left") or {}).get("long") or row["id"]
    return row["id"] if "{" in left else left


def figures(account: str, register, lines, entries, rows, start_ms: int, end_ms: int) -> dict:
    """One account's window: its orders reviewed and flagged, « Measure » of the register, its trades from alerts."""
    from openinterests.coach import measure
    return {**pressed(lines, entries, start_ms, end_ms),
            "measure": measure.sums(register, account, start_ms, end_ms),
            "alerts": from_alerts(rows, start_ms, end_ms)}


# -- the words ---------------------------------------------------------------------------------------------------------

def money(x) -> str:
    v = D(str(x)).quantize(D("0.01"))
    return f"{MINUS}${abs(v)}" if v < 0 else f"+${v}"


def r_text(x) -> str:
    v = D(str(x)).quantize(D("0.01"))
    return f"{MINUS}{abs(v)}R" if v < 0 else f"{v}R"


def _with_r(usd, r, count) -> str:
    return money(usd) + (f" ({r_text(r)})" if count else "")


def _dropped(m: dict) -> "str | None":
    n = m["dropped"]
    if not n:
        return None
    lost, won = m["would_have_lost"], m["would_have_won"]
    if n == 1:
        how = "would have lost" if lost else "would have won" if won else "not filled"
    elif lost == n:
        how = ("both" if n == 2 else "all") + " would have lost"
    elif won == n:
        how = ("both" if n == 2 else "all") + " would have won"
    else:
        how = f"{lost} would have lost"
    return f"{n} dropped, {how}, {_with_r(m['dropped_usd'], m['dropped_r'], m['dropped_r_count'])}"


def _changed(m: dict) -> "str | None":
    parts = []
    if m["changed"]:
        parts.append(f"{m['changed']} changed, {_with_r(m['changed_usd'], m['changed_r'], m['changed_r_count'])}")
    if m["changed_then_added"]:
        parts.append(f"{m['changed_then_added']} changed then added")
    return "; ".join(parts) or None


def outcome_words(m: "dict | None") -> str:
    return "; ".join(x for x in (_dropped(m), _changed(m)) if x) if m else ""


def count(n: int, word: str) -> str:
    return f"{n} {word}{'' if n == 1 else 's'}"


def short(address: str) -> str:
    return str(address)[:6]


def _day(t_ms: int) -> str:
    d = _utc(t_ms)
    return f"{d.day} {d.strftime('%b')}"


def learned_words(x: dict) -> str:
    kept = x.get("kept")
    figure = ""
    if kept is not None:
        r = D(str(kept))
        where = "below" if r < 0 else "above"
        usd = f"{money(x['usd'])} " if x.get("usd") is not None else ""
        figure = f", {usd}({r_text(r)}) a trade {where} the others"
    sample = f", {x['n1']} trades with it, {x['n0']} without" if x.get("n1") is not None else ""
    return f"{x['said']}{figure}{sample}"


def week_lines(doc: dict) -> list:
    """THE MONDAY LINES (PRD 4.5, « The weekly line », the validated digest): per account, its orders and flags, what was
    dropped and changed, its trades from alerts, then what the loop learned."""
    out = []
    first, last = doc["start_ms"], doc["end_ms"] - DAY_MS
    for address, f in sorted(doc["accounts"].items()):
        #: A WEEK ACROSS TWO MONTHS NAMES BOTH (« 28 Dec to 3 Jan », review of b1193d08)
        since = _utc(first).day if _utc(first).month == _utc(last).month else _day(first)
        head = f"Review, {since} to {_day(last)}, {short(address)}:"
        m = (f.get("measure") or {}).get("all")
        said = outcome_words(m)
        out += [head, f"  {count(f['orders'], 'order')}, {f['flagged']} flagged" + (f": {said}" if said else "")]
        a = f.get("alerts") or {}
        if a.get("trades"):
            out.append(f"  From alerts: {count(a['trades'], 'trade')}, "
                       f"{_with_r(a['usd'], a['r'], a['r_count'])}")
    for x in doc.get("learned") or ():
        out.append(f"  Learned: {learned_words(x)}")
    #: LAST, SPOTTING'S AGREEMENT (S4, AD-90): market-level, said when the week had an alert
    sp = doc.get("spotting")
    if sp and sp.get("events"):
        from openinterests.coach import agreement
        out.append(agreement.line(sp))
    return out


def month_lines(doc: dict, titles: "dict | None" = None) -> list:
    """THE MONTH-END LINES (PO-REQ-109): per account the review's total, then one line per fact shown on a dropped or
    changed order, most dropped first, then the alerts followed."""
    out = []
    name = _utc(doc["start_ms"]).strftime("%B")
    for address, f in sorted(doc["accounts"].items()):
        ms = f.get("measure") or {}
        m = ms.get("all")
        total = f"{count(f['orders'], 'order')}, {f['flagged']} flagged"
        if m:
            word = "avoided" if D(m["net_usd"]) >= 0 else "missed"
            in_r = m["dropped_r_count"] + m["changed_r_count"]
            total += f", {word} {_with_r(m['net_usd'], m['net_r'], in_r)}"
        out.append(f"  {short(address)} review, {name}: {total}")
        facts = sorted((k for k in ms if k != "all"), key=lambda k: (-ms[k]["dropped"], -ms[k]["outcomes"], k))
        for k in facts:
            out.append(f"    {(titles or {}).get(k, k)}: {outcome_words(ms[k])}")
        a = f.get("alerts") or {}
        if a.get("trades"):
            out.append(f"  {short(address)} from alerts, {name}: {count(a['trades'], 'trade')}, "
                       f"{a['won']} won, {_with_r(a['usd'], a['r'], a['r_count'])}")
    return out


# -- the files ---------------------------------------------------------------------------------------------------------

def write(person_dir, name: str, doc: dict) -> Path:
    """`<person>/<name>.json` replaced in one step."""
    path = Path(person_dir) / f"{name}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(f".{path.name}.{os.getpid()}")
    part.write_text(json.dumps(doc, sort_keys=True, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    part.replace(path)
    return path
