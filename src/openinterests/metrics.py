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


