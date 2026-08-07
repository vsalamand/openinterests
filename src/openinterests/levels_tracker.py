"""Automatic outcome tracking for the brief's trigger levels.

Each brief states two conditional triggers (an 'up' and a 'down' level), both
evaluated "on the 4-hour candle close — a wick doesn't count". This module
applies exactly that rule to the candles that printed AFTER the brief's
snapshot and records what actually happened, so the map's quality is measured
mechanically instead of by memory:

- outcome 'up_break' / 'down_break': the first fully-closed 4h candle whose
  CLOSE crosses a trigger (whichever side breaks first), with the break
  close/time
- outcome 'range': no candle close beyond either trigger in the window
- follow_pct: signed move from the break candle's close to the newest close —
  did the break go anywhere, or was it a last-candle fakeout?

One record per brief (run_id), appended to data/levels_outcomes.jsonl by the
daily run the day after; re-runs of the same day never duplicate a record.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

TS_FMT = "%Y-%m-%dT%H:%MZ"
_4H = 4 * 3600
_1D = 24 * 3600


def daily_closes_from_4h(candles_4h: list) -> list:
    """Aggregate 4h candles into completed UTC daily candles (t=open, c=close).

    A day counts only when its LAST 4h candle (opening 20:00 UTC) is present —
    swing triggers are evaluated on the daily close, and a partial day has no
    close yet.
    """
    days: dict = {}
    for c in candles_4h:
        day = int(c["t"] // _1D) * _1D
        cur = days.setdefault(day, {"t": day, "c": None, "last_open": -1})
        if c["t"] > cur["last_open"]:
            cur["last_open"] = c["t"]
            cur["c"] = float(c["c"])
    out = []
    for day, cur in sorted(days.items()):
        if cur["last_open"] == day + 5 * _4H:  # 20:00 UTC candle seen -> complete day
            out.append({"t": day, "c": cur["c"]})
    return out


def _parse_ts(ts: str) -> int:
    return int(datetime.strptime(ts, TS_FMT).replace(tzinfo=timezone.utc).timestamp())


def _iso(epoch: int) -> str:
    return datetime.fromtimestamp(epoch, timezone.utc).strftime(TS_FMT)


def triggers_of(read_dict: dict) -> "dict | None":
    """{'up': price|None, 'down': price|None} from a saved read's levels."""
    up = dn = None
    for lv in read_dict.get("levels") or []:
        price = (lv.get("trigger") or {}).get("value")
        if price is None:
            continue
        if lv.get("direction") == "up" and up is None:
            up = float(price)
        elif lv.get("direction") == "down" and dn is None:
            dn = float(price)
    if up is None and dn is None:
        return None
    return {"up": up, "down": dn}


def evaluate(read_dict: dict, candles_4h: list, until_ts: int,
             rule: str = "4h") -> "dict | None":
    """Score one read's triggers against the closes printed after it.

    rule="4h": fully-closed 4h candles (tactical briefs). rule="daily": the
    read's own timeframe for swing briefs — only completed UTC daily closes
    count. Same principle either way: the candle close decides, a wick doesn't.
    Returns None when the read has no triggers or no candle has closed yet.
    """
    trig = triggers_of(read_dict)
    snap = (read_dict.get("meta") or {}).get("timestamp")
    if not trig or not snap or not candles_4h:
        return None
    since = _parse_ts(snap)
    if rule == "daily":
        candles = daily_closes_from_4h(candles_4h)
        span = _1D
    else:
        candles = candles_4h
        span = _4H
    closed = [c for c in candles
              if since < c["t"] + span <= until_ts]
    if not closed:
        return None

    up, dn = trig["up"], trig["down"]
    outcome, break_ts, break_close = "range", None, None
    for c in closed:
        close = float(c["c"])
        if up is not None and close > up:
            outcome, break_ts, break_close = "up_break", c["t"] + span, close
            break
        if dn is not None and close < dn:
            outcome, break_ts, break_close = "down_break", c["t"] + span, close
            break

    last_close = float(closed[-1]["c"])
    follow_pct = (round((last_close - break_close) / break_close * 100, 2)
                  if break_close else None)
    return {
        "run_id": snap,
        "rule": rule,
        "up_trigger": up,
        "down_trigger": dn,
        "outcome": outcome,
        "break_ts": _iso(break_ts) if break_ts else None,
        "break_close": break_close,
        "last_close": last_close,
        "follow_pct": follow_pct,
        "candles_evaluated": len(closed),
        "evaluated_ts": _iso(until_ts),
    }


