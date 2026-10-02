"""ONE DETECTION AFTER A 4-HOUR CLOSE, READ AND RECORDED — rules v3.

The I/O around the pure verdicts of `pivot4h.py`, run a few seconds after
each 4h close (00, 04, 08, 12, 16 and 20 UTC):

1. Wait (up to 5 minutes) until Hyperliquid serves BTC's 4h candle that
   just closed: the SIGNAL CANDLE. Its close is the signal's instant.
2. Read the asset contexts of every Hyperliquid market: that read's instant
   is the DETECTION INSTANT t. Contracts at or under the liquidity floor are
   excluded at once.
3. THE DAILY CONTEXT is read once a day: the Daily candles of the liquid
   contracts and of BTC and ETH, closed before the signal candle opened,
   kept in `<root>/context/daily-YYYY-MM-DD.json`; a contract that becomes
   liquid later in the day is read then.
4. Only the contracts that pass the context get their 4h candles (30 days),
   then their open interest of t − 72 h from the captures; the 15-minute
   reads of the volume come last, for the contracts that passed everything
   else.
5. AFTER ITS OWN RECORD, a detection whose context day is not today's
   prepares today's (the Daily candle closed at 00:00), so the day's
   context read never sits on an alert's path (measured on the VPS on
   2026-10-02: 2 158 of weight, 192 s at the 04:00 close).
6. The detection is recorded under `<root>/scans/scan-h4-<day>T<hour>.json`
   like a scan (kept 30 days), with its read instants; with `issue_plans`
   and a running follow, its signals become plan fiches at once
   (`plans.issue_v3`), the entry read again then.

Every read spends from the pacer it is given: on the VPS, the shared one
(`candles.SharedPacer`).
"""
from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

from openinterests.research.paper.market import Unavailable, post_json

from . import candles as cd
from . import capture, indicators, levels, pivot4h, plans, run, scan, sessions, volume
from . import record as fiches

H4 = pivot4h.FOUR_HOURS_MS
DAY_MS = cd.INTERVAL_MS["1d"]
WAIT_4H_S = 5 * 60
SESSION = "4h"
NOT_SERVED = "daily candle not served"


def signal_candle_ms(now_ms: int) -> int:
    """The opening of the 4h candle that closed last before `now_ms`."""
    return now_ms // H4 * H4 - H4


def scan_id(candle_ms: int) -> str:
    close = datetime.fromtimestamp((candle_ms + H4) / 1000, timezone.utc)
    return f"h4-{close:%Y-%m-%dT%H}"


def label(candle_ms: int) -> str:
    close = datetime.fromtimestamp((candle_ms + H4) / 1000, timezone.utc)
    paris = close.astimezone(sessions.PARIS)
    return f"4h close · {close:%a} {close.day} {close:%b}, {close:%H:%M} UTC ({paris:%H:%M} Paris)"


def _wait_for_candle(candle_ms, post, clock, sleep, pacer, wait_s) -> "int | None":
    """The instant BTC's signal candle was first served closed, or None."""
    deadline = clock() + wait_s
    while True:
        now_ms = int(clock() * 1000)
        try:
            cs = cd.read("BTC", "4h", candle_ms - 2 * H4, now_ms, post=post, pacer=pacer)
            if cs and cs[-1]["t"] == candle_ms:
                return now_ms
        except Unavailable:
            pass
        if clock() >= deadline:
            return None
        sleep(5)


# -- the Daily context, read once a day ------------------------------------------------

def _plain(x):
    return run._plain(x)


def _context_path(root, day_ms: int) -> Path:
    day = datetime.fromtimestamp(day_ms / 1000, timezone.utc).strftime("%Y-%m-%d")
    return Path(root) / "context" / f"daily-{day}.json"


def _load_context(path: Path) -> dict:
    if not path.exists():
        return {}
    raw = json.loads(path.read_text())
    out = {}
    for coin, v in raw.items():
        out[coin] = v if isinstance(v, str) else {
            k: (int(x) if k == "day_ms" else Decimal(x)) for k, x in v.items()}
    return out


