#!/usr/bin/env python3
"""TARGETED TESTS ON THIS MAC, NEVER THE WHOLE SUITE (Vincent, 2026-11-21: « Ne systématise pas les parcours complets sur
mon Mac avant chaque poussée : conserve les tests locaux ciblés, à un processus en priorité basse, et les parcours
complets en CI » ; « Ne reporte pas la consommation sur des suites complètes systématiques sur mon Mac ou sur le VPS »).

    python3 scripts/local_tests.py [--base origin/main] [--since <commit>] [--journeys] [--repin | --references] [--dry]
                                   [-- <extra args>]

The tests a change concerns: the test files it changes, those that import a source module it changes
(`openinterests.a.b.c`, or `from openinterests.a.b import c`), and those importing it through the helpers of
`tests/` that are no test module, at any depth (`scripts/ci_select.py`'s import graph, read by Python 3.12: the Mac's
`python3` runs this script again under it). Supplement the selection with named tests when the change calls for them.
`--journeys` adds browser tests (`-m journey`, `-m render`); the command reports journeys left out.
`--repin` rewrites the pinned references with EVERY reference test (`references`,
`OI_UX_GOLDENS=write`), never only those a change concerns, and lists the pinned pages it rewrote: one re-pin shows
every page that changes — the step before `scripts/name_validation.py`. `--references` runs them all the same way, lists
the pinned pages that differ, then puts every fixture back as it was: THE COMMAND BEFORE ANY VALIDATION QUESTION
(skill `qualite`, « Avant de présenter à Vincent — la liste », `ecrans`; Vincent, 2026-11-25). One process,
`nice -n 19`; the complete Mainnet proof runs on demand. The test files the change itself changes run whole, their
journeys included. Green on the whole selection (no extra arguments), the tree run is stamped under `STAMPS`: the push
guard (`scripts/push_guard.py`) lets only a stamped tree be pushed.

A CHANGED PINNED REFERENCE (`tests/fixtures/**`) plays every reference test and the harness that guards them, as CI
does (an audit, 2026-12-06: a branch touching only references selected 0 test and was stamped).

THE STAMP SAYS WHAT IT PROVES (audit of 2026-12-06: a commit naming Vincent's words in `VALIDATED.json` replayed the
branch's whole selection, 18 min 49 s on #1634): a JSON receipt — the tree, the base, the files green on it (`files`,
those run with their journeys `whole`), `journeys`, the bytes of what decides the selection (`selector`) and the
environment the run used (`env`, read by a preflight before any test). A later run REUSES a file green on the tree of
`HEAD` or `HEAD^` (or `--since <commit>`) only when nothing the tree changed since can reach it: no changed path the
selection ties to it (`concerned`), none it imports at any depth, none it names, and it lists no directory. It plays the
rest of what `base...HEAD` requires. ANY UNKNOWN PLAYS THE WHOLE SELECTION, its reason said: no receipt or one in the old
(empty) format, another selector or environment, a changed path no test is tied to, a rule of every test touched
(`conftest.py`, `pyproject.toml`, `uv.lock`, `.github/`), a helper of `tests/` or a non-Python source changed, a Python
file removed, extra arguments. The merge guard and the complete Mainnet proof on the exact merged SHA do not read it.

THE PREFLIGHT (seconds, before any test): the interpreter, pytest, Playwright and Pillow of the run's own environment
(`uv run --with …`, as CI's proof installs them), the package importable, Chromium launched. A browser test skips without
Playwright: a missing browser would be stamped green, so the preflight refuses (exit 2) instead. The versions are not
pinned, as the proof's are not: a new release uv resolves (pytest, Playwright, any installed distribution) changes `env`
and the next run plays the whole selection once, the keys that changed said — kept, never pinned apart from the proof.
A stamp folder this run cannot write (Codex's `workspace-write` sandbox) is said before the tests; green, the run then
exits 1, not stamped.

WHERE IT RUNS: this Mac, the merge machine (`UV` is its uv; the stamps the push guard reads are its own). Elsewhere the
preflight refuses: no uv there.

Exit: pytest's; 0 when nothing is concerned and nothing under `src/` or `tests/` changed, 1 when something there did and
no test is tied to it (never stamped); 2 when git or the preflight fails; with `--references`, 1 when a pinned page
differs."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UV = Path.home() / "Library/Python/3.9/bin/uv"
#: THE TREES THAT PASSED, read by the push guard (`scripts/push_guard.py`)
STAMPS = Path.home() / ".cache" / "openinterests" / "local-green"
#: THE TESTS THAT READ THE PINNED REFERENCES (`tests/fixtures/**`): what a re-pin rewrites
REFERENCES = ("tests/test_asset_page_references.py", "tests/test_momentum_web_contract.py", "tests/test_parcours_common.py",
              "tests/test_strategies_ideas_references.py", "tests/test_trade_ideas_references.py",
              "tests/test_momentum_ux_contract.py", "tests/test_prepared_entry_ux_references.py",
              "tests/test_four_journeys_references.py", "tests/test_ux_coverage.py", "tests/test_asset_page_common.py",
              "tests/test_after_fill_references.py", "tests/test_roles_references.py")
#: A TEST THAT PINS A REFERENCE through a pin helper (`tests.test_parcours_common.pinned`, the Telegram texts' `pinned`)
PINS = re.compile(r"^from tests(?:\.test_\w+)? import [^\n]*\bpinned\w*\b", re.M)
#: A TEST THAT WRITES ITS OWN PINNED REFERENCE on a re-pin (`OI_UX_GOLDENS=write`), through a helper of its own
GOLDENS = re.compile(r"""environ\.get\(["']OI_UX_GOLDENS["']\)""")
#: WHERE THE PINNED REFERENCES LIVE
FIXTURES = ROOT / "tests" / "fixtures"
#: A TEST MODULE ANOTHER IMPORTS:`from tests import test_x`, `from tests.test_x import …`, `import tests.test_x`
HELPER = re.compile(r"^(?:from tests import ([\w, ]+)|from tests\.(test_\w+) import|import tests\.(test_\w+))", re.M)
#: WHAT A CHANGED PINNED REFERENCE ALSO PLAYS, beside every reference test (`scripts/ci_select.py` plays them all): the
#: harness that guards the validated references, the naming of Vincent's words, the capture of the pinned pages
REFERENCE_GUARDS = ("tests/test_harness_rules.py", "tests/test_name_validation.py", "tests/test_capture_screens.py")
#: WHAT DECIDES WHAT A RUN PROVES: a receipt made under other bytes of these reuses nothing
SELECTOR = ("scripts/local_tests.py", "scripts/ci_select.py", "tests/conftest.py", "pyproject.toml", "uv.lock")
#: A CHANGE HERE RULES EVERY TEST: it reuses nothing
EVERY = re.compile(r"^((.+/)?conftest\.py|pyproject\.toml|uv\.lock|\.github/)")
#: A TEST THAT LISTS A DIRECTORY reads files no name ties to it: never reused
ENUMERATES = re.compile(r"\.r?glob\(|\bos\.walk\(|\.iterdir\(|\bos\.listdir\(|\bos\.scandir\(|ls-files")
#: A LISTING OF A TEMPORARY DIRECTORY reads no file of the repository
TEMPORARY = re.compile(r"\btmp_path\b|\btmpdir\b|\btmp\b|TemporaryDirectory")
#: THE RUN'S OWN ENVIRONMENT, as CI's proof installs it (`browser-nightly.yml`): never what a `.venv` happens to hold — a
#: fresh worktree's lacks Playwright, and its browser tests skip
WITH = ("--with", "pytest", "--with", "pyyaml", "--with", "playwright", "--with", "pillow")
#: THE PREFLIGHT, run in that environment: what the receipt records, and Chromium launched
PROBE = r"""
import hashlib, importlib.metadata as m, json, os, sys
out = {"python": sys.version.split()[0]}
for d in ("pytest", "pyyaml", "playwright", "pillow"):
    try:
        out[d] = m.version(d)
    except m.PackageNotFoundError:
        out[d] = None
out["packages"] = hashlib.sha256("\n".join(sorted(
    f"{(x.metadata['Name'] or '').lower()}=={x.version}" for x in m.distributions())).encode()).hexdigest()
out["vars"] = hashlib.sha256(json.dumps(sorted((k, v) for k, v in os.environ.items()
                                               if k.startswith(("OI_", "PYTEST", "PLAYWRIGHT")))).encode()).hexdigest()
problems = []
try:
    import openinterests, pytest, yaml
except Exception as e:
    problems.append(f"import: {type(e).__name__}: {e}")
out["chromium"] = None
try:
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        out["chromium"] = p.chromium.executable_path
        p.chromium.launch().close()
except Exception as e:
    problems.append(f"Chromium: {type(e).__name__}: {str(e).splitlines()[0] if str(e) else ''}")
print(json.dumps({"env": out, "problems": problems}))
"""


class Preflight(Exception):
    """The run's environment cannot prove anything: said before any test."""


def preflight() -> dict:
    """THE ENVIRONMENT THE RUN WILL USE, read before any test (seconds): the versions the receipt records; raises
    `Preflight` when uv is missing, the package does not import, or Chromium does not launch."""
    if not UV.exists():
        raise Preflight(f"uv not found at {UV}")
    got = subprocess.run(["nice", "-n", "19", str(UV), "run", "--python", "3.12", *WITH, "python", "-c", PROBE],
                         cwd=ROOT, capture_output=True, text=True)
    try:
        said = json.loads(got.stdout.strip().splitlines()[-1])
        env, problems = said["env"], said["problems"]
    except (IndexError, ValueError, KeyError, TypeError):
        raise Preflight(f"the environment did not answer (exit {got.returncode}): "
                        f"{(got.stderr or got.stdout).strip()[-400:]}") from None
    if problems:
        raise Preflight("; ".join(problems) + " — `uv run --with playwright python -m playwright install chromium`"
                        " installs the browser the run's Playwright expects")
    return env


def references(tests_dir: "Path | None" = None) -> list:
    """EVERY TEST THAT READS A PINNED REFERENCE: `REFERENCES`, every `test_*reference*.py`, every test that imports a pin
    helper (`pinned`) or writes its own reference (`OI_UX_GOLDENS`) — the list cannot forget one (a red CI, 2026-11-25:
    two references outside it)."""
    tests_dir = tests_dir or ROOT / "tests"
    found = set()
    for f in tests_dir.glob("test_*.py"):
        text = f.read_text(errors="replace")
        if "reference" in f.name or PINS.search(text) or GOLDENS.search(text):
            found.add(f"tests/{f.name}")
    return sorted(found | {f for f in REFERENCES if (tests_dir.parent / f).exists()})


def snapshot(root: Path = FIXTURES) -> dict:
    """Every file under `root`, its bytes."""
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in sorted(root.rglob("*")) if p.is_file()}


def differing(before: dict, root: Path = FIXTURES) -> list:
    """The files under `root` changed, added or removed since `before`."""
    after = snapshot(root)
    return sorted(k for k in before.keys() | after.keys() if before.get(k) != after.get(k))


def restore(before: dict, root: Path = FIXTURES) -> None:
    """`root` put back as `before`: each file changed or removed written again, each one added removed."""
    for k in differing(before, root):
        p = root / k
        if k in before:
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(before[k])
        else:
            p.unlink()


def pinned_pages(run, files: list, *, keep: bool, root: "Path | None" = None) -> tuple:
    """`(pytest's exit, the pinned pages that differ)`: every reference test run once with `OI_UX_GOLDENS=write`
    (`run(files, env)`), what it wrote read against the fixtures as they were. `keep` (a re-pin) leaves them written;
    otherwise (`--references`) every fixture is put back, whatever became of the run (interrupted included)."""
    root = root or FIXTURES
    before = snapshot(root)
    try:
        code = run(files, dict(os.environ, OI_UX_GOLDENS="write"))
        return code, differing(before, root)
    finally:
        if not keep:
            restore(before, root)


def _helpers(f: Path, tests_dir: Path) -> set:
    """The test modules `f` imports, at any depth (itself left out)."""
    seen, todo = set(), [f]
    while todo:
        for m in HELPER.finditer(todo.pop().read_text(errors="replace")):
            names = [n.strip().split(" as ")[0] for n in (m.group(1) or "").split(",")] + [m.group(2), m.group(3)]
            for n in names:
                p = tests_dir / f"{n}.py" if n and n.startswith("test_") else None
                if p is not None and p.exists() and p not in seen and p != f:
                    seen.add(p)
                    todo.append(p)
    return seen


def changed(base: str) -> list:
    """The paths the branch and the working tree change against `base`, new files included."""
    git = ("git", "-C", str(ROOT))
    commit = subprocess.run([*git, "rev-parse", "--verify", "--end-of-options", f"{base}^{{commit}}"],
                            check=True, capture_output=True, text=True).stdout.strip()
    diff = ("diff", "--no-renames", "--name-only", "-z")
    out = set()
    for args in ((*diff, f"{commit}...HEAD", "--"), (*diff, "--"), (*diff, "--cached", "--"),
                 ("ls-files", "--others", "--exclude-standard", "-z", "--")):
        got = subprocess.run([*git, *args], check=True, capture_output=True)
        out.update(os.fsdecode(path) for path in got.stdout.split(b"\0") if path)
    return sorted(out)


def graph_of(root: "Path | None" = None):
    """`scripts/ci_select.py`'s import graph of the repository at `root`, read by Python 3.12."""
    #: THE GRAPH IS READ AS CI READS IT: an older Python reads 3.12's syntax as unreadable files, their imports lost
    if sys.version_info < (3, 12):
        raise SystemExit("local tests: Python 3.12 reads the graph, as CI does — run `python3 scripts/local_tests.py`")
    import ci_select                                        # here, not above: ci_select imports this module
    return ci_select.Graph(root or ROOT)


def graphed(paths: list, root: "Path | None" = None, graph=None) -> set:
    """THE TEST FILES IMPORTING A CHANGED FILE THROUGH THE HELPERS OF `tests/` THAT ARE NO TEST MODULE (scenes, doubles,
    ports), at any depth, read on `scripts/ci_select.py`'s import graph: a red proof, 2026-12-01 (#1612 at 58021c7a) —
    `tests/test_entry_choice_page.py` renders its pages through `tests/journey_scene.py`, which imports
    `openinterests.market.chart`; the direct rule never picked it. Not CI's whole selection (its package rule, its
    names read in the tests' text): 404 files and 33 minutes here for `chart.py`, where an ordinary change gets a first
    result in under ten (discovery 79). Review the local selection against the diff."""
    root = root or ROOT
    graph = graph or graph_of(root)
    import ci_select

    def helper(f: str) -> bool:
        return f.startswith("tests/") and not ci_select.TEST_FILE.match(f)
    picked = set()
    for p in paths:
        picked |= {t for t in graph._upward({p}, helper) if ci_select.TEST_FILE.match(t) and (root / t).exists()}
    return picked


def concerned(paths: list, tests_dir: "Path | None" = None, graph=None) -> list:
    """The test files these paths concern: those changed, and those importing a changed source module — a test that
    pins a reference (`references`) also through the test modules it imports, at any depth: a reference renders its
    page through another test's scene (a red CI, 2026-11-25). In this repository (`tests_dir` left out), at least what
    the test files reaching a changed file through the helpers of `tests/` (`graphed`). A changed pinned reference
    (`tests/fixtures/**`): every reference test and `REFERENCE_GUARDS`, as CI plays them."""
    picked = set() if tests_dir else graphed(paths, graph=graph)
    tests_dir = tests_dir or ROOT / "tests"
    picked |= {p for p in paths if re.fullmatch(r"tests/test_[^/]+\.py", p) and (ROOT / p).exists()}
    if any(p.startswith("tests/fixtures/") for p in paths):
        picked |= set(references(tests_dir)) | {g for g in REFERENCE_GUARDS if (tests_dir.parent / g).exists()}
    #: A FILE OUTSIDE `src/` IS READ BY NAME, NOT IMPORTED (a red CI, 2026-11-30: a `docs/BRIQUES.md` row failed
    #: `test_briques_registry.py`, which the targeted run never picked): the tests naming its file in a string, and,
    #: for a script, those importing it by its module name
    named = []
    for p in paths:
        if p.startswith("src/") or (p.startswith("tests/") and (p.endswith(".py") or p.startswith("tests/fixtures/"))):
            continue
        name = Path(p).name
        named.append(re.compile(rf"""["']{re.escape(name)}["']"""))
        if p.startswith("scripts/") and name.endswith(".py"):
            stem = re.escape(name[:-3])
            named.append(re.compile(rf"^\s*(import {stem}\b|from {stem} import )", re.M))
    if named:
        for f in sorted(tests_dir.glob("test_*.py")):
            text = f.read_text(errors="replace")
            if any(r.search(text) for r in named):
                picked.add(f"tests/{f.name}")
    patterns = []
    for p in paths:
        m = re.fullmatch(r"src/(openinterests/.+)\.py", p)
        if not m:
            continue
        dotted = m.group(1).replace("/", ".").removesuffix(".__init__")
        package, _, name = dotted.rpartition(".")
        patterns.append(re.compile(rf"\b{re.escape(dotted)}\b|from {re.escape(package)} import [^\n]*\b{re.escape(name)}\b"))
    if patterns:
        for f in sorted(tests_dir.glob("test_*.py")):
            text = f.read_text(errors="replace")
            if any(r.search(text) for r in patterns):
                picked.add(f"tests/{f.name}")
        for ref in references(tests_dir):
            f = tests_dir / Path(ref).name
            if ref not in picked and f.exists() and any(
                    r.search(h.read_text(errors="replace")) for h in _helpers(f, tests_dir) for r in patterns):
                picked.add(ref)
    return sorted(picked)


#: A TEST FILE HOLDING BROWSER TESTS: a journey, or a render
BROWSER = re.compile(r"\bmark\.(?:journey|render)\b")


def omitted_browser_tests(files: list, paths: list) -> list:
    """Selected journey and render files omitted by default. Changed test files run whole."""
    return [f for f in files if f not in paths and (ROOT / f).is_file()
            and BROWSER.search((ROOT / f).read_text(errors="replace"))]


def command(files: list, *, journeys: bool, extra: list) -> list:
    marks = "not sdk_contract and not retired" + ("" if journeys else " and not render and not journey")
    return ["nice", "-n", "19", str(UV), "run", "--python", "3.12", *WITH,
            "python", "-m", "pytest", *files, "-q", "-p", "no:cacheprovider", "-m", marks, *extra]


def pytest_run(cmd: list, env: dict) -> int:
    return subprocess.run(cmd, cwd=ROOT, env=env).returncode


def tree(root: "Path | None" = None) -> "str | None":
    """The git tree of the working tree as it stands — tracked changes and new files, ignored ones left out: the tree a
    commit of everything here would carry, the name of its stamp (`scripts/push_guard.py`)."""
    root = root or ROOT
    with tempfile.TemporaryDirectory() as d:
        env = {**os.environ, "GIT_INDEX_FILE": str(Path(d) / "index")}
        for args in (["read-tree", "HEAD"], ["add", "-A"]):
            if subprocess.run(["git", "-C", str(root), *args], env=env, capture_output=True).returncode:
                return None
        got = subprocess.run(["git", "-C", str(root), "write-tree"], env=env, capture_output=True, text=True)
        return got.stdout.strip() if got.returncode == 0 else None


def stamp(name: "str | None", stamps: "Path | None" = None, receipt: "dict | None" = None) -> None:
    """The tree that passed, named for the push guard, holding its receipt (what it proves)."""
    stamps = stamps or STAMPS
    if name:
        stamps.mkdir(parents=True, exist_ok=True)
        part = stamps / f".{name}.{os.getpid()}"
        part.write_text(json.dumps(receipt or {}, sort_keys=True) + "\n")
        part.replace(stamps / name)


def unwritable(stamps: "Path | None" = None) -> str:
    """Why the stamp folder cannot be written here, or '' (Codex's `workspace-write` sandbox refuses it, read on
    2026-12-06: « Operation not permitted »)."""
    stamps = stamps or STAMPS
    try:
        stamps.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=stamps, prefix=".probe."):
            pass
    except OSError as error:
        return f"{stamps} is not writable here ({error.strerror or error})"
    return ""


