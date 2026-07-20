from __future__ import annotations

from typing import Any


def _join(prefix: str, part: str) -> str:
    return part if not prefix else f"{prefix}.{part}"


def flatten_state(state: Any, prefix: str = "") -> dict:
    """Map every scalar leaf to its dotted path (list indices included)."""
    out: dict = {}
    if isinstance(state, dict):
        for k, v in state.items():
            out.update(flatten_state(v, _join(prefix, str(k))))
    elif isinstance(state, list):
        for i, v in enumerate(state):
            out.update(flatten_state(v, _join(prefix, str(i))))
    else:
        if prefix:
            out[prefix] = state
    return out
