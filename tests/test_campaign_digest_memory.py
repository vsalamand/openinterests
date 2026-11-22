"""THE CODE'S DIGEST KEEPS NO SYNTAX TREE (simulated load on 025d6e10, dev box, 2026-11-22: the load's server held
208 MB at rest, 166 MB of it from one cache — `campaign._module` kept every parsed file's syntax tree for the process's
life, about 140 MB for the order path's closure). What the digest needs of a module — its functions' names, what each
does to files, whom each calls, the path names each builds, its imports and calls — is kept; the trees are not."""
from __future__ import annotations

import ast
from pathlib import Path

from openinterests.execution import campaign

PKG = Path(campaign.__file__).resolve().parents[1]


def _nodes(value, seen=None):
    """Every syntax-tree node reachable from the cache's values."""
    seen = set() if seen is None else seen
    if id(value) in seen:
        return
    seen.add(id(value))
    if isinstance(value, ast.AST):
        yield value
    elif isinstance(value, dict):
        for k, v in value.items():
            yield from _nodes(k, seen)
            yield from _nodes(v, seen)
    elif isinstance(value, (list, tuple, set, frozenset)):
        for v in value:
            yield from _nodes(v, seen)


def _cold() -> None:
    """Every cache of the digest emptied: run after other tests in one process (CI), a warm cache reads nothing."""
    for cache in (campaign._MODULES, campaign._CALLS, campaign._WRITERS, campaign._CLOSURES):
        cache.clear()


def test_the_order_path_s_digest_keeps_no_syntax_tree():
    _cold()
    digest = campaign.closure_digest()
    assert digest and campaign._MODULES, "the digest read nothing"
    kept = sum(1 for _ in _nodes(campaign._MODULES))
    assert kept == 0, f"{kept} syntax-tree nodes kept by the digest's cache"


def test_the_digest_is_the_same_read_twice_and_from_a_cold_cache():
    first = campaign.closure_digest()
    _cold()
    assert campaign.closure_digest() == first
