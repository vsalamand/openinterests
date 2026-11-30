#!/usr/bin/env python3
"""REWRITE THE IMPORTS OF A BRANCH FOR STEP 2 OF THE CODE ORGANISATION (beta Mainnet mandate, rev. 3, §10.3 step 2;
the moves and their reasons: `docs/machine/ORG-STEP-2.md`).

Step 2 moved, without changing them, the market-data modules into `openinterests.market` and the paper pilot's
simulation modules into `openinterests.simulation`. The mandate asks each move to hand a renaming script to the
branches open when it lands: after merging `main`, run this from the branch's root.

    python3 scripts/rename_imports_step2.py            # rewrites the tracked code in place, says what it changed
    python3 scripts/rename_imports_step2.py --check    # writes nothing; exits 1 if anything would change

What it rewrites, in every tracked `.py` file of `src/`, `scripts/`, `tests/` and `analysis/`:
- the import statements naming a moved module, absolute or relative, including `from pkg import a, b` where only
  some of the names moved (the statement is split) and the relative imports of a moved file that no longer resolve
  from its new folder (they become absolute);
- every other mention of a moved module's dotted name (`monkeypatch.setattr("openinterests.research.spot.lists.X")`)
  and of its file path (`research/spot/lists.py`, with or without `src/openinterests/`).

It moves no file: git carries the moves when the branch merges `main`. A file the branch ADDED under an old folder
(a new `research/spot/x.py`) is listed at the end, to move by hand. A bare file name joined to a folder
(`MB / "capture.py"`) is not recognised; the suite says it.
"""
from __future__ import annotations

import argparse
import ast
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PKG = "openinterests"

#: OLD DOTTED MODULE → NEW DOTTED MODULE. A package's entry covers its submodules (`research.spot.lists`).
MOVES = {
    "openinterests.research.momentum_breakout.capture": "openinterests.market.capture",
    "openinterests.research.momentum_breakout.ws": "openinterests.market.ws",
    "openinterests.research.momentum_breakout.volume": "openinterests.market.volume",
    "openinterests.research.paper.market": "openinterests.market.hl_info",
    "openinterests.research.strategies.daily_cache": "openinterests.market.daily_cache",
    "openinterests.research.strategies.markets_facts": "openinterests.market.markets_facts",
    "openinterests.research.strategies.markets_sources": "openinterests.market.markets_sources",
    "openinterests.research.strategies.binance": "openinterests.market.binance",
    "openinterests.research.spot": "openinterests.market.spot",
    "openinterests.research.paper.derive": "openinterests.simulation.derive",
    "openinterests.research.paper.engine": "openinterests.simulation.engine",
    "openinterests.research.paper.fixtures": "openinterests.simulation.fixtures",
    "openinterests.research.paper.strategy_ema": "openinterests.simulation.strategy_ema",
}
#: The versioned data that moved beside its module.
DATA_MOVES = {
    "research/strategies/binance_usdm.json": "market/binance_usdm.json",
}
DIRS = ("src", "scripts", "tests", "analysis")


def new_name(mod: str) -> "str | None":
    """The module's new dotted name, or None when it did not move."""
    for old, new in MOVES.items():
        if mod == old or mod.startswith(old + "."):
            return new + mod[len(old):]
    return None


def old_name(mod: str) -> "str | None":
    """The module's former dotted name, when `mod` is a module that moved (or lies inside a moved package)."""
    for old, new in MOVES.items():
        if mod == new or mod.startswith(new + "."):
            return old + mod[len(new):]
    return None


def _path_of(mod: str, is_pkg: bool = False) -> str:
    """`openinterests.research.spot.lists` → `research/spot/lists.py` (a package: its folder, `research/spot/`)."""
    rel = mod.split(".")[1:]
    return "/".join(rel) + ("/" if is_pkg else ".py")


_PATH_MOVES: dict = {}


def path_moves() -> list:
    """(old path, new path) under `src/openinterests/`, longest first so a file wins over its folder. Read once per table
    (a run over the whole tree asks it for each file)."""
    key = (tuple(MOVES.items()), tuple(DATA_MOVES.items()))
    if key not in _PATH_MOVES:
        _PATH_MOVES[key] = _path_moves()
    return list(_PATH_MOVES[key])


