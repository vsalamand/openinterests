#!/usr/bin/env python3
"""REWRITE THE IMPORTS OF A BRANCH FOR STEP 4 OF THE CODE ORGANISATION (beta Mainnet mandate, rev. 3, §10.3 step 4;
the moves and their reasons: `docs/machine/ORG-STEP-4.md`).

Step 4 gives `openinterests.orders` (O4a) and `openinterests.account` (O4b) their modules, without changing them: whole modules
moved (`MOVES`), and the sizes and prices split out of `research/momentum_breakout/testnet.py` into
`openinterests.orders.sizing` (`SPLITS`). The mandate asks each move to hand a renaming script to the branches open
when it lands: after merging `main`, run this from the branch's root.

    python3 scripts/rename_imports_step4.py            # rewrites the tracked code in place, says what it changed
    python3 scripts/rename_imports_step4.py --check    # writes nothing; exits 1 if anything would change

What it rewrites, in every tracked `.py` file of `src/`, `scripts/`, `tests/` and `analysis/`:
- everything step 2's script rewrites (`scripts/rename_imports_step2.py`, whose machinery it reuses with this step's
  `MOVES`): the import statements naming a moved module, absolute or relative, and every other mention of its dotted
  name or of its file path;
- for a name split out of a module: `from …testnet import size_at, cycle` is split in two statements; a use through
  the module, `tn.size_at(…)`, becomes `sizing.size_at(…)`, with `from openinterests.orders import sizing` written
  beside each statement binding `tn`, and `tn` dropped from that statement when nothing else uses it; a dotted
  mention (`"openinterests.research.momentum_breakout.testnet.size_at"`) or a mention in a comment
  (`testnet.size_at`) follows.

It moves no file: git carries the moves when the branch merges `main`. A file the branch ADDED under an old name is
listed at the end, to move by hand; a `setattr(tn, "size_at", …)` is listed, to rewrite by hand (it would patch a
name nobody reads any more). A mutation of `scripts/mutate_execution.py` whose anchor moved keeps its old file: its
`--check` says which.
"""
from __future__ import annotations

import argparse
import ast
import importlib.util
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("_rename_step2_for_step4", ROOT / "scripts" / "rename_imports_step2.py")
base = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(base)

MB = "openinterests.research.momentum_breakout"
#: OLD DOTTED MODULE → NEW DOTTED MODULE: whole modules moved.
MOVES = {
    f"{MB}.quotes": "openinterests.orders.quotes",
    f"{MB}.entry_rr": "openinterests.orders.entry_rr",
    f"{MB}.moves": "openinterests.orders.moves",
    f"{MB}.prepared": "openinterests.orders.prepared",
    #: O4b: the account's own data — its Profile, its risk, its files, its history as Hyperliquid keeps it
    f"{MB}.profile": "openinterests.account.profile",
    f"{MB}.risk": "openinterests.account.risk",
    f"{MB}.account_files": "openinterests.account.files",
    f"{MB}.account_history": "openinterests.account.history",
}
#: OLD MODULE → (NEW MODULE, the names that moved to it): the module stays, with what was not moved.
SPLITS = {
    f"{MB}.testnet": ("openinterests.orders.sizing", frozenset({
        "MIN_NOTIONAL_USD", "UNDER_MINIMUM", "ROUNDS_TO_ZERO", "unsized", "TARGET_SHARE", "_step", "floor_size",
        "is_short", "max_price", "target_price", "stop_price", "order_limit", "ENTRY_MARGIN", "entry_limit",
        "short_order_limit", "short_entry_limit", "size_at", "_forced_size", "size_for", "allocated",
        "quantity_cap", "target_share"})),
}
#: THESE SCRIPTS AND THEIR TESTS name the old modules on purpose: never rewritten
EXEMPT = ("scripts/rename_imports_step4.py", "tests/test_rename_imports_step4.py",
          "scripts/rename_imports_step2.py", "tests/test_rename_imports_step2.py")

