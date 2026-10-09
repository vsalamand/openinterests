"""ONE SCAN, READ AND RECORDED — Momentum Breakout Swing, mandate §1–§4, §3bis.

The I/O around the pure verdicts of `scan.py`:

1. For the Asia scan, which falls on the 00:00 UTC Daily close, wait (up
   to 15 minutes) until Hyperliquid serves the BTC Daily candle closed.
2. Read the asset contexts of EVERY Hyperliquid market (rules v2): that
   read's instant is the DECISION INSTANT t. A market that cannot be read
   is named; its contracts are not judged.
3. Contracts at or under the liquidity floor are excluded at once; the
   others get their Daily candles and facts (paced), BTC and ETH of the
   first market as comparators, and their open interest of t − 72 h from
   the product's captures. No market cap is read (rules v2).
4. The breakout volume's intraday reads are made only for instruments that
   passed every other filter.
5. Candidates are scored and ranked; the scan is recorded as a dated JSON
   file under `<root>/scans/`, kept 30 days.
6. Only with `issue_plans` (off until the reference follow runs, mandate
   §11): every plan-state candidate becomes a plan fiche (`plans.issue`), sent nowhere.
"""
from __future__ import annotations

import json
import time
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

from openinterests.research.paper.market import Unavailable, post_json

from . import candles as cd
from . import capture, indicators, levels, plans, scan, sessions, volume
from . import record as fiches

DAY_MS = cd.INTERVAL_MS["1d"]
WAIT_DAILY_S = 15 * 60
SCANS_KEPT_DAYS = 30


def _wait_for_daily(post, clock, sleep, pacer, wait_s: int) -> None:
    deadline = clock() + wait_s
    while True:
        now_ms = int(clock() * 1000)
        try:
            cd.require_last_daily(cd.read("BTC", "1d", now_ms - 3 * DAY_MS, now_ms,
                                          post=post, pacer=pacer), now_ms=now_ms)
            return
        except (cd.NotServed, Unavailable):
            if clock() >= deadline:
                return
            sleep(30)


def _daily(coin, t_ms, post, pacer):
    """(facts, candles, error reason)."""
    try:
        cs = cd.read(coin, "1d", t_ms - indicators.WINDOW * DAY_MS, t_ms, post=post, pacer=pacer)
        cd.require_last_daily(cs, now_ms=t_ms)
        cd.require_contiguous(cs, "1d")
        return indicators.daily_facts(cs), cs, None
    except cd.NotServed:
        return None, None, "daily candle not served"
    except cd.Gap:
        return None, None, "daily history incomplete"
    except indicators.TooShort:
        return None, None, "daily history too short"
    except Unavailable:
        return None, None, "daily candle not served"


#: The whole Daily history a level may use: longer than any served on Hyperliquid.
LEVELS_HISTORY_DAYS = 3000


def _levels(ranked, t_ms, post, pacer) -> dict:
    """{coin: indicative levels} for the candidates that may become plans,
    from their whole Hyperliquid Daily history; a history not served gives
    no levels (null on the fiche), never a stand-in (Vincent, 2026-10-01)."""
    out = {}
    for c in ranked:
        if c["state"] != "plan":
            continue
        try:
            cs = cd.read(c["coin"], "1d", t_ms - LEVELS_HISTORY_DAYS * DAY_MS, t_ms,
                         post=post, pacer=pacer)
        except Unavailable:
            continue
        out[c["coin"]] = levels.compute(cs, decision_ms=t_ms)
    return out


def _volume(coin, candles_1d, t_ms, post, pacer):
    breakout_day = candles_1d[-1]["t"]
    daily_v = {k["t"]: k["v"] for k in candles_1d}

    def fetch(interval, start_ms, end_ms):
        return [k for k in cd.read(coin, interval, start_ms, min(end_ms, t_ms), post=post,
                                   pacer=pacer) if start_ms <= k["t"] < end_ms]
    try:
        return volume.quote_volume_ratio(breakout_day, daily_v, fetch)
    except (volume.Incomplete, Unavailable, KeyError):
        return None


def _plain(value):
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, dict):
        return {k: _plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_plain(v) for v in value]
    return value


