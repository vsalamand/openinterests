#!/usr/bin/env python3
"""WHAT A PYTHON FILE IMPORTS OF THE CAPITAL, READ FROM ITS SYNTAX TREE (review 1 of the lighter delivery circuit,
2026-12-15: 56 files of src/ import orders/, execution/ or account/ and took the fast lane, their own path listed
nowhere).

    python3 scripts/capital_imports.py <repo> <served> <sha>

prints each `.py` file under src/ changed from `served` to `sha` that imports a module the capital list names
(deploy/capital-paths.txt, AS THE SERVED COMMIT LISTS IT), one line each, and exits 1; 0 when none; 2 when it cannot be
told (the list, the diff or a file unread, a file that does not parse): the full proof first then, never a guess.

The one rule for both readers of the lane: `scripts/deliver.py` (`needs_full`) imports this module, and
`deploy/mainnet-env.sh` (`local_holds`) runs the SERVED commit's copy of it, so a candidate never brings the rule that
judges it. `tests/conftest.py` reads the test files with the same functions (a test that imports the capital is never
quarantined). Only direct imports count: a module imported by a module of the capital is not."""
from __future__ import annotations

import ast
import fnmatch
import os
import subprocess
import sys

CAPITAL_LIST = "deploy/capital-paths.txt"


def entries(text: str) -> list:
    return [e.strip() for e in text.splitlines() if e.strip() and not e.strip().startswith("#")]


def in_capital(path: str, listed: list) -> bool:
    """The rule of `inside_list` in deploy/mainnet-env.sh: a line ending in `/` is a folder, `*` a pattern crossing `/`
    (fnmatch's, as a shell's `case`), any other line one file."""
    return any(fnmatch.fnmatchcase(path, e + "*" if e.endswith("/") else e) for e in listed)


def _package(path: str) -> list:
    """The package a file of src/ belongs to, as its parts (`src/openinterests/app/x.py` → openinterests, app)."""
    parts = path.split("/")
    if parts[:1] == ["src"]:
        parts = parts[1:]
    return parts[:-1]


def imported(source: str, path: str) -> set:
    """Every module name the file imports, relative imports resolved against its package; `from a import b` gives both
    `a` and `a.b` (b may be a module). Raises SyntaxError."""
    out = set()
    for node in ast.walk(ast.parse(source, filename=path)):
        if isinstance(node, ast.Import):
            out |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                pkg = _package(path)
                base = pkg[:len(pkg) - (node.level - 1)] if node.level - 1 <= len(pkg) else []
                mod = ".".join(base + ([node.module] if node.module else []))
            else:
                mod = node.module or ""
            if mod:
                out.add(mod)
            out |= {f"{mod}.{a.name}" if mod else a.name for a in node.names if a.name != "*"}
    return out


def paths_of(module: str) -> list:
    """The files a module name may be: under src/ for the product's package, else a file of the repository or of
    scripts/ (a script imported once scripts/ is on the path)."""
    rel = module.replace(".", "/")
    if module.split(".")[0] == "openinterests":
        return [f"src/{rel}.py", f"src/{rel}/__init__.py"]
    return [f"{rel}.py", f"scripts/{rel}.py"]


def capital_of(source: str, path: str, listed: list, also=frozenset()) -> list:
    """The capital files `source` imports: a path the list names, or one of `also`. A file that does not parse is
    capital (its own path returned)."""
    try:
        names = imported(source, path)
    except (SyntaxError, ValueError):
        return [path]
    return sorted({next(p for p in paths_of(m) if in_capital(p, listed) or p in also) for m in names
                   if any(in_capital(p, listed) or p in also for p in paths_of(m))})


def named_files(source: str) -> set:
    """The repository files a test names in a string (`_load("deliver.py")`, `ROOT / "deploy" / …` written whole):
    each string ending in `.py` or `.sh`, as written and under scripts/."""
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError):
        return set()
    out = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and node.value.endswith((".py", ".sh")) \
                and "\n" not in node.value and len(node.value) < 200:
            out |= {node.value, f"scripts/{node.value}"}
    return out


def _git(repo: str, *args) -> str:
    return subprocess.run([os.environ.get("GIT") or "git", "-C", repo, *args], capture_output=True, text=True,
                          check=True).stdout


def callers(repo: str, served: str, sha: str) -> list:
    """`["<file> imports <capital file>", …]` for the .py files under src/ changed from `served` to `sha`. Raises
    (subprocess.CalledProcessError, ValueError) when anything is unread."""
    listed = entries(_git(repo, "show", f"{served}:{CAPITAL_LIST}"))
    if not listed:
        raise ValueError(f"the served commit {served[:8]} lists no capital path ({CAPITAL_LIST})")
    changed = _git(repo, "-c", "core.quotepath=off", "diff", "--no-renames", "--diff-filter=d", "--name-only", served,
                   sha, "--", "src/").splitlines()
    out = []
    for p in changed:
        if not (p.startswith("src/") and p.endswith(".py")) or in_capital(p, listed):
            continue
        hits = capital_of(_git(repo, "show", f"{sha}:{p}"), p, listed)
        if hits:
            out.append(f"{p} imports {', '.join(hits[:3])}")
    return out


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 3:
        print(__doc__)
        return 2
    try:
        got = callers(*argv)
    except (subprocess.CalledProcessError, ValueError, OSError) as exc:
        print(f"unread: {exc}")
        return 2
    print("\n".join(got))
    return 1 if got else 0


if __name__ == "__main__":
    sys.exit(main())
