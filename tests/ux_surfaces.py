"""THE VISIBLE SURFACES, INVENTORIED FROM THE SOURCE (Vincent, 2026-10-11: « toute nouvelle page ou tout nouveau
message visible doit avoir une référence validée, sinon la CI échoue »): every function that builds a page
(it calls a `shell`) and every place that sends or edits a Telegram message (`send_message`, `send_photo`,
`edit_message_text`, or an injected `sender`), in `src/openinterests` and `scripts/machine`."""
from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGE_CALLS = {"shell"}
MESSAGE_CALLS = {"send_message", "send_photo", "edit_message_text", "sender"}


def _files():
    return sorted([*(ROOT / "src" / "openinterests").rglob("*.py"), *(ROOT / "scripts" / "machine").glob("*.py")])


def inventory() -> dict:
    """{"pages": {"<file>::<function>"}, "messages": {...}}, by the calls each function makes."""
    out = {"pages": set(), "messages": set()}
    for f in _files():
        tree = ast.parse(f.read_text(encoding="utf-8"))
        for fn in ast.walk(tree):
            if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            for n in ast.walk(fn):
                if not isinstance(n, ast.Call):
                    continue
                name = n.func.attr if isinstance(n.func, ast.Attribute) else getattr(n.func, "id", "")
                key = f"{f.relative_to(ROOT)}::{fn.name}"
                if name in PAGE_CALLS:
                    out["pages"].add(key)
                if name in MESSAGE_CALLS:
                    out["messages"].add(key)
    return out


def page_pattern(path: str) -> str:
    """A rendered file's address as a pattern: markets, numbers and identifiers abstracted —
    `momentum-breakout/sol/trade/54/index.html` → `momentum-breakout/{coin}/trade/{n}/index.html`."""
    import re
    p = re.sub(r"^momentum-breakout/[^/]+", "momentum-breakout/{coin}", path)
    p = re.sub(r"/\d+(?=/|$)", "/{n}", p)
    p = re.sub(r"^([a-z]+)-[^/]*\.html$", r"\1-{id}.html", p)
    return p