def receipt_of(name: str, stamps: "Path | None" = None) -> "tuple[dict | None, str]":
    """`(receipt, '')` for the tree `name`, or `(None, why it proves nothing)`: absent, unreadable, the old empty
    format, another tree."""
    p = (stamps or STAMPS) / name
    try:
        text = p.read_text()
    except FileNotFoundError:
        return None, "no receipt"
    except OSError as error:
        return None, f"unreadable receipt ({error})"
    if not text.strip():
        return None, "a receipt in the old format (empty)"
    try:
        got = json.loads(text)
    except ValueError:
        return None, "an unreadable receipt"
    keys = {"version", "tree", "base", "files", "whole", "journeys", "selector", "env"}
    if not isinstance(got, dict) or not keys <= got.keys() or got["version"] != 1 or got["tree"] != name \
            or not isinstance(got["files"], list) or not isinstance(got["whole"], list) \
            or not isinstance(got["selector"], dict) or not isinstance(got["env"], dict):
        return None, "a receipt in another format"
    return got, ""


def selector(root: "Path | None" = None) -> dict:
    """The git blob of each file that decides what a run proves (`SELECTOR`), None when absent."""
    root = root or ROOT
    out = {}
    for f in SELECTOR:
        p = root / f
        data = p.read_bytes() if p.is_file() else None
        out[f] = None if data is None else hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()
    return out


