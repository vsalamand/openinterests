"""A STRATEGY IN SERVICE, AS PRODUCTION HAS IT (Vincent, 2026-10-15: one rule for every strategy — no order
unless the activation register has the plan's version in service): the register's line, after Momentum v6's
first line as the production register starts, and, for the trader's direction invariant, a readable document
of that version when none is there yet."""
from __future__ import annotations

import json
from pathlib import Path

from openinterests.research import activations


def in_service(root, strategy: dict, *, direction: str = "long", document=True) -> None:
    """`document`: True writes the smallest readable one (its direction only), a dict writes that document, False
    none."""
    root = Path(root)
    path = root / activations.PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    first = not path.exists() or path.stat().st_size == 0
    with path.open("a") as f:
        if first:
            f.write(json.dumps({"strategy": "momentum-breakout-swing", "version": 6, "event": "activate",
                                "by": "initial", "via": "in service before the register",
                                "at": "2026-10-10T12:00:00.000Z"}) + "\n")
        if strategy["id"] != "momentum-breakout-swing" or int(strategy["version"]) != 6:
            f.write(json.dumps({"strategy": strategy["id"], "version": int(strategy["version"]), "event": "activate",
                                "by": "Vincent", "via": "builder", "at": "2026-10-10T12:00:00.000Z"}) + "\n")
    doc = root / "strategies" / strategy["id"] / f"v{int(strategy['version'])}.json"
    if document and not doc.exists():
        doc.parent.mkdir(parents=True, exist_ok=True)
        body = document if isinstance(document, dict) else {
            "id": strategy["id"], "version": int(strategy["version"]),
            "result": {"composition": {"direction": direction}}}
        doc.write_text(json.dumps(body))