def _fmt(v: float) -> str:
    return f"{v:,.0f}"


def outcome_line(rec: dict) -> str:
    """One short deterministic sentence for the Telegram delivery.

    'worked' = the break continued in its own direction; 'faded' = price came
    back the other way after the break (a fakeout).
    """
    up, dn = rec.get("up_trigger"), rec.get("down_trigger")
    if rec["outcome"] == "range":
        levels = " / ".join(_fmt(v) for v in (up, dn) if v is not None)
        return f"Previous call: range held — no 4h candle close beyond {levels}."
    is_up = rec["outcome"] == "up_break"
    trigger = up if is_up else dn
    follow = rec["follow_pct"]
    worked = (follow >= 0) if is_up else (follow <= 0)
    verdict = "worked" if worked else "faded"
    return (f"Previous call: {_fmt(trigger)} {'up' if is_up else 'down'} trigger "
            f"broke and {verdict} ({follow:+.2f}% since).")


def _load_run_ids(path: Path) -> set:
    if not path.exists():
        return set()
    out = set()
    for ln in path.read_text(encoding="utf-8").splitlines():
        if ln.strip():
            try:
                out.add(json.loads(ln).get("run_id"))
            except ValueError:
                continue
    return out


def latest_prior_path(briefs_dir: Path, today_date: str, asset: str = "BTC",
                      include_today: bool = False) -> "Path | None":
    """The file the latest prior read lives in — its name carries the date."""
    briefs_dir = Path(briefs_dir)
    if not briefs_dir.is_dir():
        return None
    candidates = sorted(
        p for p in briefs_dir.glob(f"*-{asset}.read.json")
        if (p.name[:10] <= today_date if include_today
            else p.name[:10] < today_date)
    )
    return candidates[-1] if candidates else None


def latest_prior_date(briefs_dir: Path, today_date: str, asset: str = "BTC",
                      include_today: bool = False) -> "str | None":
    """YYYY-MM-DD of the standing brief a check-in is speaking for.

    A continuity message that never names its source asks the reader to
    remember which brief is standing — "à quel brief se réfère ce plan ?"
    (preview review 2026-08-07). The date is in the filename; nothing
    needs to be derived from the read itself.
    """
    p = latest_prior_path(briefs_dir, today_date, asset=asset,
                          include_today=include_today)
    return p.name[:10] if p is not None else None


def latest_prior_read(briefs_dir: Path, today_date: str, asset: str = "BTC",
                      include_today: bool = False) -> "dict | None":
    """The most recent saved read from a day BEFORE today_date (YYYY-MM-DD).

    include_today=True also accepts a read generated earlier TODAY — the
    event-driven path (2026-08-01) can publish a full brief minutes after
    the 00:00 close, and the 06:30 check must reference THAT brief instead
    of re-sending it."""
    p = latest_prior_path(briefs_dir, today_date, asset=asset,
                          include_today=include_today)
    if p is None:
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        return None


def track(briefs_dir, today_date: str, state: dict, now_ts: int,
          outcomes_path, asset: str = "BTC") -> "dict | None":
    """Evaluate the latest prior brief once and append its outcome record.

    Returns the record (fresh or already-known None). Never raises on missing
    inputs — no prior read, no candles, already tracked -> None.
    """
    outcomes_path = Path(outcomes_path)
    prior = latest_prior_read(Path(briefs_dir), today_date, asset=asset)
    if prior is None:
        return None
    cadence = ((prior.get("meta") or {}).get("cadence")) or ""
    rule = "daily" if "swing" in cadence else "4h"
    candles = ((state.get("series") or {}).get("candles_4h")) or []
    rec = evaluate(prior, candles, now_ts, rule=rule)
    if rec is not None:
        rec["profile"] = "swing" if "swing" in cadence else "tactical"
    if rec is None:
        return None
    if rec["run_id"] in _load_run_ids(outcomes_path):
        return None
    outcomes_path.parent.mkdir(parents=True, exist_ok=True)
    with outcomes_path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return rec