def run_scan(session: str, *, root, post=post_json, clock=time.time, sleep=time.sleep,
             pacer=None, wait_daily_s: int = WAIT_DAILY_S, issue_plans: bool = False) -> dict:
    pacer = pacer or cd.Pacer(clock=clock, sleep=sleep)
    if session == "asia":
        _wait_for_daily(post, clock, sleep, pacer, wait_daily_s)
    ctx = capture.read(post=post, clock=clock)
    t_ms = ctx["t_ms"]
    excluded = {c: "Hyperliquid context unreadable" for c in ctx["invalid"]}
    liquid = []
    for coin, (_oi, _mark, _oracle, _funding, ntl) in ctx["ctx"].items():
        if Decimal(ntl) <= scan.LIQUIDITY_FLOOR:
            excluded[coin] = "24 h volume ≤ $5 M"
        else:
            liquid.append(coin)

    daily = {c: _daily(c, t_ms, post, pacer) for c in sorted(set(liquid) | {"BTC", "ETH"})}
    comps = {name: (daily[name][0]["change_24h"], daily[name][0]["change_7d"])
             for name in ("BTC", "ETH") if daily[name][0] is not None}

    candidates = []
    for coin in sorted(liquid):
        oi, mark, _oracle, funding, ntl = ctx["ctx"][coin]
        facts, cs, daily_error = daily[coin]
        d3 = capture.open_interest_at(root, coin, t_ms - capture.D_MINUS_3_MS)
        inst = {"coin": coin, "day_notional": Decimal(ntl), "funding": Decimal(funding),
                "daily": facts,
                "daily_error": daily_error, "comparators": comps,
                "oi_now": Decimal(oi), "oi_d3": None if d3 is None else d3[0], "volume": None}
        reason = scan.judge_before_volume(inst)
        if reason is None:
            inst["volume"] = _volume(coin, cs, t_ms, post, pacer)
            reason = scan.volume_reason(inst["volume"])
        if reason:
            excluded[coin] = reason
            continue
        score = scan.score(inst)
        #: DISPLAY ONLY (Vincent, 2026-10-01): the list's Δ OI over 24 hours,
        #: read from the captures; a missing capture stays None — shown as
        #: unavailable, never made up, never a filter.
        oi_d1 = capture.open_interest_at(root, coin, t_ms - capture.D_MINUS_1_MS)
        candidates.append({
            "coin": coin, "market": capture.market_of(coin), "day_notional": inst["day_notional"],
            "mark": Decimal(mark), "funding": inst["funding"], "daily": facts,
            "oi_now": inst["oi_now"], "oi_d3": d3[0], "oi_d3_at_ms": d3[1],
            "oi_d1": None if oi_d1 is None else oi_d1[0],
            "oi_d1_at_ms": None if oi_d1 is None else oi_d1[1],
            "outperformance": scan.outperformance(inst, score["comparator"]),
            "volume_bounds": inst["volume"], "score": score})

    ranked = scan.rank(candidates)
    counts = {}
    for reason in excluded.values():
        counts[reason] = counts.get(reason, 0) + 1
    day = datetime.fromtimestamp(t_ms / 1000, timezone.utc).strftime("%Y-%m-%d")
    record = {
        "scan_id": f"{session}-{day}", "session": session,
        "rules_version": fiches.RULES_VERSION,
        "label": sessions.label(session, t_ms), "decision_ms": t_ms,
        "universe": len(ctx["ctx"]) + len(ctx["invalid"]),
        "candidates": ranked, "excluded": dict(sorted(excluded.items())),
        "counts": dict(sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))),
        "reads": {"asset_contexts_ms": t_ms, "markets": ctx["markets"],
                  "unread_markets": ctx["unread"], "weight_spent": pacer.total},
        "plans_issued": 0, "plans": [], "withheld": {},
    }
    #: JUDGED WHEN THE PLANS ARE ISSUED, as the detection's (2026-10-02).
    guard = fiches.follow_running(root, now_ms=int(clock() * 1000)) if issue_plans else None
    if issue_plans and guard:
        #: NO PLAN WITHOUT ITS FOLLOW (mandate §11): every plan is withheld,
        #: with the reason, while the reference follow does not run.
        record["withheld"] = {c["coin"]: guard for c in ranked if c["state"] == "plan"}
    elif issue_plans:
        #: THE ENTRY IS READ AGAIN NOW, when the fiches are written: the
        #: follow counts it as its first observation (mandate §3bis); the same
        #: read gives each contract's size decimals.
        fresh = capture.read(post=post, clock=clock, sizes=True)
        entries = {coin: (vals[1], fresh["t_ms"]) for coin, vals in fresh["ctx"].items()}
        out = plans.issue(_plain(record), store=record_store(root),
                          capital=record_capital(root), sz_decimals=fresh["sizes"],
                          entries=entries, fee_params=fresh["fees"],
                          levels=_levels(ranked, t_ms, post, pacer))
        record["plans_issued"] = len(out["issued"])
        record["plans"] = [f["plan_id"] for f in out["issued"]]
        record["withheld"] = out["withheld"]
    save(root, record)
    return record


def record_store(root) -> "fiches.Store":
    return fiches.Store(root)


def record_capital(root):
    return fiches.read_capital(root)


def save(root, record: dict) -> Path:
    folder = Path(root) / "scans"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"scan-{record['scan_id']}.json"
    path.write_text(json.dumps(_plain(record), indent=1, ensure_ascii=False) + "\n")
    oldest = (datetime.fromtimestamp(record["decision_ms"] / 1000, timezone.utc).date()
              - timedelta(days=SCANS_KEPT_DAYS)).isoformat()
    for old in folder.glob("scan-*.json"):
        if "-".join(old.stem.rsplit("-", 3)[-3:]) < oldest:
            old.unlink()
    return path
