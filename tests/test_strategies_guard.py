"""NO ORDER PATH READS A STRATEGY DOCUMENT (mandate §6, §8.6): the detection, the plans,
the Testnet trader, the campaign and the approval service import nothing from the
strategies package — a document never sizes, issues or gates an order."""
from __future__ import annotations

import ast
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src" / "openinterests" / "research"
GUARDED = [*sorted((SRC / "momentum_breakout").glob("*.py")), *sorted((SRC / "machine").rglob("*.py"))]


def _imports(path: Path) -> set:
    names = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            names |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            names.add(("." * node.level) + (node.module or ""))
            names |= {f"{node.module}.{a.name}" for a in node.names if node.module}
    return names


def test_no_order_path_imports_the_strategies_package():
    assert GUARDED and len(GUARDED) > 30
    readers = {str(p.relative_to(SRC)): sorted(n for n in _imports(p) if "strategies" in n)
               for p in GUARDED}
    assert {k: v for k, v in readers.items() if v} == {}
