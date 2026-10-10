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


#: THE DIRECTIONS THE COMMON ORDER CIRCUIT CAN CONFIRM (execution mandate §2, decision 4): longs;
#: shorts once their lot is delivered. A strategy whose direction is not here is never executed.
DIRECTIONS = ("long", "short")
#: In service before the register existed, and long by its rules (v6, a 4h structure plan)
KNOWN = {"momentum-breakout-swing": "long"}


def direction_of(doc: dict) -> "str | None":
    """A rules document's direction, read from its file's own fields (never importing the strategies
    package, which no order path imports): its composition's, or Momentum's structure plan (long);
    None for a document that issues no plan (a watch, an alert)."""
    r = doc.get("result") or {}
    if r.get("composition"):
        return r["composition"].get("direction")
    if r.get("kind") == "plan:4h-structure-long":
        return "long"
    return None


def undeclared(root, *, before: dict) -> list:
    """The ACTIVE strategies whose direction the circuit cannot confirm: [(id, direction)]."""
    import json
    out = []
    for ident, v in sorted(running(root, before=before).items()):
        try:
            doc = json.loads((Path(root) / "strategies" / ident / f"v{v}.json").read_text())
        except (OSError, ValueError):
            #: MOMENTUM IN SERVICE BEFORE ITS STORE IS SEEDED is known long (its structure plan);
            #: any other unreadable document is a strategy the circuit cannot vouch for
            if ident not in KNOWN:
                out.append((ident, "unreadable"))
            continue
        d = direction_of(doc)
        if d is not None and d not in DIRECTIONS:
            out.append((ident, d))
    return out
