"""THE MONTHLY VALUE MEASURE (epic value measure, S1: VM-REQ-01 to VM-REQ-18, VM-REQ-20 to VM-REQ-22, VM-REQ-41 to
VM-REQ-51, VM-REQ-53; OKR-1; technical design AD-22 to AD-26, AD-29) — every month end of an account, computed inside
the history insights' complete pass from that pass's own trades, recorded in the account's folder.

- A MONTH END is 00:00 UTC on a month's first day; it closes the month before, keyed `YYYY-MM` (VM-REQ-01). A trade is
  in a month end's windows when it closed before it. The month ends run from the first one after the account's first
  closed trade (VM-REQ-11) to the last one passed.
- THE WINDOWS are the history insights' own selection (`insights.window`, C1; VM-REQ-48): the dollar and R results are
  `insights.last_30` on the trades closed before the month end, as its record keeps them (VM-REQ-02 to VM-REQ-04); the
  R, the stop status and the net are the pass's, never recomputed (VM-INV-1).
- THE UNCERTAINTY from 10 R trades (VM-REQ-12 to VM-REQ-14): the standard error of the sum, the sample standard
  deviation (n − 1) times √n, and the SQN, mean ÷ standard deviation × √n; Decimal, to 0.01 half-even.
- THE BAND over 30 R trades (VM-REQ-15): below Passable under 0 R, Passable from 0, Good from +5, Excellent from +10.
  BAND HELD (VM-REQ-16 to VM-REQ-18, VM-REQ-50): on `insights.window(…, 100)`'s *stop known* trades, from 50, the
  highest of Good and Excellent, at or under the month end's band, whose R ÷ 30 the mean R reaches; its strict variant
  beside it, the mean minus the mean's own error (VM-REQ-53), deciding nothing.
- A PROFILE TURNED LOSING (VM-REQ-20 to VM-REQ-22, VM-REQ-51; AD-25): `profiles.report` on the pass's rows closed before
  the month end, every row of What costs (before any cut) of 10 trades or more whose trades closed before the previous
  month end sum above zero dollars, with its sample (INV-5). Computed again only when its inputs' fingerprint changed
  (AD-26); while the context holds the profiles back, `pending`, or the former flags of the same logic and figures.
- THE RECORD, `month-ends.json` in the account's folder (AD-22; VM-REQ-41, VM-REQ-45): one `current` result a month
  and its `superseded` list. Every computable month end is recomputed at each complete pass under the current logic
  (AD-24; VM-REQ-06, VM-REQ-07): a result of another logic is superseded with the cause `logic`, a different figure
  under the same logic with `data`, dated (VM-REQ-08). Nothing is deleted. The history cut at Hyperliquid's 10,000
  fills: a month end whose windows do not each hold 30 trades keeps its last result, or has none (VM-REQ-09,
  VM-REQ-49).
No request (VM-REQ-46): the pass's trades and the profiles' rows only. Its one effect is that file, in the folder of the
account named (`account_files.account`), as the history insights' own record."""
from __future__ import annotations

import hashlib
import json
import time
from datetime import datetime, timezone
from decimal import Decimal as D
from pathlib import Path

from openinterests.account import history as AH, profiles

FILE = "month-ends.json"
#: THE WINDOWS (OKR-1), THE HELD SAMPLE AND ITS FLOOR, THE UNCERTAINTY'S AND THE FLAGS' FLOORS
SIZE, HELD, HELD_FROM, ERROR_FROM, FLAG_FROM = 30, 100, 50, 10, 10
BELOW, PASSABLE, GOOD, EXCELLENT = "below_passable", "passable", "good", "excellent"
#: OKR-1'S THRESHOLDS OVER 30 TRADES (Vincent, 2026-12-16: « OK pour les seuils »), lowest first
BANDS = ((PASSABLE, D(0)), (GOOD, D(5)), (EXCELLENT, D(10)))
ORDER = (BELOW, PASSABLE, GOOD, EXCELLENT)
COMPLETE, PENDING = "complete", "pending"
LOGIC, DATA = "logic", "data"
HUNDREDTHS, TEN_THOUSANDTHS, CENTS = D("0.01"), D("0.0001"), D("0.01")
#: WHAT A RESULT HOLDS THAT IS NOT ONE OF ITS FIGURES
_NOT_FIGURES = ("logic", "computed_at_ms", "inputs", "flags", "flags_status")


# -- the month ends -------------------------------------------------------------------------------------------------