base.MOVES = MOVES
base.DATA_MOVES = {}
base.EXEMPT = EXEMPT


def _exists(mod: str) -> bool:
    """A module or package of the tree as it stands, or a module that moved (by its old name)."""
    if base.new_name(mod) is not None:
        return True
    at = ROOT / "src" / Path(*mod.split("."))
    return at.with_suffix(".py").is_file() or (at / "__init__.py").is_file()


def resolves_from(node: ast.ImportFrom, package: str) -> bool:
    """A relative import naming, from `package`, what exists there: its module, or each of its names as a module."""
    if not package:
        return False
    target = base._resolve(package, node.level, node.module)
    at = ROOT / "src" / Path(*target.split("."))
    if base.new_name(target) is not None or at.with_suffix(".py").is_file():
        return True                         # `from .x import name`: x is a module, its names are its own
    return (at / "__init__.py").is_file() and all(_exists(f"{target}.{a.name}") for a in node.names)


def reading_package(node: ast.ImportFrom, package: str, new_package: str) -> str:
    """The package a moved file's relative import is read against: the folder it left when the import names what is
    there (written before the move: a branch's code), else its new folder when it names what is there (written since,
    `from . import sizing`), else the folder it left."""
    if package == new_package or resolves_from(node, package) or not resolves_from(node, new_package):
        return package
    return new_package


_step2_rewrite_import = base.rewrite_import


def _rewrite_import(node, package: str, new_package: str) -> "list | None":
    if isinstance(node, ast.ImportFrom) and node.level and reading_package(node, package, new_package) != package:
        return None                         # written since the move, right from where the file is: kept
    return _step2_rewrite_import(node, package, new_package)


base.rewrite_import = _rewrite_import


def _packages(path: Path) -> "tuple[str, str]":
    """(the package the file's relative imports were written against, the one they resolve against now), as step 2."""
    mod, is_pkg = base.module_of(path)
    new_package = mod if is_pkg else mod.rpartition(".")[0]
    former = base.old_name(mod) if mod else None
    package = (former if is_pkg else former.rpartition(".")[0]) if former else new_package
    return package, new_package


def _char_col(line: str, col: int) -> int:
    """`ast` columns count UTF-8 bytes; the text counts characters."""
    return len(line.encode("utf-8")[:col].decode("utf-8"))


def _names(names: list) -> list:
    return [base._alias(a, a.asname or a.name) for a in names]


def _as_written(node: ast.ImportFrom, names: list) -> str:
    return base._from("." * node.level + (node.module or ""), names)