def context_for(root, coins, candle_ms, post, pacer) -> tuple:
    """({coin: Daily context facts | error reason}, weight spent reading).
    The context's day is the last Daily candle closed before the signal
    candle opened; it is read once and kept for the day."""
    day_ms = candle_ms // DAY_MS * DAY_MS - DAY_MS
    path = _context_path(root, day_ms + DAY_MS)
    known = _load_context(path)
    before = pacer.total
    for coin in sorted(set(coins) - set(known)):
        try:
            cs = cd.read(coin, "1d", day_ms - indicators.WINDOW * DAY_MS, day_ms + DAY_MS,
                         post=post, pacer=pacer)
            cs = [k for k in cs if k["t"] <= day_ms]
            if not cs or cs[-1]["t"] != day_ms:
                raise cd.NotServed("Daily candle not served")
            cd.require_contiguous(cs, "1d")
            known[coin] = pivot4h.daily_context(cs)
        except cd.NotServed:
            known[coin] = NOT_SERVED
        except cd.Gap:
            known[coin] = "daily history incomplete"
        except indicators.TooShort:
            known[coin] = "daily history too short"
        except Unavailable:
            known[coin] = NOT_SERVED
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    #: A CANDLE NOT SERVED YET is read again at the next detection: only facts
    #: and lasting failures (history too short or incomplete) are kept.
    kept = {c: v for c, v in known.items() if v != NOT_SERVED}
    tmp.write_text(json.dumps(_plain(kept)) + "\n")
    tmp.replace(path)
    oldest = _context_path(root, day_ms - 6 * DAY_MS).name
    for old in path.parent.glob("daily-*.json"):
        if old.name < oldest:
            old.unlink()
    return known, pacer.total - before


# -- one detection ---------------------------------------------------------------------

def _four_hours(coin, candle_ms, post, pacer):
    """(signal facts, 4h candles) or (None, error reason)."""
    try:
        cs = cd.read(coin, "4h", candle_ms - (pivot4h.HISTORY_CANDLES - 1) * H4,
                     candle_ms + H4, post=post, pacer=pacer)
        cs = [k for k in cs if k["t"] <= candle_ms]
        if not cs or cs[-1]["t"] != candle_ms:
            return None, "4h candle not served"
        cd.require_contiguous(cs, "4h")
        return pivot4h.signal_facts(cs), cs
    except cd.Gap:
        return None, "4h history incomplete"
    except indicators.TooShort:
        return None, "4h history too short"
    except Unavailable:
        return None, "4h candle not served"


def _volume(coin, cs, candle_ms, post, pacer):
    first = cs[-pivot4h.VOLUME_PREVIOUS - 1]["t"]
    try:
        fifteen = [k for k in cd.read(coin, "15m", first, candle_ms + H4, post=post, pacer=pacer)
                   if first <= k["t"] < candle_ms + H4]
        return pivot4h.volume_ratio(cs, fifteen)
    except (volume.Incomplete, Unavailable):
        return None


def _daily_history(ranked, candle_ms, post, pacer) -> tuple:
    """({coin: Daily candles closed before the signal candle opened, whole
    Hyperliquid history}, {coin: indicative levels}) for the signals that may
    become plans: the Target and the levels read the same candles."""
    daily, lv = {}, {}
    for c in ranked:
        if c["state"] != "plan":
            continue
        try:
            cs = cd.read(c["coin"], "1d", candle_ms - run.LEVELS_HISTORY_DAYS * DAY_MS,
                         candle_ms, post=post, pacer=pacer)
        except Unavailable:
            continue
        cs = [k for k in cs if k["t"] + DAY_MS <= candle_ms]
        if cs:
            daily[c["coin"]] = cs
            lv[c["coin"]] = levels.compute(cs, decision_ms=candle_ms)
    return daily, lv


def run_detection(*, root, post=post_json, clock=time.time, sleep=time.sleep, pacer=None,
                  wait_s: int = WAIT_4H_S, issue_plans: bool = False) -> dict:
    pacer = pacer or cd.Pacer(clock=clock, sleep=sleep)
    #: THE ALERT FIRST: the other readers wait until the plans are written.
    hold, release = getattr(pacer, "hold", None), getattr(pacer, "release", None)
    if hold:
        hold()
    try:
        record, liquid, candle_ms = _detect(root, post, clock, sleep, pacer, wait_s, issue_plans)
    finally:
        if release:
            release()
    #: THE NEXT CONTEXT, prepared once the alert is out: the 4h candle that
    #: opens now reads the Daily closed today at 00:00.
    next_candle = candle_ms + H4
    if next_candle // DAY_MS != candle_ms // DAY_MS:
        _known, weight = context_for(root, set(liquid) | {"BTC", "ETH"}, next_candle,
                                     post, pacer)
        record["reads"]["next_context_weight"] = weight
        run.save(root, record)
    return record


