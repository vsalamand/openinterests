from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

DEFAULT_RATINGS = Path("data/ratings.jsonl")
_TS_FMT = "%Y-%m-%dT%H:%MZ"


def _now_iso(now=None) -> str:
    return (now or datetime.now(timezone.utc)).strftime(_TS_FMT)


def _ask_score(prompt: str, input_fn) -> "int | None":
    while True:
        raw = input_fn(prompt).strip()
        if not raw:
            return None
        try:
            val = int(raw)
        except ValueError:
            continue
        if not 1 <= val <= 5:
            continue
        return val


def prompt_read_rating(run_id, asset, cadence, input_fn=input, now=None) -> dict:
    score = _ask_score("Rating (1-5, blank to skip): ", input_fn)
    note = input_fn("Note (optional): ").strip()
    return {
        "ts": _now_iso(now), "run_id": run_id, "asset": asset, "cadence": cadence,
        "rating": score, "held_up": None, "note": note or None,
    }


def prompt_heldup(run_id, input_fn=input, now=None) -> dict:
    hu = _ask_score(f"Held up (1-5) for {run_id} (blank to skip): ", input_fn)
    return {"ts": _now_iso(now), "run_id": run_id, "held_up": hu}


def append_rating(record: dict, path=DEFAULT_RATINGS) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")


def load_ratings(path=DEFAULT_RATINGS) -> list:
    path = Path(path)
    if not path.exists():
        return []
    return [json.loads(ln) for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]


def rolling_summary(path=DEFAULT_RATINGS, window_days=14, now=None) -> dict:
    now = now or datetime.now(timezone.utc)
    cutoff = now - timedelta(days=window_days)

    def in_window(r) -> bool:
        try:
            t = datetime.strptime(r["ts"], _TS_FMT).replace(tzinfo=timezone.utc)
        except (KeyError, ValueError):
            return False
        return t >= cutoff

    def quality_score(r) -> "int | None":
        if r.get("rating") is not None:
            return r["rating"]
        # Legacy two-score records (worth_reading + trust): the stricter of
        # the pair, so old history keeps counting in the rolling summary.
        if r.get("worth_reading") is not None and r.get("trust") is not None:
            return min(r["worth_reading"], r["trust"])
        return None

    recs = [r for r in load_ratings(path) if in_window(r)]
    quality = [s for s in (quality_score(r) for r in recs) if s is not None]
    quality_ok = [s for s in quality if s >= 4]
    held = [r for r in recs if r.get("held_up") is not None]
    held_ok = [r for r in held if r["held_up"] >= 4]
    return {
        "window_days": window_days,
        "quality_rated": len(quality),
        "quality_at_target_pct": round(100 * len(quality_ok) / len(quality), 1) if quality else None,
        "held_up_rated": len(held),
        "held_up_at_target_pct": round(100 * len(held_ok) / len(held), 1) if held else None,
    }
