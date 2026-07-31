from __future__ import annotations

import json
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent.parent
DEFAULT_METRICS = REPO / "data" / "metrics.jsonl"


def append_metrics(record: dict, path=DEFAULT_METRICS) -> None:
    """Append one JSON line to the metrics log (the automated quality track)."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")


def load_metrics(path=DEFAULT_METRICS) -> list:
    path = Path(path)
    if not path.exists():
        return []
    return [json.loads(ln) for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]


def last_run_ids(path=DEFAULT_METRICS) -> tuple:
    """Return (latest_run_id, prev_run_id) from the metrics log, or (None, None)."""
    rows = [r for r in load_metrics(path) if r.get("run_id")]
    latest = rows[-1]["run_id"] if rows else None
    prev = rows[-2]["run_id"] if len(rows) >= 2 else None
    return latest, prev


def last_run_ids_by_asset(path=DEFAULT_METRICS) -> dict:
    """{asset: (latest_run_id, prev_run_id)} — one Telegram chat carries every
    asset's briefs, so a rating prefixed 'eth 4' needs the ETH run ids."""
    out: dict = {}
    for r in load_metrics(path):
        if not r.get("run_id"):
            continue
        asset = r.get("asset") or "BTC"
        latest, _ = out.get(asset, (None, None))
        out[asset] = (r["run_id"], latest)
    return out
