"""THE CAMPAIGN'S TREE CARRIES WHAT ITS SUITES READ. `scripts/mutate_execution.py` mutates a copy holding only the
files of `CARRIED`; a suite that reads a file left out fails there before any mutation, and the campaign stops with no
verdict. Measured on the dev box on 025d6e10 (2026-11-22): the order path's baseline red on 47 tests — the strategies'
initial configurations, the driver's file, the capture tool, the Testnet deploy script — all green in the repository.

These are the files those suites read from the repository by path, outside `src/`, `scripts/machine/`, `deploy/` and
`tests/fixtures/`, which the tree already carries whole."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import mutate_execution  # noqa: E402

READ_BY_PATH = [
    "docs/machine/DRIVER.json",                       # tests/test_strategies_arming.py, test_strategies_configuration.py
    "scripts/capture_screens.py",                     # tests/test_markets_address.py
    "scripts/deploy_testnet.sh",                      # tests/test_markets_address.py
    "scripts/markets_ws_replay.py",                   # tests/test_markets_ws_serve.py (5a4b8d71's campaign stopped on it)
]


def test_the_files_the_suites_read_by_path_are_carried():
    carried = set(mutate_execution.CARRIED)
    assert [p for p in READ_BY_PATH if p not in carried] == []


def test_every_strategy_configuration_is_carried():
    """`tests/test_strategies_initial_configurations.py` reads each file of `docs/strategies/configs/`."""
    configs = sorted(str(p.relative_to(ROOT)) for p in (ROOT / "docs/strategies/configs").glob("*.json"))
    assert configs and [p for p in configs if p not in set(mutate_execution.CARRIED)] == []


def test_every_carried_file_exists():
    assert [p for p in mutate_execution.CARRIED if not (ROOT / p).is_file()] == []


# --- FOUND, NOT TOLD (the full campaign on 5a4b8d71, 2026-11-24) ----------------------------------------------------
#
# The list above was told: each file was added after a campaign had stopped on it. On 5a4b8d71 the order path's baseline
# was red again — `tests/test_markets_ws_serve.py:423` loads `scripts/markets_ws_replay.py` by its path, a file the tree
# did not carry — one paid machine hour, no mutation. The check below READS the carried tests and finds every repository
# file they name by path from the repository's root: `ROOT / "scripts" / "x.py"`, `Path(__file__).parents[1] / …`, an
# f-string segment as a pattern (`f"{name}.py"` → every match), and a relative literal (`"docs/…"`, `"deploy/…"`) that
# is a file of the repository. A test's own temporary repository (`repo / "scripts"`) is not the repository's root.

_TOPS = ("scripts/", "deploy/", "docs/", "data/", "analysis/", ".github/", "tests/")


def _is_root_expr(node) -> bool:
    """`Path(__file__)[.resolve()].parents[1]` or `….parent.parent`: the repository's root, written inline."""
    import ast
    text = ast.unparse(node)
    return "__file__" in text and (text.endswith(".parents[1]") or text.endswith(".parent.parent"))


def _segments(node, roots: dict):
    """The path segments a `/` chain names under the repository's root, or None: a segment that is neither a literal nor
    an f-string ends the chain (a container read further by code, never a file named here)."""
    import ast
    if isinstance(node, ast.Name) and node.id in roots:
        return list(roots[node.id])
    if _is_root_expr(node):
        return []
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
        left = _segments(node.left, roots)
        if left is None:
            return None
        right = node.right
        if isinstance(right, ast.Constant) and isinstance(right.value, str):
            return left + [s for s in right.value.split("/") if s]
        if isinstance(right, ast.JoinedStr):
            return left + ["".join(v.value if isinstance(v, ast.Constant) else "*" for v in right.values)]
        return None
    return None


def _named_by_path(test: str) -> list:
    """`(line, repository-relative pattern)` for each file the test names by path from the repository's root."""
    import ast
    import re
    tree = ast.parse((ROOT / test).read_text(encoding="utf-8"))
    roots: dict = {}
    for node in tree.body:                                   # module-level names bound to the root, or under it
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            segs = _segments(node.value, roots)
            if segs is not None:
                roots[node.targets[0].id] = segs
    found = []
    for node in ast.walk(tree):
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
            segs = _segments(node, roots)
            if segs:
                found.append((node.lineno, "/".join(segs)))
        elif isinstance(node, ast.Constant) and isinstance(node.value, str) \
                and re.fullmatch(r"[\w.\-/]+", node.value) and node.value.startswith(_TOPS):
            found.append((node.lineno, node.value))
    return found


def _missing() -> list:
    carried = set(mutate_execution.CARRIED)
    tests = sorted(p for p in carried if p.startswith("tests/") and p.endswith(".py"))
    out = []
    for test in tests:
        for line, pattern in _named_by_path(test):
            files = [str(p.relative_to(ROOT)) for p in ROOT.glob(pattern) if p.is_file()] if pattern else []
            out += [f"{test}:{line} reads {f}" for f in files if f not in carried]
    return sorted(set(out))


def test_every_file_a_carried_test_names_by_path_is_carried():
    assert _missing() == []


def test_the_finder_finds_what_stopped_the_campaign_on_5a4b8d71():
    """The finder sees the read that stopped the campaign, written as it was."""
    assert (423, "scripts/markets_ws_replay.py") in _named_by_path("tests/test_markets_ws_serve.py")
