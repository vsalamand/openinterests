"""THE TRADES FROM ALERTS AND THE MONTHLY SPOTTING REPORT (epic spotting, S5: SP-REQ-55 to SP-REQ-59; OKR-1), written
inside the history insights' complete pass (`account.insights.run`), once it has joined each trade's reviews.

- A TRADE FROM AN ALERT (`mark`): the alert whose id its opening entry carries (`reviews[0].alert_id`, the rule of
  `coach.week.from_alerts` and `your_trades.from_alerts`), whatever the time between; only with no id, the latest alert
  SENT on its coin within the 2 hours before it opened (AD-18). A trade whose reviews are « not read » carries an unknown
  id, never none: the window waits for the next pass. One `traded` line a trade (AD-8), by its coin and opening.
- THE REPORT, `<account>/spotting/report-<YYYY-MM>.json` (C7): one file per UTC month ended since the account's first
  alert, every one recomputed at each complete pass and rewritten when a figure changed (INV-4). An alert is in the month
  it was sent, a trade's R in the month of its close, the trades per day in the month of their opening. Each figure has
  its sample; a share or a mean over nothing is None, never 0.
- A HISTORY CUT at Hyperliquid's 10,000 fills after a month's start: that month's report is kept as it is, or written
  with its alerts and no trade figure; the 30 days before the first alert the same way.
- THE SCAN'S MESSAGES (`spotting.ring`, kind « trending ») are no alert of the watchlist: in no figure above, neither the
  first alert nor a trade's; their own count, sent and opened, in the months of the reports the alerts give.
No request: the account's log, its events and the pass's trades."""
from __future__ import annotations

import json
from decimal import Decimal as D
from pathlib import Path

from openinterests.account import month_ends
from openinterests.coach.join import NOT_READ
from openinterests.spotting import store
from openinterests.spotting.detect import TRENDING
from openinterests.spotting.send import OPENED, SENT, TRADED

HOUR, DAY = 3_600_000, 86_400_000
#: AD-18: THE WINDOW OF A TRADE WITHOUT AN ALERT ID; SP-REQ-56: AN ALERT OPENED IN TIME; SP-REQ-59: A SHORT TRADE, THE
#: REFERENCE BEFORE THE FIRST ALERT, in whole UTC days
WINDOW_MS, OPENED_MS, SHORT_MS, BEFORE_DAYS = 2 * HOUR, HOUR, HOUR, 30
AGREEING, NOT_AGREEING = "agreeing", "not_agreeing"


def alert_id(row: dict) -> "str | None":
    """The alert the trade's opening entry came from: its first review's, never a later entry's."""
    its = row.get("reviews") or ()
    return (its[0].get("alert_id") or None) if its and isinstance(its[0], dict) else None


def _key(row: dict) -> tuple:
    return row["coin"], int(row["opened_ms"])


def marks(lines: list) -> dict:
    """`{(coin, opening): its traded line}`."""
    return {(x["coin"], int(x["position_open_ms"])): x for x in lines
            if x.get("fate") == TRADED and x.get("position_open_ms") is not None}


def mark(root, account_dir, trades: list, *, now_ms: int) -> int:
    """EACH CLOSED TRADE FROM AN ALERT, LOGGED ONCE: how many this pass marked. An id that names no event kept is logged
    with its trade's coin, its kind and agreement None: counted as Portfolio counts it, in no group."""
    if not any(alert_id(t) for t in trades) and not any(x.get("fate") == SENT for x in _of_alerts(account_dir)):
        return 0
    n = 0
    with store.marking(account_dir):
        lines = _of_alerts(account_dir)
        done, sent = set(marks(lines)), [x for x in lines if x.get("fate") == SENT]
        by_id = {x["event_id"]: x for x in sent}
        for t in trades:
            opened, its = int(t["opened_ms"]), alert_id(t)
            if _key(t) in done:
                continue
            if its is not None:
                said = by_id.get(its) or _event(root, its, opened)
            elif t.get("review") == NOT_READ:
                continue
            else:
                near = [x for x in sent if x["coin"] == t["coin"] and 0 <= opened - x["t_ms"] <= WINDOW_MS]
                if not near:
                    continue
                said = near[-1]
                its = said["event_id"]
            store.log(account_dir, {"t_ms": now_ms, "event_id": its, "fate": TRADED, "reason": None, "coin": t["coin"],
                                    "kind": said.get("kind"), "agrees": said.get("agrees"), "msg_id": None,
                                    "position_open_ms": opened})
            done.add(_key(t))
            n += 1
    return n


def _of_alerts(account_dir) -> list:
    """The account's log without the scan's messages."""
    return [x for x in store.log_lines(account_dir) if x.get("kind") != TRENDING]


def _event(root, event_id: str, near_ms: int) -> dict:
    e = store.event(root, event_id, near_ms)
    return {} if e is None else {"kind": e["kind"], "agrees": bool((e.get("spot") or {}).get("agrees"))}


# -- the figures -------------------------------------------------------------------------------------------------------

def _share(n: int, of: int) -> "dict | None":
    return {"n": n, "of": of, "pct": str((D(100) * n / of).quantize(D("0.1")))} if of else None


def _alerts(sent: list, opened: dict, traded: set, since: "int | None") -> dict:
    """SP-REQ-56: the alerts sent; the share opened within the hour, of those sent once an opening could be logged; the
    share traded. An alert with its own `opened` line counts too: the first one ever opened was sent before that line,
    which is the first instant an opening is known to be logged (review of d39e15ca)."""
    seen = [x for x in sent if since is not None and (x["t_ms"] >= since or x["event_id"] in opened)]
    in_time = sum(1 for x in seen if x["event_id"] in opened and 0 <= opened[x["event_id"]] - x["t_ms"] <= OPENED_MS)
    return {"sent": len(sent), "opened": _share(in_time, len(seen)),
            "traded": _share(sum(1 for x in sent if x["event_id"] in traded), len(sent))}


