"""THE ACTIVATION REGISTER, READ (activation mandate §2.1): one append-only file,
`<root>/strategies/activations.jsonl`, written by the strategies store when Vincent activates
or deactivates a strategy in the Builder. Read here — outside the strategies package — so
that an engine may obey it without importing a strategy document (tests/test_strategies_guard)."""
from __future__ import annotations

import json
from pathlib import Path

PATH = Path("strategies") / "activations.jsonl"


def entries(root) -> list:
    p = Path(root) / PATH
    return [json.loads(x) for x in p.read_text().splitlines() if x.strip()] if p.exists() else []


def running(root, *, before: dict) -> dict:
    """{strategy: active version}, replayed; `before`, what was in service before any entry."""
    es = entries(root)
    if not es:
        return dict(before)
    out = {}
    for e in es:
        if e["event"] == "activate":
            out[e["strategy"]] = e["version"]
        else:
            out.pop(e["strategy"], None)
    return out
