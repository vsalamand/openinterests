"""THRESHOLDS BY IMPORT (epic-pre-order-review, technical design 2.0.0, AD-63, AT-12; PRD 4.3 PO-REQ-105; coherence
audit, point 2): where the review or spotting judges a notion a Market data tile judges, it imports the tile's named
threshold from `market/readings.py` and never holds a copy. The scan reads `preorder/` and `spotting/` with `ast` and
fails on a literal equal to a tile threshold, compared with, assigned to or passed beside a name of that threshold's
notion. Python only: the catalogue's JSON is held to `CATALOGUE.md` by its own test (technical design AD-68)."""
from __future__ import annotations

import ast
from decimal import Decimal, InvalidOperation
from pathlib import Path

from openinterests.market import readings

SRC = Path(__file__).resolve().parents[1] / "src" / "openinterests"
SCANNED = ("preorder", "spotting")


def _d(x) -> Decimal:
    return Decimal(str(x))


#: EACH TILE THRESHOLD, ITS VALUES (as the code holds it, and as a percentage where the tile says one), AND THE WORDS OF
#: ITS NOTION in a name (`_`-separated parts of an identifier or of a key read)
NOTIONS = {
    "PRESSURE": ({_d(readings.PRESSURE)}, ("share", "pressure", "cvd", "pct")),
    "SPOT_FLOOR": ({_d(readings.spot_floor())}, ("floor", "volume")),
    "FUNDING_HOT_RATE": ({_d(readings.FUNDING_HOT_RATE), _d(readings.FUNDING_HOT_RATE) * 100, Decimal("0.0038")},
                         ("funding", "rate", "hot")),
    "OI_MOVE": ({_d(readings.OI_MOVE)}, ("oi",)),
    "HEAVY": ({_d(readings.HEAVY)}, ("volume_x", "heavy")),
    "THIN": ({_d(readings.THIN)}, ("volume_x", "thin")),
    "EXPANDING": ({_d(readings.EXPANDING)}, ("volatility", "volatility_x", "expanding")),
    "COMPRESSED": ({_d(readings.COMPRESSED)}, ("volatility", "volatility_x", "compressed")),
    "TREND_ADX": ({_d(readings.TREND_ADX)}, ("adx", "trend")),
    "STRETCH_ATR": ({_d(readings.STRETCH_ATR)}, ("stretch", "stretched")),
}


def _number(node) -> "Decimal | None":
    """A literal number: `2`, `-2`, `"1.5"`, `Decimal("0.7")`, `D(1_000_000)`."""
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
        return _number(node.operand)
    if isinstance(node, ast.Constant) and not isinstance(node.value, bool) and isinstance(node.value, (int, float, str)):
        try:
            return abs(Decimal(str(node.value)))
        except InvalidOperation:
            return None
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in ("D", "Decimal") \
            and len(node.args) == 1:
        return _number(node.args[0])
    return None


def _numbers(tree) -> set:
    out = set()
    for n in ast.walk(tree):
        x = _number(n)
        if x is not None:
            out.add(x)
    return out


def _names(tree) -> set:
    """Every identifier and every key read (`f["volume_spot"]`) under `tree`, lowercased."""
    out = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Name):
            out.add(n.id.lower())
        elif isinstance(n, ast.Attribute):
            out.add(n.attr.lower())
        elif isinstance(n, ast.arg):
            out.add(n.arg.lower())
        elif isinstance(n, ast.Constant) and isinstance(n.value, str) and n.value.isidentifier():
            #: A KEY OR A METRIC NAMED AS TEXT: `f["volume_spot"]`, `cond("spot_cvd_pct", "at_least", …)`
            out.add(n.value.lower())
    return out


def _of_notion(names: set, words) -> bool:
    return any(f"_{w}_" in f"_{name}_" for name in names for w in words)


def _judged(tree):
    """`(names, numbers, line)` of each comparison, assignment, keyword argument and default value."""
    for n in ast.walk(tree):
        if isinstance(n, (ast.Compare, ast.Call)):
            yield _names(n), _numbers(n), n.lineno
        elif isinstance(n, (ast.Assign, ast.AnnAssign)) and n.value is not None:
            targets = n.targets if isinstance(n, ast.Assign) else [n.target]
            yield set().union(*(_names(t) for t in targets)), _numbers(n.value), n.lineno
        elif isinstance(n, ast.keyword) and n.arg:
            yield {n.arg.lower()}, _numbers(n.value), n.value.lineno
        elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            args = n.args.args[len(n.args.args) - len(n.args.defaults):] + n.args.kwonlyargs
            defaults = n.args.defaults + n.args.kw_defaults
            for a, v in zip(args, defaults):
                if v is not None:
                    yield {a.arg.lower()}, _numbers(v), v.lineno


def copies(source: str) -> list:
    """`[(line, threshold)]`: each literal of a tile threshold judged with a name of its notion."""
    found = []
    for names, numbers, line in _judged(ast.parse(source)):
        for threshold, (values, words) in NOTIONS.items():
            if numbers & values and _of_notion(names, words):
                found.append((line, threshold))
    return sorted(set(found))


def test_the_scan_finds_a_copied_threshold_and_spares_an_import():
    assert copies("def agrees(share):\n    return share >= 2\n") == [(2, "PRESSURE")]
    assert copies("floor = x.floor if x.floor is not None else Decimal(1_000_000)\n") == [(1, "SPOT_FLOOR")]
    assert copies("def hot(funding_rate=D('0.0000375')):\n    pass\n") == [(1, "FUNDING_HOT_RATE")]
    #: A CONDITION BUILT BY POSITION, THE REPOSITORY'S IDIOM (`columns._cond`), and a name outside the notion's words
    assert copies("rows.append(cond('spot_cvd_pct', 'at_least', 2))\n") == [(1, "PRESSURE")]
    assert copies("ok = spot_pct >= 2\n") == [(1, "PRESSURE")]
    assert copies("ok = adx >= readings.TREND_ADX\n") == []
    #: A 2 OF ANOTHER NOTION IS NOT A COPY: two hours, two candles each side
    assert copies("age = 2 * H\nPIVOT_STRENGTH = 2\n") == []


def test_no_tile_threshold_is_copied_in_the_review_nor_in_spotting():
    found = {}
    for folder in SCANNED:
        for path in sorted((SRC / folder).rglob("*.py")):
            got = copies(path.read_text())
            if got:
                found[str(path.relative_to(SRC))] = got
    assert found == {}, f"import the tile's threshold from market/readings.py instead: {found}"