def _messages(lines: list, start: int, end: int) -> dict:
    """THE SCAN'S MESSAGES OF [start, end): `{trending: {sent, opened}}`, opened within the hour, by any of its links; {}
    when none was sent, so that the months before them read as they were written."""
    mine = [x for x in lines if x.get("kind") == TRENDING]
    sent = {x["event_id"]: x["t_ms"] for x in mine if x.get("fate") == SENT and start <= x["t_ms"] < end}
    seen = {x["event_id"] for x in mine if x.get("fate") == OPENED and x["event_id"] in sent
            and 0 <= x["t_ms"] - sent[x["event_id"]] <= OPENED_MS}
    return {TRENDING: {"sent": len(sent), "opened": _share(len(seen), len(sent))}} if sent else {}


def _mean_r(trades: list) -> dict:
    """SP-REQ-57: the trades, and the mean R of those whose R the record keeps, with their number."""
    known = [D(t["r"]) for t in trades if t.get("r") is not None]
    return {"trades": len(trades), "r_trades": len(known),
            "mean_r": str((sum(known, D(0)) / len(known)).quantize(D("0.01"))) if known else None}


def _pace(trades: list, start: int, end: int) -> dict:
    """SP-REQ-59: the trades opened in [start, end) per day, and the share held under 1 hour."""
    mine = [t for t in trades if start <= int(t["opened_ms"]) < end]
    return {"from_ms": start, "to_ms": end, "trades": len(mine),
            "per_day": str((D(len(mine)) * DAY / (end - start)).quantize(D("0.01"))),
            "under_1h": _share(sum(1 for t in mine if int(t["closed_ms"]) - int(t["opened_ms"]) < SHORT_MS), len(mine))}


def figures(lines: list, trades: "list | None", start: int, end: int, since: "int | None") -> dict:
    """ONE MONTH'S FIGURES, [start, end), from the account's log and its closed trades (None: the history cut, no trade
    figure)."""
    sent = list({x["event_id"]: x for x in lines if x.get("fate") == SENT and start <= x["t_ms"] < end}.values())
    opened: dict = {}
    for x in lines:
        if x.get("fate") == OPENED:
            opened.setdefault(x["event_id"], x["t_ms"])
    marked = marks(lines)
    traded = {x["event_id"] for x in marked.values()}
    closed = [t for t in trades or () if start <= int(t["closed_ms"]) < end]
    ours = [t for t in closed if _key(t) in marked]
    rest = [t for t in closed if _key(t) not in marked]

    def groups(field, name) -> dict:
        of = {_key(t): marked[_key(t)].get(field) for t in ours}
        values = {x.get(field) for x in sent} | set(of.values())
        return {name(v): {**_alerts([x for x in sent if x.get(field) == v], opened, traded, since),
                          "trades": None if trades is None else _mean_r([t for t in ours if of[_key(t)] == v])}
                for v in sorted(v for v in values if v is not None)}
    return {"alerts": _alerts(sent, opened, traded, since),
            "from_alerts": None if trades is None else dict(_mean_r(ours), by_id=sum(1 for t in ours if alert_id(t))),
            #: A TRADE WHOSE REVIEWS ARE NOT READ IS IN NEITHER GROUP: whether it came from an alert is unknown
            "others": None if trades is None else _mean_r([t for t in rest if t.get("review") != NOT_READ]),
            "not_read": sum(1 for t in rest if t.get("review") == NOT_READ),
            "by_event": groups("kind", str),
            "by_spot": groups("agrees", lambda v: AGREEING if v else NOT_AGREEING),
            "month_pace": None if trades is None else _pace(trades, start, end)}


# -- the files ---------------------------------------------------------------------------------------------------------

def path(account_dir, month: str) -> Path:
    return Path(account_dir) / store.DIR / f"report-{month}.json"


def load(account_dir, month: str) -> "dict | None":
    try:
        got = json.loads(path(account_dir, month).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return got if isinstance(got, dict) else None


def update(root, account_dir, trades: list, *, complete_from_ms: "int | None", now_ms: int) -> dict:
    """ONE COMPLETE PASS: its trades marked, then each ended month's report since the first alert sent, written when its
    figures changed. `trades`: the record's rows (`insights.kept_trades`), their reviews joined. What the pass says."""
    said = {"marked": mark(root, account_dir, trades, now_ms=now_ms), "written": 0}
    lines = _of_alerts(account_dir)
    since = store.opened_since(root, min((x["t_ms"] for x in lines if x.get("fate") == OPENED), default=None))
    first = min((x["t_ms"] for x in lines if x.get("fate") == SENT), default=None)
    if first is None:
        return said
    until = first // DAY * DAY
    start_before = until - BEFORE_DAYS * DAY

    def cut(start: int) -> bool:
        return complete_from_ms is not None and int(complete_from_ms) > start
    for month, end in month_ends.ends(first, now_ms):
        start, old = month_ends.month_start(end - 1), load(account_dir, month)
        if cut(start) and (old or {}).get("from_alerts") is not None:
            continue
        got = {"month": month, "end_ms": end, "first_alert_ms": first,
               **figures(lines, None if cut(start) else trades, start, end, since),
               **_messages(store.log_lines(account_dir), start, end),
               "before": (old or {}).get("before") if cut(start_before) else _pace(trades, start_before, until)}
        if old is None or {k: v for k, v in old.items() if k != "computed_at_ms"} != got:
            store.replace(account_dir, path(account_dir, month).name, dict(got, computed_at_ms=now_ms))
            said["written"] += 1
    return said