def _git(*args: str) -> str:
    return subprocess.run(["git", "-C", str(ROOT), *args], check=True, capture_output=True, text=True).stdout.strip()


def unknown(p: str, graph) -> str:
    """Why a changed path makes a receipt unusable, or '' when the graph ties it to the tests it can change."""
    if EVERY.match(p):
        return f"{p} rules every test"
    exists = (ROOT / p).exists()
    if p.endswith(".py") and not exists:
        return f"{p} removed"
    if p.startswith("tests/") and p.endswith(".py") and not re.fullmatch(r"tests/(.+/)?test_[^/]+\.py", p):
        return f"{p} is a helper of the tests"
    if p.startswith("src/") and not p.endswith(".py"):
        return f"{p} is read at run time by the source"
    #: PLACED BY THE GRAPH OR BY THEIR RULE: a source module, a test file, a pinned reference, a text read by people
    if p.startswith(("src/", "tests/fixtures/")) or re.fullmatch(r"tests/(.+/)?test_[^/]+\.py", p) or p.endswith(".md"):
        return ""
    return "" if invalidated([p], graph) else f"no test is tied to {p}"


def invalidated(delta: list, graph) -> set:
    """THE TEST FILES A CHANGE CAN REACH, never reused: those it concerns (`concerned`), those the graph ties to it
    (CI's rule, `tests_of`), and those importing it at any depth, through any module."""
    import ci_select
    out = set(concerned(delta, graph=graph))
    for p in delta:
        out |= graph.tests_of(p)
    out |= {t for t in graph._upward(set(delta), lambda a: True) if ci_select.TEST_FILE.match(t)}
    return out