def _path_moves() -> list:
    out = []
    for old, new in MOVES.items():
        pkg_dir = ROOT / "src" / Path(*old.split(".")) / "__init__.py"
        new_dir = ROOT / "src" / Path(*new.split(".")) / "__init__.py"
        if pkg_dir.is_file() or new_dir.is_file():
            out.append((_path_of(old, True), _path_of(new, True)))
        else:
            out.append((_path_of(old), _path_of(new)))
    out += list(DATA_MOVES.items())
    return sorted(out, key=lambda p: -len(p[0]))


def module_of(path: Path) -> "tuple[str, bool]":
    """The dotted module of a file under `src/` (`openinterests.market.capture`), and whether it is a package's
    `__init__`; ("", False) outside the package."""
    try:
        rel = path.resolve().relative_to(ROOT / "src")
    except ValueError:
        return "", False
    parts = list(rel.with_suffix("").parts)
    if not parts or parts[0] != PKG:
        return "", False
    if parts[-1] == "__init__":
        return ".".join(parts[:-1]), True
    return ".".join(parts), False


def _is_module(mod: str) -> bool:
    """A module or package of the tree as it stands now, or a module that moved (named by its old or new name)."""
    if new_name(mod) is not None or old_name(mod) is not None:
        return True
    base = ROOT / "src" / Path(*mod.split("."))
    return base.with_suffix(".py").is_file() or (base / "__init__.py").is_file()


def _resolve(package: str, level: int, module: "str | None") -> str:
    parts = package.split(".")
    if level - 1:
        parts = parts[:len(parts) - (level - 1)]
    return ".".join(parts + ([module] if module else []))


def _alias(a: ast.alias, local: str) -> str:
    """`name` or `name as alias`, keeping the name the code already uses."""
    return a.name if local == a.name else f"{a.name} as {local}"


def _from(module: str, names: list) -> str:
    return f"from {module} import {', '.join(names)}"


def rewrite_import(node, package: str, new_package: str) -> "list | None":
    """The statement(s) replacing an import, or None when it stays as written.

    `package` is the package the file's relative imports were written against (a moved file: its OLD package);
    `new_package` the one they resolve against now."""
    if isinstance(node, ast.Import):
        out, changed = [], False
        for a in node.names:
            nn = new_name(a.name)
            changed = changed or nn is not None
            # `import openinterests.research.spot.lists` binds `openinterests`: its dotted uses are rewritten as text
            out.append(f"import {nn or a.name}" + (f" as {a.asname}" if a.asname else ""))
        return out if changed else None
    target = node.module if node.level == 0 else _resolve(package, node.level, node.module)
    if not target or not target.startswith(PKG):
        return None
    groups: dict = {}                       # the module each name now comes from → the names, as written
    renamed = False                         # a name's own text changed (a module renamed on its move)
    for a in node.names:
        local = a.asname or a.name
        sub = f"{target}.{a.name}"
        moved_sub = new_name(sub) if a.name != "*" and _is_module(sub) else None
        if moved_sub is not None:           # `from pkg import mod`, the module moved
            key, leaf = moved_sub.rsplit(".", 1)
            text = leaf if leaf == local else f"{leaf} as {local}"
            renamed = renamed or leaf != a.name
        else:                               # an attribute, or a module that did not move: it follows its package
            key, text = (new_name(target) or target), _alias(a, local)
        groups.setdefault(key, []).append(text)
    if node.level:
        # relative: kept as written when it still names the same modules from where the file now is
        if not renamed and list(groups) == [_resolve(new_package, node.level, node.module)]:
            return None
    elif list(groups) == [target]:
        return None
    return [_from(k, v) for k, v in groups.items()]


def _indent_of(line: str) -> str:
    return line[:len(line) - len(line.lstrip())]


def _wrap(stmt: str, indent: str, width: int = 120) -> str:
    line = indent + stmt
    if len(line) <= width or " import " not in stmt:
        return line
    head, names = stmt.split(" import ", 1)
    pad = indent + " " * len(head + " import (")
    rows, cur = [], ""
    for n in names.split(", "):
        piece = (cur + ", " + n) if cur else n
        if len(pad) + len(piece) + 2 > width and cur:
            rows.append(cur + ",")
            cur = n
        else:
            cur = piece
    rows.append(cur + ")")
    return "\n".join([f"{indent}{head} import ({rows[0]}"] + [pad + r for r in rows[1:]])


