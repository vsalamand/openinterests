"""THE OUTCOMES REGISTER, BY ACCOUNT AND SESSION (epic-pre-order-review, technical design 2.3.0, AD-83; PRD 4.5
PO-REQ-64, PO-REQ-65, PO-REQ-109): each review session dropped or changed after a flag, written once, when its outcome
ends, in the month it ends.

- THE FILE: `<root>/<network>/coach/<person>/outcomes-<YYYY-MM>.jsonl`, the month of each outcome's end, one line per
  session and account: `{v, session, account, coin, outcome: abandoned|changed, original_t_ms, end_ms, shown: [fact ids
  shown on the original], one_r | null, replayed: {exit: stop|target|time|unfilled, net, r | null}, real_net (changed),
  effect: {usd, r | null} | « changed then added »}`. The effect is what the flag gave him: an abandoned original's
  replayed net with its sign turned (a loser avoided is positive), a changed one's real trade net less the original's.
- DATED AT ITS END: an abandoned original at its replayed exit (unfilled: 24 hours after its instant, result zero), a
  changed one at its trade's close.
- RUNNING: the sessions of the review records (60 days read) not in the register whose original can still run (22 days
  at most: a Limit's 24 hours, then a swing target's 21 days) or whose changed trade is not closed yet; each is replayed
  again each night until it ends. Candles or funding unread: it stays running, never ended by a guess.
- NEVER TWICE: a line whose session and account the register already holds is never written again.

The reads are files; `append` the only write. Pure but for them."""
from __future__ import annotations

import json
import time
from decimal import Decimal as D
from pathlib import Path

V = 1
DAY_MS = 86_400_000
#: THE REVIEW RECORDS READ EACH NIGHT
READ_MS = 60 * DAY_MS
#: AN ORIGINAL RUNS AT MOST THIS LONG: a Limit's 24 hours to fill, a swing target's 21 days (`coach.replay`)
RUN_MS = 22 * DAY_MS
#: AND IS REPLAYED THIS LONG AFTER: an exit at its 22nd day is written by a night after it, a week of nights failed or
#: unread included (review of b1193d08: replayed only until 22 days, an exit near them was never written)
REPLAY_MS = RUN_MS + 7 * DAY_MS
ABANDONED, CHANGED = "abandoned", "changed"
UNFILLED = "unfilled"
CHANGED_THEN_ADDED = "changed then added"
KINDS = ("drawn", "held", "outcome")


