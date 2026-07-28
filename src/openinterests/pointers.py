"""Pointer resolution and number semantics.

`tolerance`, `matches`, and the token skip-list mirror the rounding rule in
scripts/brief_lint.py so read-level checks use the same notion of "a number"
the output lint enforces.
"""
from __future__ import annotations

import re
from typing import Any


def resolve_pointer(state: dict, pointer: str) -> Any:
    cur: Any = state
    for part in pointer.split("."):
        if isinstance(cur, list):
            cur = cur[int(part)]        # may raise IndexError/ValueError
        elif isinstance(cur, dict):
            cur = cur[part]             # may raise KeyError
        else:
            raise KeyError(f"{pointer}: cannot descend into scalar at {part!r}")
    return cur


def num_key(token: str) -> str:
    """Normalized comparison key: keep digits, dot, and 'k'; drop signs/commas/%/$."""
    return re.sub(r"[^0-9.k]", "", token.lower())


def tolerance(display: str) -> float:
    """Half a unit at the display's precision (decimals if any, else trailing zeros)."""
    s = num_key(display)
    mult = 1000 if s.endswith("k") else 1
    s = s.rstrip("k")
    if "." in s:
        unit = 10 ** -len(s.split(".")[1])
    else:
        tz = len(s) - len(s.rstrip("0")) if s.rstrip("0") else 0
        unit = 10 ** tz
    return (unit * mult) / 2


def display_value(display: str) -> float:
    """Numeric magnitude of a display token: '64,100'->64100.0, '27.5k'->27500.0, '−1.1k'->1100.0, '0.07'->0.07."""
    s = num_key(display)          # keeps digits, '.', 'k'
    mult = 1000 if s.endswith("k") else 1
    s = s.rstrip("k")
    return float(s) * mult if s and s != "." else 0.0


def matches(display: str, value: float, state_value) -> bool:
    try:
        sv = float(state_value)
    except (TypeError, ValueError):
        return False
    return abs(abs(sv) - abs(float(value))) <= tolerance(display)


_NUM_SKIP = [
    r"\d{1,2}:\d{2}", r"\d{1,2}(?::\d{2})?\s*(?:am|pm)", r"\b20\d\d\b",
    r"\d+[\-‑]?(?:hour|day|week|month|minute)s?\b", r"\b\d+[hdwm]\b",
    r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s+\d{1,2}",
    r"\b\d{1,2}[dD]\b", r"\bv\d[\d.]*\b", r"\b\d+x\b",
    # Ladder distances: parenthesized signed %, computed by the renderer
    # from two state prices (deterministic, never LLM-invented).
    r"\([+\-−]\d+(?:\.\d+)?%\)",
]
_NUM_RE = re.compile(r"[±$+\-]?\d[\d,]*(?:\.\d+)?k?%?")


def prose_number_tokens(text: str) -> list:
    masked = text
    for pat in _NUM_SKIP:
        masked = re.sub(pat, " ", masked, flags=re.I)
    out = []
    for m in _NUM_RE.finditer(masked):
        raw = m.group(0)
        core = num_key(raw).rstrip("k")
        if not core or core == ".":
            continue
        out.append(raw)
    return out
