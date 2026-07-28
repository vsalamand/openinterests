"""Deterministic weekly report — what the data says, sent Fridays after the brief.

Pure aggregation of the three feedback files (metrics, ratings, levels
outcomes) over a rolling window. No LLM, $0, never blocks the daily run.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

TS_FMT = "%Y-%m-%dT%H:%MZ"
_DAY = 86400


def _load_jsonl(path) -> list:
    p = Path(path)
    if not p.exists():
        return []
    out = []
    for ln in p.read_text(encoding="utf-8").splitlines():
        if ln.strip():
            try:
                out.append(json.loads(ln))
            except ValueError:
                continue
    return out


def _ts_num(v) -> "float | None":
    """Epoch seconds from either a unix int (Telegram) or our ISO format."""
    if isinstance(v, (int, float)):
        return float(v)
    if isinstance(v, str):
        try:
            return datetime.strptime(v, TS_FMT).replace(tzinfo=timezone.utc).timestamp()
        except ValueError:
            return None
    return None


def _in_window(v, since: float, until: float) -> bool:
    t = _ts_num(v)
    return t is not None and since <= t <= until


def _rating_score(r: dict) -> "float | None":
    if r.get("rating") is not None:
        return float(r["rating"])
    if r.get("worth_reading") is not None and r.get("trust") is not None:
        return float(min(r["worth_reading"], r["trust"]))
    return None


def _fmt_day(ts: float) -> str:
    return datetime.fromtimestamp(ts, timezone.utc).strftime("%b %d")


def build_report(*, metrics_path, ratings_path, outcomes_path,
                 now_ts: int, window_days: int = 7) -> str:
    since, until = now_ts - window_days * _DAY, now_ts

    # Trigger outcomes.
    outs = [o for o in _load_jsonl(outcomes_path)
            if _in_window(o.get("evaluated_ts"), since, until)]
    ranges = [o for o in outs if o.get("outcome") == "range"]
    breaks = [o for o in outs if o.get("outcome") in ("up_break", "down_break")]

    def worked(o) -> bool:
        f = o.get("follow_pct") or 0.0
        return f >= 0 if o["outcome"] == "up_break" else f <= 0

    n_worked = sum(1 for o in breaks if worked(o))
    if outs:
        parts = []
        if ranges:
            parts.append(f"{len(ranges)} range held")
        if breaks:
            parts.append(f"{len(breaks)} break(s): {n_worked} worked, "
                         f"{len(breaks) - n_worked} faded")
        calls_line = f"Calls scored: {len(outs)} — " + ", ".join(parts)
    else:
        calls_line = "Calls scored: none this week"

    # Reader ratings vs judge.
    scores = [s for s in (_rating_score(r) for r in _load_jsonl(ratings_path)
                          if _in_window(r.get("ts"), since, until)
                          and r.get("held_up") is None)
              if s is not None]
    reader_line = (f"Reader rating: {sum(scores) / len(scores):.1f} avg "
                   f"over {len(scores)} repl{'y' if len(scores) == 1 else 'ies'}"
                   if scores else "Reader rating: no replies this week")

    rows = [m for m in _load_jsonl(metrics_path)
            if _in_window(m.get("ts"), since, until)]
    judged = [m for m in rows if m.get("judge_accuracy") is not None]
    if judged:
        acc = sum(m["judge_accuracy"] for m in judged) / len(judged)
        rec = sum(m["judge_recipe"] for m in judged) / len(judged)
        voi = sum(m["judge_voice"] for m in judged) / len(judged)
        n_pass = sum(1 for m in judged if m.get("passed"))
        judge_line = (f"Judge: accuracy {acc:.1f} · recipe {rec:.1f} · "
                      f"voice {voi:.1f} — pass {n_pass}/{len(judged)}")
    else:
        judge_line = "Judge: no scored runs this week"

    # Costs.
    total = sum(m.get("cost_usd") or 0.0 for m in rows)
    gens = [m for m in rows if (m.get("attempts") or 0) > 0]
    attempts = (sum(m["attempts"] for m in gens) / len(gens)) if gens else 0.0
    cost_line = (f"Cost: ${total:.2f} total · {len(rows)} run(s)"
                 + (f" · {attempts:.1f} gen attempts avg" if gens else ""))

    return "\n".join([
        f"Weekly report · {_fmt_day(since)} – {_fmt_day(until)}",
        calls_line,
        reader_line,
        judge_line,
        cost_line,
    ])