def month(t_ms: int) -> str:
    return time.strftime("%Y-%m", time.gmtime(int(t_ms) // 1000))


def months(start_ms: int, end_ms: int) -> list:
    """The UTC months from `start_ms`'s to `end_ms`'s, `YYYY-MM`, in order."""
    out, t = [], int(start_ms)
    while True:
        m = month(t)
        if m not in out:
            out.append(m)
        if t >= end_ms:
            return out
        t = min(t + 27 * DAY_MS, int(end_ms))


def path_of(person_dir, end_ms: int) -> Path:
    return Path(person_dir) / f"outcomes-{month(end_ms)}.jsonl"


# -- the reads ---------------------------------------------------------------------------------------------------------

def review_lines(folder, since_ms: int, now_ms: int) -> list:
    """THE ACCOUNT'S REVIEW LINES WHOLE (`preorder/reviews-<YYYY-MM>.jsonl`: drawn, held and outcome, with the drawn
    lines' horizon and facts, which `preorder.record.Tail` leaves out), from `since_ms` to `now_ms`, in their order; a
    line unreadable skipped."""
    out = []
    for m in months(since_ms, now_ms):
        try:
            raw = (Path(folder) / "preorder" / f"reviews-{m}.jsonl").read_bytes()
        except FileNotFoundError:
            continue
        for line in raw.splitlines():
            try:
                x = json.loads(line)
            except ValueError:
                continue
            if isinstance(x, dict) and x.get("kind") in KINDS and isinstance(x.get("t_ms"), int) \
                    and int(since_ms) <= x["t_ms"] <= int(now_ms):
                out.append(x)
    return sorted(out, key=lambda x: x["t_ms"])


def register(person_dir, start_ms: int, end_ms: int) -> list:
    """THE REGISTER'S LINES of the months from `start_ms` to `end_ms` (every account of the person), in their order of
    writing; a line unreadable skipped."""
    out = []
    for m in months(start_ms, end_ms):
        out += _register_file(Path(person_dir) / f"outcomes-{m}.jsonl")
    return out


def _register_file(path: Path) -> list:
    try:
        raw = path.read_bytes()
    except FileNotFoundError:
        return []
    out = []
    for line in raw.splitlines():
        try:
            x = json.loads(line)
        except ValueError:
            continue
        if isinstance(x, dict) and x.get("session") and x.get("account") and isinstance(x.get("end_ms"), int):
            out.append(x)
    return out


def register_all(person_dir) -> list:
    """Every month of the register, oldest first (the effects read all of it)."""
    return [x for p in sorted(Path(person_dir).glob("outcomes-*.jsonl")) for x in _register_file(p)]


def keys(lines) -> set:
    return {(x["session"], str(x["account"]).lower()) for x in lines or ()}


def effect_replays(register_lines, account: str, *, usd: bool = False) -> list:
    """THE REPLAYED ORIGINALS THE EFFECTS COUNT (`coach.effects.samples`' `replays`, as `coach.measure.effect_samples`
    gives them): the account's ended outcomes, abandoned or changed in a trade of a single entry, each with its replayed
    R (`usd`: its replayed net, for the effects in dollars), its facts shown, their bands, its horizon, its instant."""
    out = []
    for x in register_lines or ():
        if str(x.get("account")).lower() != str(account).lower() or x.get("effect") == CHANGED_THEN_ADDED:
            continue
        value = (x.get("replayed") or {}).get("net" if usd else "r")
        if value is None:
            continue
        out.append({"horizon": x.get("horizon"), "shown": list(x.get("shown") or ()),
                    "colours": dict(x.get("colours") or {}), "r": value, "t_ms": x["original_t_ms"]})
    return out


# -- running and ended -------------------------------------------------------------------------------------------------

def running(lines, register_lines, account: str, now_ms: int) -> list:
    """THE SESSIONS WHOSE OUTCOME CAN STILL MOVE (`coach.measure.ended`'s, abandoned or changed): not in the register for
    this account; an abandoned original within `REPLAY_MS` of its instant, a changed one while its review lines are read
    (its trade may still be open)."""
    from openinterests.coach import measure
    done = keys(register_lines)
    out = []
    for s in measure.ended(lines):
        if s["outcome"] not in (ABANDONED, CHANGED) or (s["session"], str(account).lower()) in done:
            continue
        if s["outcome"] == ABANDONED and int(now_ms) - int(s["original"]["t_ms"]) > REPLAY_MS:
            continue
        out.append(s)
    return out


def _s(x, q: str = "0.01") -> "str | None":
    return None if x is None else str(D(str(x)).quantize(D(q)))


def ended(s: dict, account: str, rows) -> "dict | None":
    """THE REGISTER'S LINE OF A SESSION WHOSE OUTCOME ENDED (`s` one of `coach.measure.replayed`'s: the session, its
    replay and its original's 1R), or None while it runs: a replay open, its candles or its funding unread, a changed
    one's trade not closed."""
    from openinterests.coach import measure, replay as rp
    part = measure.outcome_of(s, rows)
    kind = part["kind"]
    if kind not in (ABANDONED, CHANGED, "changed_then_added"):
        return None
    got = s.get("replay") or {}
    original = s.get("original") or {}
    t0 = int(original["t_ms"])
    if got.get("status") == rp.NOT_FILLED:
        replayed = {"exit": UNFILLED, "net": "0.00", "r": None if s.get("one_r") is None else "0.00"}
        replay_end = t0 + rp.LIMIT_WITHIN_MS
    else:
        replayed = {"exit": got.get("reason"), "net": _s(got.get("usd")), "r": _s(got.get("r"))}
        replay_end = int(got["exit_ms"])
    facts = [f for f in original.get("facts") or () if isinstance(f, dict) and f.get("fired")]
    #: ITS HORIZON AND ITS FACTS' BANDS, beside the design's fields: the effects read the register (`effect_replays`)
    line = {"v": V, "session": s["session"], "account": str(account).lower(), "coin": original.get("coin"),
            "outcome": s["outcome"], "original_t_ms": t0, "shown": measure.shown_of(original),
            "horizon": (original.get("horizon") or {}).get("value"),
            "colours": {f["id"]: (f.get("values") or {}).get("band") or f.get("colour") for f in facts},
            "one_r": _s(s.get("one_r")), "replayed": replayed}
    if kind == ABANDONED:
        return dict(line, end_ms=replay_end, real_net=None,
                    effect={"usd": _s(-D(replayed["net"])), "r": None if replayed["r"] is None
                            else _s(-D(replayed["r"]))})
    row = measure._row_of(rows, (s.get("entry") or {}).get("cloid"))
    end = dict(line, end_ms=int(row["closed_ms"]), real_net=_s(row["net"]))
    if kind == "changed_then_added":
        return dict(end, effect=CHANGED_THEN_ADDED)
    return dict(end, effect={"usd": _s(part["usd"]), "r": _s(part["r"])})


def append(person_dir, lines, written: set) -> list:
    """THE LINES NOT IN THE REGISTER YET, appended each to its month's file (under `spotting.store.append`'s lock);
    `written` the register's keys, completed. Returns those written."""
    from openinterests.spotting import store
    out = []
    for x in lines or ():
        key = (x["session"], x["account"])
        if key in written:
            continue
        store.append(path_of(person_dir, x["end_ms"]), x)
        written.add(key)
        out.append(x)
    return out