def split_pass(path: Path, src: str) -> str:
    """The text with every use of a split-out name rewritten to its new module (`SPLITS`)."""
    #: NO SPLIT MODULE NAMED IN THE TEXT, NOTHING TO REWRITE: each form it rewrites names the module (`…testnet`, `from .
    #: import testnet`, `testnet.size_at`) — the parse and the walks spared
    if not any(old.rsplit(".", 1)[1] in src for old in SPLITS):
        return src
    try:
        tree = ast.parse(src)
    except SyntaxError:
        return src
    package, new_package = _packages(path)
    lines = src.splitlines(keepends=True)
    edits = []                              # the statements: (line index, start char, end line index, end char, text)
    bindings = {}                           # local name → (old module, [statements binding it])
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            if node.level and not package:
                continue
            here = reading_package(node, package, new_package) if node.level else package
            target = node.module if node.level == 0 else base._resolve(here, node.level, node.module)
            if target in SPLITS:            # `from …testnet import size_at, cycle`
                new, moved = SPLITS[target]
                gone = [a for a in node.names if a.name in moved]
                if gone:
                    stmts = ([_as_written(node, _names([a for a in node.names if a.name not in moved]))]
                             if len(gone) < len(node.names) else []) + [base._from(new, _names(gone))]
                    edits.append(_statement(lines, node, stmts))
                continue
            for a in node.names:            # `from …momentum_breakout import testnet as tn`
                if target and f"{target}.{a.name}" in SPLITS:
                    bindings.setdefault(a.asname or a.name, (f"{target}.{a.name}", []))[1].append(node)
        elif isinstance(node, ast.Import):
            for a in node.names:
                if a.name in SPLITS and a.asname:
                    bindings.setdefault(a.asname, (a.name, []))[1].append(node)
    for local, (old, stmts) in bindings.items():
        new, moved = SPLITS[old]
        leaf = new.rsplit(".", 1)[1]
        uses = [n for n in ast.walk(tree) if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name)
                and n.value.id == local and n.attr in moved]
        if not uses:
            continue
        if any(isinstance(n, ast.Name) and n.id == leaf for n in ast.walk(tree)) or \
                any(isinstance(n, ast.alias) and (n.asname or n.name.split(".")[-1]) == leaf for n in ast.walk(tree)):
            raise SystemExit(f"{path}: `{leaf}` already names something here — rewrite `{local}.…` by hand")
        #: by line, never by column: inside an f-string, Python before 3.12 gives no column to trust
        names = "|".join(sorted({n.attr for n in uses}, key=len, reverse=True))
        for i in sorted({i for n in uses for i in range(n.lineno - 1, n.end_lineno)}):
            lines[i] = re.sub(r"(?<![\w.])" + re.escape(local) + r"\.(" + names + r")(?!\w)", leaf + r".\1", lines[i])
        used = {id(n.value) for n in uses}
        still = any(isinstance(n, ast.Name) and n.id == local and id(n) not in used for n in ast.walk(tree))
        parent, _ = new.rsplit(".", 1)
        for stmt in stmts:
            add = base._from(parent, [leaf])
            if still:
                out = [_text_of(lines, stmt), add]
            elif isinstance(stmt, ast.ImportFrom):
                rest = [a for a in stmt.names if (a.asname or a.name) != local]
                out = ([_as_written(stmt, _names(rest))] if rest else []) + [add]
            else:
                rest = [a for a in stmt.names if (a.asname or a.name) != local]
                out = ([f"import {', '.join(a.name + (f' as {a.asname}' if a.asname else '') for a in rest)}"]
                       if rest else []) + [add]
            edits.append(_statement(lines, stmt, out))
    for ls, cs, le, ce, text in sorted(edits, key=lambda e: (e[0], e[1]), reverse=True):
        head, tail = lines[ls][:cs], lines[le][ce:]
        lines[ls:le + 1] = [head + text + tail]
    return "".join(lines)


def _text_of(lines: list, node) -> str:
    """A statement as written, on one line when it held several."""
    first = lines[node.lineno - 1]
    text = "".join(lines[node.lineno - 1:node.end_lineno])
    text = text[_char_col(first, node.col_offset):]
    last = lines[node.end_lineno - 1]
    cut = len(text) - (len(last) - _char_col(last, node.end_col_offset))
    return " ".join(t.strip() for t in text[:cut].splitlines())


def _statement(lines: list, node, stmts: list) -> tuple:
    """The edit replacing a whole import statement with `stmts`, each on its own line at the statement's indent."""
    first, last = lines[node.lineno - 1], lines[node.end_lineno - 1]
    rest = last[_char_col(last, node.end_col_offset):].strip()
    if first[:_char_col(first, node.col_offset)].strip() or (rest and not rest.startswith("#")):
        raise SystemExit(f"{node.lineno}: an import sharing its line with other code — rewrite it by hand")
    indent = base._indent_of(first)
    body = "\n".join(base._wrap(s, indent) for s in stmts)[len(indent):]
    return (node.lineno - 1, _char_col(first, node.col_offset), node.end_lineno - 1,
            _char_col(last, node.end_col_offset), body)