def lists_a_directory(f: str, graph) -> bool:
    """`f`, or a helper of `tests/` that is no test module (scenes, surfaces) it imports at any depth, lists a directory
    of the repository (`ENUMERATES`; a line on `tmp_path` reads no repository). A test module imported for its helpers
    runs none of its own tests in the importer (measured on #1634: counting them blocked 164 of 284 files)."""
    deps = getattr(graph, "_local_deps", None)
    if deps is None:
        deps = {}
        for b, importers in graph.importers.items():
            for a in importers:
                deps.setdefault(a, set()).add(b)
        graph._local_deps = deps
    seen, todo = {f}, [f]
    while todo:
        for b in deps.get(todo.pop(), ()):
            if b.startswith("tests/") and b not in seen:
                seen.add(b)
                todo.append(b)
    read = [m for m in seen if m == f or not re.search(r"(^|/)test_[^/]+\.py$", m)]
    texts = [graph.texts.get(m) if m in graph.texts else (ROOT / m).read_text(errors="replace") for m in read]
    return any(ENUMERATES.search(line) and not TEMPORARY.search(line)
               for t in texts for line in (t or "").splitlines())


def reuse(since: str, required: list, own: list, current: str, env: dict, journeys: bool, graph,
          stamps: "Path | None" = None) -> "tuple[list, str]":
    """`(the required files green on `since`'s tree that nothing changed since can reach, '')`, or `([], why the whole
    selection plays)`."""
    try:
        old_tree = _git("rev-parse", "--verify", "--end-of-options", f"{since}^{{tree}}")
    except subprocess.CalledProcessError:
        return [], f"{since} is no commit"
    got, why = receipt_of(old_tree, stamps)
    if got is None:
        return [], f"{why} for {since[:8]}"
    now = selector()
    if got["selector"] != now:
        moved = sorted(k for k in now if now[k] != got["selector"].get(k))
        return [], f"the selection changed since {since[:8]} ({', '.join(moved) or 'format'})"
    if got["env"] != env:
        keys = sorted(k for k in set(env) | set(got["env"]) if env.get(k) != got["env"].get(k))
        return [], f"the environment changed since {since[:8]} ({', '.join(keys)})"
    out = subprocess.run(["git", "-C", str(ROOT), "diff", "--no-renames", "--name-only", "-z", old_tree, current],
                         capture_output=True)
    if out.returncode:
        return [], f"cannot compare {since[:8]} with this tree"
    delta = sorted(os.fsdecode(p) for p in out.stdout.split(b"\0") if p)
    for p in delta:
        why = unknown(p, graph)
        if why:
            return [], why
    reached = invalidated(delta, graph) if delta else set()
    whole = set(got["files"]) if got["journeys"] else set(got["whole"])
    kept = [f for f in required if f in got["files"] and f not in reached
            and not (delta and lists_a_directory(f, graph)) and (f in whole or not (journeys or f in own))]
    return kept, ""


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="origin/main")
    ap.add_argument("--journeys", action="store_true")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--repin", action="store_true")
    mode.add_argument("--references", action="store_true")
    ap.add_argument("--since", help="the commit whose receipt may be reused (default: HEAD, then HEAD^)")
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("extra", nargs="*")
    a = ap.parse_args(argv)
    pins = a.repin or a.references
    try:
        paths = [] if pins else changed(a.base)
    except (OSError, subprocess.CalledProcessError) as error:
        detail = getattr(error, "stderr", None) or str(error)
        print(f"local tests: could not read changes against {a.base!r}: {os.fsdecode(detail).strip()}", file=sys.stderr)
        return 2
    #: THE ENVIRONMENT FIRST, in seconds: never 18 minutes of tests to learn a browser is missing, never a skip stamped
    try:
        env = preflight()
    except Preflight as error:
        print(f"local tests: preflight refused, nothing run: {error}", file=sys.stderr)
        return 2
    graph = None if pins else graph_of()
    files = references() if pins else concerned(paths, graph=graph)
    print(f"local tests: {len(files)} file(s) — {' '.join(files) or 'none concerned'}")
    if not pins and not a.journeys:
        left = omitted_browser_tests(files, paths)
        if left:
            print(f"local tests: browser tests omitted in {len(left)} selected file(s). "
                  "Use `--journeys` to run their journeys and render tests.")
    before = None if pins or a.extra else tree()
    #: THE TEST FILES THE CHANGE ITSELF CHANGES RUN WHOLE, journeys included (Vincent, 2026-11-29: five CI rounds
    #: on #1568 found in a changed journey what a local run of it would have shown); the others without theirs
    own = [f for f in files if f in paths]
    reused, since = [], None
    if not pins:
        if a.extra:
            mode = "complete: extra arguments"
        elif not before:
            mode = "complete: this tree could not be read"
        else:
            whys = []
            for candidate in [a.since] if a.since else ["HEAD", "HEAD^"]:
                kept, why = reuse(candidate, files, own, before, env, a.journeys, graph)
                if not why:
                    reused, since = kept, _git("rev-parse", "--verify", f"{candidate}^{{commit}}")
                    break
                whys.append(why)
            mode = (f"delta since {since[:8]}: {len(files) - len(reused)} file(s) to run ({len(reused)} reused)"
                    if since else "complete: " + "; ".join(whys))
        print(f"local tests: {mode}")
    if a.dry:
        return 0
    #: A RUN THAT CANNOT BE STAMPED, said before its minutes are spent (a sandbox: the run still gives its feedback)
    blocked = "" if pins or not before else unwritable()
    if blocked:
        print(f"local tests: this run will not be stamped: {blocked}", file=sys.stderr)

    def run(files: list, env: dict, journeys: bool = a.journeys) -> int:
        return pytest_run(command(files, journeys=journeys, extra=a.extra), env)
    if not pins:
        #: NOTHING TESTED IS NOTHING PROVEN: a source or a test changed, no test tied to it, never stamped
        code_paths = [p for p in paths if p.startswith(("src/", "tests/")) and (ROOT / p).exists()]
        if not files and code_paths:
            print(f"local tests: no test is tied to {', '.join(code_paths)} — not stamped; a test that covers the "
                  "change makes it concerned", file=sys.stderr)
            return 1
        todo = [f for f in files if f not in reused]
        mine = [f for f in todo if f in own]
        rest = [f for f in todo if f not in mine]
        code = run(rest, dict(os.environ)) if rest else 0
        if mine and code == 0:
            code = run(mine, dict(os.environ), journeys=True)
        #: GREEN ON A WHOLE RUN, AND ON THE TREE IT STARTED FROM: the push guard's stamp, saying what it proves
        if code == 0 and before and tree() == before:
            whole = files if a.journeys else sorted(set(mine) | (set(reused) & set(own)))
            base = _git("rev-parse", "--verify", "--end-of-options", f"{a.base}^{{commit}}")
            try:
                stamp(before, receipt={"version": 1, "tree": before, "base": base, "since": since,
                                       "files": sorted(files), "whole": sorted(whole), "journeys": a.journeys,
                                       "selector": selector(), "env": env})
            except OSError as error:
                print(f"local tests: green, NOT stamped: {error}", file=sys.stderr)
                return 1
            print(f"stamped: tree {before[:8]} passed — it may be pushed")
        return code
    code, pages = pinned_pages(run, files, keep=a.repin)
    said = "rewritten" if a.repin else "that differ (every fixture put back)"
    print(f"pinned pages {said}: {len(pages)}" + "".join(f"\n  tests/fixtures/{p}" for p in pages))
    return 1 if a.references and pages else code


def interpreter(argv: list) -> list:
    """This script again, under Python 3.12 — the Mac's `python3` is 3.9, and the graph is read as CI reads it."""
    return [str(UV), "run", "--no-project", "--python", "3.12", "python", str(Path(__file__).resolve()), *argv]


if __name__ == "__main__":
    if sys.version_info < (3, 12) and UV.exists():
        os.execv(str(UV), interpreter(sys.argv[1:]))
    sys.exit(main())