def _detect(root, post, clock, sleep, pacer, wait_s, issue_plans) -> tuple:
    started_ms = int(clock() * 1000)
    candle_ms = signal_candle_ms(started_ms)
    served_ms = _wait_for_candle(candle_ms, post, clock, sleep, pacer, wait_s)
    ctx = capture.read(post=post, clock=clock, pacer=pacer)
    t_ms = ctx["t_ms"]
    excluded = {c: "Hyperliquid context unreadable" for c in ctx["invalid"]}
    liquid = []
    for coin, (_oi, _mark, _oracle, _funding, ntl) in ctx["ctx"].items():
        if pivot4h.liquid(Decimal(ntl)):
            liquid.append(coin)
        else:
            excluded[coin] = "24 h volume ≤ $5 M"
    context, context_weight = context_for(root, set(liquid) | {"BTC", "ETH"}, candle_ms,
                                          post, pacer)
    comparators = {n: context[n]["change_7d"] for n in ("BTC", "ETH")
                   if isinstance(context.get(n), dict)}
    signals = []
    four_hour_reads = 0
    for coin in sorted(liquid):
        daily = context.get(coin)
        if not isinstance(daily, dict):
            excluded[coin] = daily or "daily candle not served"
            continue
        reason = pivot4h.context_reason(coin, daily, comparators)
        if reason:
            excluded[coin] = reason
            continue
        four_hour_reads += 1
        facts, cs = _four_hours(coin, candle_ms, post, pacer)
        if facts is None:
            excluded[coin] = cs
            continue
        oi, mark, _oracle, funding, ntl = ctx["ctx"][coin]
        d3 = capture.open_interest_at(root, coin, t_ms - capture.D_MINUS_3_MS)
        inst = {"signal": facts, "oi_now": Decimal(oi), "oi_d3": None if d3 is None else d3[0],
                "funding": Decimal(funding)}
        reason = pivot4h.signal_reason(inst)
        if reason is None:
            ratio = _volume(coin, cs, candle_ms, post, pacer)
            reason = scan.volume_reason(ratio)
        if reason:
            excluded[coin] = reason
            continue
        d1 = capture.value_at(root, coin, t_ms - capture.D_MINUS_1_MS, capture.OI)
        gaps = pivot4h.outperformance_7d(coin, daily, comparators)
        best = max(gaps, key=lambda n: (gaps[n], n == "BTC"))
        signals.append({
            "coin": coin, "market": capture.market_of(coin), "day_notional": Decimal(ntl),
            "mark": Decimal(mark), "funding": inst["funding"], "context": daily,
            "signal": facts, "oi_now": inst["oi_now"], "oi_d3": d3[0], "oi_d3_at_ms": d3[1],
            "oi_d1": None if d1 is None else d1[0],
            "oi_d1_at_ms": None if d1 is None else d1[1],
            "comparator": best, "outperformance_7d": gaps[best],
            "volume_bounds": ratio})
    ranked = pivot4h.rank(signals)
    counts = {}
    for reason in excluded.values():
        counts[reason] = counts.get(reason, 0) + 1
    record = {
        "scan_id": scan_id(candle_ms), "session": SESSION,
        "rules_version": pivot4h.RULES_VERSION, "label": label(candle_ms),
        "decision_ms": t_ms, "signal_candle_ms": candle_ms, "signal_close_ms": candle_ms + H4,
        "universe": len(ctx["ctx"]) + len(ctx["invalid"]),
        "candidates": ranked, "excluded": dict(sorted(excluded.items())),
        "counts": dict(sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))),
        "reads": {"started_ms": started_ms, "candle_served_ms": served_ms,
                  "asset_contexts_ms": t_ms, "markets": ctx["markets"],
                  "unread_markets": ctx["unread"], "context_weight": context_weight,
                  "four_hour_reads": four_hour_reads, "weight_spent": pacer.total},
        "plans_issued": 0, "plans": [], "withheld": {},
    }
    guard = fiches.follow_running(root, now_ms=t_ms) if issue_plans else None
    if issue_plans and guard:
        record["withheld"] = {c["coin"]: guard for c in ranked if c["state"] == "plan"}
    elif issue_plans and any(c["state"] == "plan" for c in ranked):
        fresh = capture.read(post=post, clock=clock, sizes=True, pacer=pacer)
        entries = {coin: (vals[1], fresh["t_ms"]) for coin, vals in fresh["ctx"].items()}
        daily, lv = _daily_history(ranked, candle_ms, post, pacer)
        out = plans.issue_v3(_plain(record), store=fiches.Store(root),
                             capital=fiches.read_capital(root), sz_decimals=fresh["sizes"],
                             entries=entries, fee_params=fresh["fees"], levels=lv, daily=daily)
        record["plans_issued"] = len(out["issued"])
        record["plans"] = [f["plan_id"] for f in out["issued"]]
        record["withheld"] = out["withheld"]
        record["reads"]["plans_written_ms"] = int(clock() * 1000)
    record["reads"]["weight_spent"] = pacer.total
    record["reads"]["finished_ms"] = int(clock() * 1000)
    run.save(root, record)
    return record, liquid, candle_ms