def split_text(text: str) -> str:
    """A split-out name's other mentions: dotted (`openinterests…testnet.size_at`), or through the module's own
    name in a comment or a docstring (`testnet.size_at`)."""
    for old, (new, moved) in SPLITS.items():
        names = "|".join(sorted(moved, key=len, reverse=True))
        short_old, short_new = old.rsplit(".", 1)[1], new.rsplit(".", 1)[1]
        #: A NAME ABSENT FROM THE TEXT CANNOT MATCH: both patterns hold `testnet.` — the regex only where it is
        if short_old + "." not in text:
            continue
        text = re.sub(r"(?<![\w.])" + re.escape(old) + r"\.(" + names + r")(?!\w)", new + r".\1", text)
        text = re.sub(r"(?<![\w.])" + short_old + r"\.(" + names + r")(?!\w)", short_new + r".\1", text)
    return text


def stray_setattrs(path: Path, src: str) -> list:
    """`setattr(tn, "size_at", …)` on a module bound to a split one: it would patch a name nobody reads any more."""
    out = []
    for old, (_new, moved) in SPLITS.items():
        leaf = old.rsplit(".", 1)[1]
        for m in re.finditer(r"setattr\(\s*(\w+)\s*,\s*['\"](\w+)['\"]", src):
            if m.group(2) in moved and (m.group(1) in (leaf, "tn", "TN") or leaf in m.group(1)):
                out.append(f"{path.relative_to(ROOT)}:{src[:m.start()].count(chr(10)) + 1}: {m.group(0)}")
    return out


def rewrite_text(path: Path, src: str) -> str:
    """`src`, the text of the file at `path`, rewritten."""
    text = split_text(split_pass(path, src))
    got = base.rewrite(_TextPath(path, text))          # step 2's machinery, on the split text
    return text if got is None else got


def rewrite(path: Path) -> "str | None":
    """The file's new text, or None when nothing changes."""
    src = path.read_text(encoding="utf-8")
    out = rewrite_text(path, src)
    return out if out != src else None


class _TextPath:
    """A file's path whose text is given: step 2's `rewrite` reads it and resolves it, nothing else."""

    def __init__(self, path: Path, text: str):
        self._path, self._text = path, text

    def read_text(self, encoding: str = "utf-8") -> str:
        return self._text

    def resolve(self) -> Path:
        return self._path.resolve()

    def __str__(self) -> str:
        return str(self._path)


def tracked() -> list:
    return base.tracked()


def main(argv=None) -> int:
    if sys.version_info < (3, 12):
        #: the code is written for the VPS's Python: an older one cannot parse every file, and would skip it in silence
        raise SystemExit("run it with Python 3.12 or later (the VPS's): " + sys.version.split()[0] + " cannot parse "
                         "every file of the repository")
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--check", action="store_true", help="write nothing; exit 1 if a file would change")
    ap.add_argument("paths", nargs="*", help="files to rewrite (default: the tracked code)")
    args = ap.parse_args(argv)
    files = [Path(p).resolve() for p in args.paths] or tracked()
    exempt = {ROOT / e for e in EXEMPT}
    changed, strays = [], []
    for f in files:
        if f in exempt or not f.is_file():
            continue
        new = rewrite(f)
        strays += stray_setattrs(f, new if new is not None else f.read_text(encoding="utf-8"))
        if new is None:
            continue
        changed.append(str(f.relative_to(ROOT)))
        if not args.check:
            f.write_text(new, encoding="utf-8")
    print(("would rewrite" if args.check else "rewrote"), len(changed), "file(s)")
    for c in changed:
        print("  ", c)
    left = base.stranded()
    if left:
        print("still under a moved module's old place — move by hand:")
        for x in left:
            print("  ", x)
    if strays:
        print("a setattr on a split module's moved name — rewrite by hand:")
        for x in strays:
            print("  ", x)
    return 1 if (args.check and changed) or left or strays else 0


if __name__ == "__main__":
    sys.exit(main())
