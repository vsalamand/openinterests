"""THE INITIAL CONFIGURATIONS OF THE SWING CANDIDATES (docs/strategies/configs/, Vincent 2026-10-15): one strategy
document per version, deployed with the code. « + New strategy » offers them by name beside the blank start; choosing
one creates its draft through `store.create` — never a version, never an observation or an activation. Read only."""
from __future__ import annotations

import json
from pathlib import Path

DIR = Path(__file__).resolve().parents[4] / "docs" / "strategies" / "configs"


def _stems() -> list:
    return sorted(p.stem for p in DIR.glob("*.json")) if DIR.is_dir() else []


def load(stem: str) -> "dict | None":
    """The configuration named `stem` (a file name without `.json`, one of the listing's only), or None."""
    if not isinstance(stem, str) or stem not in _stems():
        return None
    return json.loads((DIR / f"{stem}.json").read_text())


def listing() -> list:
    """`[{config, name, direction}]`, in the files' order."""
    out = []
    for stem in _stems():
        d = load(stem)
        out.append({"config": stem, "name": d["name"], "direction": d["result"]["composition"]["direction"]})
    return out