def _utc(ms: int) -> datetime:
    return datetime.fromtimestamp(int(ms) / 1000, timezone.utc)


def _ms(d: datetime) -> int:
    return int(d.timestamp() * 1000)


def month_start(ms: int) -> int:
    """00:00 UTC on the first day of the month holding `ms`: the latest month end at or before it."""
    d = _utc(ms)
    return _ms(datetime(d.year, d.month, 1, tzinfo=timezone.utc))


def next_end(ms: int) -> int:
    """The first month end after `ms` (VM-REQ-01)."""
    d = _utc(month_start(ms))
    return _ms(datetime(d.year + (d.month == 12), d.month % 12 + 1, 1, tzinfo=timezone.utc))


def key(end_ms: int) -> str:
    """The month a month end closes, `YYYY-MM`."""
    return _utc(int(end_ms) - 1).strftime("%Y-%m")


def ends(first_close_ms: "int | None", now_ms: int) -> list:
    """`[(key, end_ms)]`, oldest first: every month end after the first close up to `now_ms` (VM-REQ-11)."""
    out = []
    if first_close_ms is None:
        return out
    end = next_end(first_close_ms)
    while end <= now_ms:
        out.append((key(end), end))
        end = next_end(end)
    return out


# -- the logic that made a result (AD-25: the code's digests, so that no rule changes without its results) -----------