def text_moves(text: str) -> str:
    """Every other mention of a moved module: an import written in a string (code a test writes to a file), its
    dotted name, its path under the package."""
    def _in_string(m):
        moved = new_name(f"{m.group(1)}.{m.group(2)}")
        if moved is None:
            return m.group(0)
        parent, leaf = moved.rsplit(".", 1)
        local = m.group(3) or (f" as {m.group(2)}" if leaf != m.group(2) else "")
        return f"from {parent} import {leaf}{local}"
    text = re.sub(r"from (openinterests(?:\.\w+)+) import (\w+)( as \w+)?(?![\w,])", _in_string, text)
    #: A NAME ABSENT FROM THE TEXT CANNOT MATCH: the plain search first, the regex (slow on a large file) only where it is
    for old in sorted(MOVES, key=len, reverse=True):
        if old in text:
            text = re.sub(r"(?<![\w.])" + re.escape(old) + r"(?!\w)", MOVES[old], text)
    for old, new in path_moves():
        if old in text:
            text = re.sub(r"(?<![\w.])" + re.escape(old) + ("" if old.endswith("/") else r"(?!\w)"), new, text)
    return text


def rewrite(path: Path) -> "str | None":
    """The file's new text, or None when nothing changes."""
    src = path.read_text(encoding="utf-8")
    try:
        tree = ast.parse(src)
    except SyntaxError:
        return None
    mod, is_pkg = module_of(path)
    new_package = mod if is_pkg else mod.rpartition(".")[0]
    former = old_name(mod) if mod else None
    package = (former if is_pkg else former.rpartition(".")[0]) if former else new_package
    lines = src.splitlines(keepends=True)
    edits = []
    for node in ast.walk(tree):
        if not isinstance(node, (ast.Import, ast.ImportFrom)):
            continue
        if not package and isinstance(node, ast.ImportFrom) and node.level:
            continue
        stmts = rewrite_import(node, package, new_package)
        if stmts is None:
            continue
        first, last = lines[node.lineno - 1], lines[node.end_lineno - 1]
        rest = last.encode()[node.end_col_offset:].decode().strip()
        if first[:node.col_offset].strip() or (rest and not rest.startswith("#")):
            raise SystemExit(f"{path}:{node.lineno}: an import sharing its line with other code — rewrite it by hand")
        indent = _indent_of(first)
        inner = [ln.strip() for ln in lines[node.lineno - 1:node.end_lineno - 1] if "#" in ln]
        kept = [indent + ln[ln.index("#"):] + "\n" for ln in inner]       # a comment inside the statement: above it
        body = "\n".join(_wrap(s, indent) + ("  " + rest if rest else "") for s in stmts) + "\n"
        edits.append((node.lineno - 1, node.end_lineno, "".join(kept) + body))
    for start, end, body in sorted(edits, reverse=True):
        lines[start:end] = [body]
    out = text_moves("".join(lines))
    return out if out != src else None


#: THIS SCRIPT AND ITS TEST name the old modules on purpose: never rewritten
EXEMPT = ("scripts/rename_imports_step2.py", "tests/test_rename_imports_step2.py")


def tracked() -> list:
    """The tracked code, this script and its test aside."""
    r = subprocess.run(["git", "ls-files", "--", *DIRS], cwd=ROOT, capture_output=True, text=True, check=True)
    return [ROOT / p for p in r.stdout.splitlines() if p.endswith(".py") and p not in EXEMPT]


def stranded() -> list:
    """Files still under a moved module's old folder or name: added by the branch after the move."""
    out = []
    for old, _ in path_moves():
        p = ROOT / "src" / PKG / old
        if old.endswith("/") and p.is_dir():
            out += [str(f.relative_to(ROOT)) for f in sorted(p.rglob("*")) if f.is_file() and "__pycache__" not in f.parts]
        elif p.is_file():
            out.append(str(p.relative_to(ROOT)))
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--check", action="store_true", help="write nothing; exit 1 if a file would change")
    ap.add_argument("paths", nargs="*", help="files to rewrite (default: the tracked code)")
    args = ap.parse_args(argv)
    files = [Path(p).resolve() for p in args.paths] or tracked()
    exempt = {ROOT / e for e in EXEMPT}
    changed = []
    for f in files:
        if f in exempt or not f.is_file():
            continue
        new = rewrite(f)
        if new is None:
            continue
        changed.append(str(f.relative_to(ROOT)))
        if not args.check:
            f.write_text(new, encoding="utf-8")
    print(("would rewrite" if args.check else "rewrote"), len(changed), "file(s)")
    for c in changed:
        print("  ", c)
    left = stranded()
    if left:
        print("still under a moved module's old place — move by hand:")
        for x in left:
            print("  ", x)
    return 1 if (args.check and changed) or left else 0


if __name__ == "__main__":
    sys.exit(main())
