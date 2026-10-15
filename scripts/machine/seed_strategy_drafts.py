#!/usr/bin/env python3
"""THE ELEVEN INITIAL CONFIGURATIONS AS INACTIVE DRAFTS (Vincent, 2026-10-15) — one shot, idempotent:

    OI_MOMENTUM_DIR=… python3 scripts/machine/seed_strategy_drafts.py

Each file of docs/strategies/configs/ becomes a DRAFT of a new strategy through the store's own creation
(`store.create`, the editor's path), shown in the Strategies list where Vincent opens, edits and saves it. A
configuration is skipped when any strategy — draft, version or archived — already holds its id or its name: never a
« -2 », never an existing draft or version overwritten. No version is written; nothing is observed or activated.
Momentum's versions are exported first, as the editor does at its start (`store.seed`, itself idempotent).
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))

from openinterests.research.strategies import store  # noqa: E402

CONFIGS = REPO / "docs" / "strategies" / "configs"


def seed(root, *, now: str, directory: Path = CONFIGS) -> list:
    """`[(id, "created" | "skipped: why")]`, one per configuration, in the files' order."""
    store.seed(root)
    out = []
    for path in sorted(Path(directory).glob("*.json")):
        d = json.loads(path.read_text())
        known = store.strategies(root)
        same = next((s for s in known if s["id"] == d["id"] or s["name"].strip() == d["name"].strip()), None)
        if same is not None:
            out.append((d["id"], f"skipped: strategy {same['id']!r} ({same['name']}) already exists"))
            continue
        store.create(root, ident=d["id"], name=d["name"], rules=d, now=now)
        out.append((d["id"], "created"))
    return out


def main(argv=None) -> int:
    root = Path(os.environ["OI_MOMENTUM_DIR"])
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"
    for ident, what in seed(root, now=now):
        print(f"{ident}: {what}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