def _digest(path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()[:12]


#: THE DIGESTS OF THE CODE IN MEMORY, read once at import (correctness review of 13d7f1da): Mainnet's units run from the
#: `current` link, switched to the new release before the old process restarts — read at each pass, a pass of the old
#: code in that window would stamp the new files' digests, and its flags be reused under the new logic. `insights`
#: imports this module, and `profiles` through `context`, at its own import: the three are the process's.
_CODE = {"profiles": _digest(profiles.__file__), "month_ends": _digest(__file__)}


def logic() -> dict:
    from openinterests.account import insights
    return {"insights": insights.VERSION, **_CODE}


# -- the figures ----------------------------------------------------------------------------------------------------

def _q(x: D, step: D = HUNDREDTHS) -> str:
    return str(x.quantize(step))


def _sd(xs: list) -> D:
    """The sample standard deviation (n − 1)."""
    n = len(xs)
    mean = sum(xs, D(0)) / n
    return (sum(((x - mean) ** 2 for x in xs), D(0)) / (n - 1)).sqrt()


def band(r: D, trades: int) -> "str | None":
    """OKR-1's band of an R result over 30 trades (VM-REQ-15); None under 30."""
    if trades < SIZE:
        return None
    got = BELOW
    for name, floor in BANDS:
        if r >= floor:
            got = name
    return got


def _held_band(mean: D, month: "str | None") -> "str | None":
    """The highest of Good and Excellent at or under the month end's band whose R ÷ 30 `mean` reaches (VM-REQ-17,
    VM-REQ-50)."""
    if month is None:
        return None
    got = None
    for name, floor in BANDS[1:]:
        if ORDER.index(month) >= ORDER.index(name) and mean >= floor / SIZE:
            got = name
    return got


def held(before: list, month: "str | None", cut: bool) -> "dict | None":
    """BAND HELD (VM-REQ-16 to VM-REQ-18, VM-REQ-50, VM-REQ-53): the last 100 trades with *stop known* closed before the
    month end (`insights.window`), from 50; the history cut, None unless it holds 100 (older trades unknown)."""
    from openinterests.account import insights
    _recent, known = insights.window(before, HELD)
    n = len(known)
    if cut and n < HELD:
        return None
    if n < HELD_FROM:
        return {"trades": n, "mean_r": None, "mean_se": None, "band": None, "strict": None}
    rs = [t["r"] for t in known]
    mean = sum(rs, D(0)) / n
    error = _sd(rs) / D(n).sqrt()
    return {"trades": n, "mean_r": _q(mean, TEN_THOUSANDTHS), "mean_se": _q(error, TEN_THOUSANDTHS),
            "band": _held_band(mean, month), "strict": _held_band(mean - error, month)}


def figures(before: list, cut: bool) -> "dict | None":
    """A MONTH END'S FIGURES from the trades closed before it, or None when it is not computable — the history cut and a
    window short of its 30 trades (VM-REQ-09)."""
    from openinterests.account import insights
    recent, known = insights.window(before, SIZE)
    if cut and (len(recent) < SIZE or len(known) < SIZE):
        return None
    l30 = insights.last_30(before)
    n = len(known)
    rs = [t["r"] for t in known]
    se = sqn = None
    if n >= ERROR_FROM:
        sd = _sd(rs)
        se = _q(sd * D(n).sqrt())
        sqn = _q(sum(rs, D(0)) / n / sd * D(n).sqrt()) if sd else None
    stops = insights.counts(recent)
    month = band(l30["r"], n)
    return {
        "dollars": {"dollars": _q(l30["dollars"], CENTS), "trades": l30["trades"], "from_ms": l30["from_ms"],
                    "to_ms": l30["to_ms"], "funding_shared": l30["funding_shared"]},
        "r": {"r": _q(l30["r"]), "trades": n, "from_ms": l30["r_from_ms"], "to_ms": l30["r_to_ms"],
              "funding_shared": sum(1 for t in known if t.get("funding_shared")),
              "funding_r_bound": _q(sum((t.get("funding_r_bound") or D(0) for t in known), D(0)), TEN_THOUSANDTHS)},
        "stops": stops, "se": se, "sqn": sqn,
        #: C2: R SHOWN while over half of the dollar window has *stop known* and the R window holds 10 trades
        "shows_r": stops[insights.STOP_KNOWN] * 2 > len(recent) and n >= ERROR_FROM,
        "band": month, "held": held(before, month, cut), "rows": {}}


def fingerprint(rows: list, lg: dict) -> str:
    """THE FLAGS' INPUTS (AD-25, AD-26): the rows closed before the month end and the logic."""
    said = [[r["key"], r["values"], str(r["net"]), int(r["closed_ms"]), None if r.get("r") is None else str(r["r"])]
            for r in sorted(rows, key=lambda r: (r["closed_ms"], r["key"]))]
    return hashlib.sha256(json.dumps([said, lg], sort_keys=True, default=str).encode()).hexdigest()


def flags(rows: list, previous_end: int) -> list:
    """THE PROFILES TURNED LOSING (VM-REQ-20 to VM-REQ-22, VM-REQ-51): `profiles.report` on `rows` (the trades closed
    before the month end), each What costs row — after de-duplication, before any cut — of 10 trades or more whose
    trades closed before `previous_end` sum above zero, with its sample (INV-5)."""
    rep = profiles.report(rows, r_read=True)
    by = {r["key"]: r for r in rows}
    out = []
    for p in rep["costs"]:
        if p["n"] < FLAG_FROM:
            continue
        before = sum((by[k]["net"] for k in p["trades"] if by[k]["closed_ms"] < previous_end), D(0))
        if before > 0:
            out.append({"key": p["key"], "name": p["name"], "n": p["n"], "won": p["won"], "mark": p["mark"],
                        "dollars": _q(p["dollars"], CENTS), "dollars_before": _q(before, CENTS),
                        "trades": p["trades"]})
    return out


def _figures_of(res: dict) -> dict:
    return {k: v for k, v in res.items() if k not in _NOT_FIGURES}


# -- the record -----------------------------------------------------------------------------------------------------

def path(root, net: str) -> Path:
    """The record of the account named (`account_files.account`), beside its history insights."""
    return AH.folder(root, net) / FILE


def load(root, net: str) -> dict:
    got = AH._load(path(root, net), {})
    return got if isinstance(got, dict) else {}


class Unreadable(OSError):
    """The record exists but cannot be read as one: never taken for an empty record, never overwritten (AD-22)."""


def _kept(root, net: str) -> dict:
    """THE RECORD TO UPDATE: none yet, {}; present but unreadable, not a record, or its months not a mapping, raised —
    a pass that took it for empty would write over every former and every month end no longer computable."""
    p = path(root, net)
    try:
        text = p.read_text()
    except FileNotFoundError:
        return {}
    except OSError as exc:
        raise Unreadable(f"{FILE} unreadable: {type(exc).__name__}: {exc}") from exc
    try:
        got = json.loads(text)
    except ValueError as exc:
        raise Unreadable(f"{FILE} not JSON: {exc}") from exc
    if not isinstance(got, dict) or not isinstance(got.get("months", {}), dict):
        raise Unreadable(f"{FILE} not a month-end record")
    return got


def update(root, net: str, trades: list, *, rows: "list | None", complete_from_ms, now_ms: int,
           clock=time.perf_counter) -> dict:
    """ONE COMPLETE PASS'S MONTH ENDS (C2), from its `trades` (net, stop status, R, closes, funding shared and R bound)
    and the profiles' `rows` (None while the context holds them back): every computable month end recomputed under the
    current logic, the former kept, the record written. Returns what `last.month_ends` keeps: the month ends evaluated,
    superseded, flags computed, and the timings (`ms`: sums, flags, total)."""
    start = clock()
    rec = _kept(root, net)
    months = rec.get("months") or {}
    lg = logic()
    cut = complete_from_ms is not None
    first = min((int(t["closed_ms"]) for t in trades), default=None)
    sums_s = flags_s = 0.0
    said = {"evaluated": 0, "superseded": 0, "flags_computed": 0, "not_computable": 0}
    for month, end in ends(first, now_ms):
        t0 = clock()
        before = [t for t in trades if int(t["closed_ms"]) < end]
        got = figures(before, cut)
        sums_s += clock() - t0
        entry = months.setdefault(month, {"end_ms": end, "superseded": []})
        entry.setdefault("superseded", [])
        old = entry.get("current")
        if got is None:
            said["not_computable"] += 1                 # VM-REQ-09, VM-REQ-49: its last result kept, or none
            continue
        said["evaluated"] += 1
        res = dict(got, logic=lg, computed_at_ms=now_ms)
        t0 = clock()
        if rows is not None:
            mine = [r for r in rows if int(r["closed_ms"]) < end]
            fp = fingerprint(mine, lg)
            if old and old.get("flags_status") == COMPLETE and old.get("inputs") == fp:
                res.update(flags=old.get("flags") or [], flags_status=COMPLETE, inputs=fp)
            else:
                res.update(flags=flags(mine, month_start(end - 1)), flags_status=COMPLETE, inputs=fp)
                said["flags_computed"] += 1
        elif old and old.get("logic") == lg and old.get("flags_status") == COMPLETE \
                and _figures_of(old) == _figures_of(res):
            res.update(flags=old.get("flags") or [], flags_status=COMPLETE, inputs=old.get("inputs"))
        else:
            res.update(flags=[], flags_status=PENDING, inputs=None)
        flags_s += clock() - t0
        if old is None:
            entry["current"] = res
            continue
        cause = None
        if old.get("logic") != lg:
            cause = LOGIC
        elif _figures_of(old) != _figures_of(res) or (
                old.get("flags_status") == COMPLETE and res["flags_status"] == COMPLETE
                and old.get("flags") != res["flags"]):
            cause = DATA
        if cause is not None:
            entry["superseded"].append(dict(old, superseded_at_ms=now_ms, cause=cause))
            entry["current"] = res
            said["superseded"] += 1
        elif res["flags_status"] == COMPLETE:
            #: PENDING FILLED IN PLACE, or the same flags from other inputs: no former figure to keep
            old.update(flags=res["flags"], flags_status=COMPLETE, inputs=res["inputs"])
    rec.update(through_ms=month_start(now_ms), logic=lg, months=dict(sorted(months.items())))
    AH._keep(path(root, net), rec)
    if AH._load(path(root, net), None) != json.loads(json.dumps(rec)):
        raise OSError(f"{FILE} not written")           # `_keep` swallows its OSError: never said written unwritten
    said["ms"] = {"sums": round(sums_s * 1000), "flags": round(flags_s * 1000),
                  "total": round((clock() - start) * 1000)}
    return said


def due(root, net: str, now_ms: int, insights_record: "dict | None") -> bool:
    """A MONTH END PASSED AND NOT YET EVALUATED (C3: VM-REQ-47): the account holds a closed trade (the history insights'
    `trades`), a month end after it has passed, and the record's `through_ms` is older than the latest one or its
    `logic` not the current one (story 2.3) — a minute after the last pass at least, so that a pass that could not
    write it is not run at every view."""
    rec = insights_record or {}
    last = rec.get("last") or {}
    if now_ms - int(last.get("at_ms") or 0) < AH.EVERY_MS:
        return False
    if (last.get("month_ends") or {}).get("error"):
        return True                                     # the last pass could not record them: again, a minute on
    closes = [int(t["closed_ms"]) for t in rec.get("trades") or () if t.get("closed_ms") is not None]
    if not closes or next_end(min(closes)) > now_ms:
        return False
    kept = load(root, net)
    through = kept.get("through_ms")
    if through is None or month_start(now_ms) > int(through):
        return True
    #: A RECORD OF ANOTHER LOGIC (story 2.3, C4): a release that changed it recomputes the month ends at the next view;
    #: the record's top-level `logic`, rewritten by every pass, never a month's (a month end no longer computable keeps
    #: its own, and would make a pass due at every minute)
    return kept.get("logic") != logic()
