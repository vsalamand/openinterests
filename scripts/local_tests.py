#!/usr/bin/env python3
"""TARGETED TESTS ON THIS MAC, NEVER THE WHOLE SUITE (Vincent, 2026-11-21: « Ne systématise pas les parcours complets sur
mon Mac avant chaque poussée : conserve les tests locaux ciblés, à un processus en priorité basse, et les parcours
complets en CI » ; « Ne reporte pas la consommation sur des suites complètes systématiques sur mon Mac ou sur le VPS »).

    python3 scripts/local_tests.py [--base origin/main] [--since <commit>] [--repin | --references] [--dry]
    python3 scripts/local_tests.py --pre-push            git's pre-push hook, the refs git pushes on stdin

The tests a change concerns: the test files it changes, those that import a source module it changes
(`openinterests.a.b.c`, or `from openinterests.a.b import c`), and those importing it through the helpers of
`tests/` that are no test module, at any depth (`scripts/ci_select.py`'s import graph, read by Python 3.12: the Mac's
`python3` runs this script again under it).

THE BROWSER TESTS A CHANGE CONCERNS RUN WITHOUT ASKING (adverse review of 2026-12-06, M3: the journeys ran nowhere
before the merge, a broken screen was found at the Mainnet proof), AND THE FIRST PASS STAYS SHORT (Vincent, 2026-12-06:
« Non, réduis d'abord la première passe »: every browser test of every concerned file took Assets, #1634, from
18 min 49 s to 34 to 38 min). Two runs, each test once: every concerned file without its browser tests
(`FIRST_MARKS`: the tests that drive a browser themselves are left out, `drives_browser`, `journey`, `render` — never a
unit test riding along in a module naming Playwright, which conftest's `browser` counts), then, that green, THE PLAN
(`browser_plan`), read from a collection of their browser tests: every one of a test file the branch adds or changes
beyond its tests (a helper, an import, a statement: `changed_tests`); the tests it changes; and one test of the rest of
each concerned file, the lowest of a stable hash of the tree and the test's id — another tree, another test. Each file is
said with its count and the changed paths that concern it. The complete proof plays every browser test before Mainnet;
what cannot be proven runs: a collection that cannot be read plays every browser test of the files. `--journeys`, the
option the plan replaces, is refused. `--repin` rewrites the pinned references with EVERY reference test (`references`,
`OI_UX_GOLDENS=write`), never only those a change concerns, and lists the pinned pages it rewrote: one re-pin shows
every page that changes — the step before `scripts/name_validation.py`. `--references` runs them all the same way, lists
the pinned pages that differ, then puts every fixture back as it was: THE COMMAND BEFORE ANY VALIDATION QUESTION
(skill `qualite`, « Avant de présenter à Vincent — la liste », `ecrans`; Vincent, 2026-11-25). Four processes at most
(`PROCESSES`; Vincent, 2026-12-06: « Oui, mais au plus 4 » — one until then, his rule of 2026-11-21), every one under
`nice -n 19`, a re-pin on one; the complete Mainnet proof runs on demand. Green on the whole selection, the tree run is stamped under `STAMPS`: the push guard
(`scripts/push_guard.py`) lets only a stamped tree be pushed.

THE FAST PATH IS THE ONLY PATH (Vincent, 2026-12-06: « Je veux surtout que cela soit appliqué automatiquement. Il ne
doit pas être possible de garder les process de livraison lents et longs »). Proofs whose inputs are identical are reused
without asking; no option replays the branch: the script alone plays the whole selection, when its inputs are uncertain,
and says why. Refused: extra arguments (name a test file to pytest for feedback; only the script's selection is
stamped), `PYTEST_ADDOPTS` or `PYTEST_PLUGINS` set (they would change the run without the receipt knowing), and a control
whose inputs did not change (it names the receipt that already proves them). `--since` only adds a commit to those whose
receipt may be reused: the best on HEAD's first-parent line (`ANCESTORS`) and `ORIG_HEAD` is taken, the one leaving least
to run. A variable is an input only when the repository's code reads it (`VARIABLE`): any other changes nothing.

EVERY CONTROL IS MEASURED: its duration against the target of one iteration (`TARGET`, 5 minutes), said on stderr
whatever its outcome, with, over the target, why (the whole selection and its reason, the files run, the preflight, the
selection, the tests, the browser tests); the receipt records `started`, `ended`, `seconds`, `mode`, `ran`.

`--pre-push`, git's own hook (whatever drives git: Claude Code, Codex, a terminal): a tree pushed that is stamped goes; one
that is the tree checked out is controlled here, on the fast path, and goes once stamped; any other is refused.

A CHANGED PINNED REFERENCE (`tests/fixtures/**`) plays every reference test and the harness that guards them, as CI
does (an audit, 2026-12-06: a branch touching only references selected 0 test and was stamped).

THE STAMP SAYS WHAT IT PROVES (audit of 2026-12-06: a commit naming Vincent's words in `VALIDATED.json` replayed the
branch's whole selection, 18 min 49 s on #1634): a JSON receipt — the tree, the base, the files green on it (`files`,
those run with their journeys `whole`), `journeys`, the bytes of what decides the selection (`selector`) and the
environment the run used (`env`, read by a preflight before any test). Since lot C a file is green `whole`, or
`sampled` (its browser tests the plan ran, named); a file an older receipt proved without its browser tests (`journeys`
false, in neither) is never reused. A later run REUSES a file green on the tree of
a commit of HEAD's line (or `--since <commit>`) only when nothing the tree changed since can reach it: no changed path the
selection ties to it (`concerned`), none it imports at any depth (a bare name of `tests/` or `scripts/` included:
`edges`), none it names, no changed data file whose folder it, a helper of `tests/` or a script it reaches names as a
path component (`readers`: a file read by a computed name, `FIXTURES / f"asset-{name}.part.json"`), and it, or one of
these, lists no directory. When a dependency cannot be proven, the file replays (Opus review of #1635). It plays the
rest of what `base...HEAD` requires. ANY UNKNOWN PLAYS THE WHOLE SELECTION, its reason said: no receipt or one in the old
(empty) format, another selector or environment, a changed path no test is tied to, a rule of every test touched
(`conftest.py`, `pyproject.toml`, `uv.lock`, `.github/`), a helper of `tests/` or a non-Python source changed, a Python
file removed. The merge guard and the complete Mainnet proof on the exact merged SHA do not read it.

THE PREFLIGHT (seconds, before any test): the interpreter, pytest, Playwright and Pillow of the run's own environment
(`uv run --with …`, as CI's proof installs them), the package importable, Chromium launched. A browser test skips without
Playwright: a missing browser would be stamped green, so the preflight refuses (exit 2) instead. The versions are not
pinned, as the proof's are not: a new release uv resolves (pytest, Playwright, any installed distribution) changes `env`
and the next run plays the whole selection once, the keys that changed said — kept, never pinned apart from the proof.
A stamp folder this run cannot write (Codex's `workspace-write` sandbox) is said before the tests; green, the run then
exits 1, not stamped. A test that skips for its own environment counts green, as before this receipt: one without
`flock` (`tests/test_mainnet_swap.py`, absent on this Mac), without `pgpy` (`tests/test_backup_key.py`, not in `WITH`),
without `OI_JOURNEY_SCENE_PORT`; CI lists them (`-rs`). A branch changing only `scripts/` or `deploy/` with no test tied
to it is stamped with 0 test (exit 0: only `src/` and `tests/` refuse an empty selection). The push guard checks that a
stamp exists, not what it holds (its reading of the receipt: the merge guard's batch, reserved to Vincent).

WHERE IT RUNS: this Mac, the merge machine (`UV` is its uv; the stamps the push guard reads are its own). Elsewhere the
preflight refuses: no uv there.

Exit: pytest's; 0 when nothing is concerned and nothing under `src/` or `tests/` changed, 1 when something there did and
no test is tied to it (never stamped); 2 when git or the preflight fails, or a refused option; 0 for a control refused
because nothing changed (its receipt proves it); with `--references`, 1 when a pinned page differs; with `--pre-push`,
1 when a tree pushed is refused."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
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
#: AN IMPORT BY A BARE NAME: `from x import …`, `import x, y as z` (a dotted name is `ci_select`'s)
BARE = re.compile(r"^[ \t]*(?:from[ \t]+(\w+)[ \t]+import\b|import[ \t]+(\w+(?:[ \t]+as[ \t]+\w+)?"
                  r"(?:[ \t]*,[ \t]*\w+(?:[ \t]+as[ \t]+\w+)?)*)[ \t]*(?:#.*)?$)", re.M)
#: A LISTING OF A TEMPORARY DIRECTORY reads no file of the repository
TEMPORARY = re.compile(r"\btmp_path\b|\btmpdir\b|\btmp\b|TemporaryDirectory")
#: THE RUN'S OWN ENVIRONMENT, as CI's proof installs it (`browser-nightly.yml`): never what a `.venv` happens to hold — a
#: fresh worktree's lacks Playwright, and its browser tests skip
WITH = ("--with", "pytest", "--with", "pyyaml", "--with", "playwright", "--with", "pillow", "--with", "pytest-xdist")
#: HOW MANY PROCESSES RUN THE TESTS, AT MOST (Vincent, 2026-12-06: « Oui, mais au plus 4 », every one at low priority):
#: pytest's own workers (pytest-xdist, the workers the proof runs its tests on), under the same `nice -n 19`. One process
#: (his rule of 2026-11-21) left #1634's first pass at 10 min 58 s once its repeated costs were gone; the target is five
PROCESSES = 4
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
problems = []
try:
    import openinterests, pytest, yaml
    import xdist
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


#: WHAT WOULD CHANGE THE RUN WITHOUT THE RECEIPT KNOWING IT: refused, the run's options are the script's
FORCING = ("PYTEST_ADDOPTS", "PYTEST_PLUGINS")
#: A VARIABLE THE CODE READS: an input of the run, recorded (a variable no file reads changes nothing, reuses all)
VARIABLE = re.compile(r"\b(?:OI|PLAYWRIGHT)_[A-Z0-9_]+\b")
#: THE TARGET OF ONE ITERATION (Vincent, 2026-12-06: « Il ne doit pas être possible de garder les process de livraison
#: lents et longs »): each control says its duration against it, and why when it is over
TARGET = 300


class Preflight(Exception):
    """The run's environment cannot prove anything: said before any test."""


def variables(graph) -> str:
    """A hash of the values of the variables the repository's code reads (`VARIABLE`): never the values themselves."""
    names = {n for text in graph.texts.values() for n in VARIABLE.findall(text)}
    seen = sorted((k, os.environ[k]) for k in names if k in os.environ)
    return hashlib.sha256(json.dumps(seen).encode()).hexdigest()


def iso(t: float) -> str:
    return datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def took(seconds: float) -> str:
    seconds = int(round(seconds))
    return f"{seconds // 60} min {seconds % 60:02d} s" if seconds >= 60 else f"{seconds} s"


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


#: HOW MANY CHANGED PATHS A LINE NAMES, the rest counted
SAID = 3
#: PYTEST'S EXIT WHEN IT COLLECTED NO TEST
NONE = 5
#: THE BROWSER TESTS THE PLAN SAMPLES: those that drive a browser themselves (`drives_browser`, set by `tests/conftest.py`
#: from their code or a fixture), journeys and render — never a unit test riding along in a module that names Playwright,
#: which `browser` counts (Opus review of f21b30a1: 1 of 44 tests of `tests/test_asset_page.py` ran)
BROWSER_MARKS = "(drives_browser or journey or render) and not sdk_contract and not retired"
#: EVERY OTHER TEST: the first run
FIRST_MARKS = "not drives_browser and not journey and not render and not sdk_contract and not retired"


def changed_tests(old: "str | None", new: "str | None") -> "set | None":
    """THE TESTS A CHANGED TEST FILE CHANGES: the top-level `test_*` functions and `Test*` classes whose definition
    (decorators included) differs or is new — or None, every test of the file, when anything else differs (a helper, an
    import, a statement of the module), when it is new, or when a version cannot be read: what cannot be proven
    unchanged runs. Comments between definitions change nothing."""
    import ast
    if old is None or new is None:
        return None

    def read(text):
        tree = ast.parse(text)
        tests, rest = {}, []
        for node in tree.body:
            seg = "".join(ast.get_source_segment(text, d) or "" for d in getattr(node, "decorator_list", ()))
            seg += ast.get_source_segment(text, node) or ast.dump(node)
            name = getattr(node, "name", "")
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and name.startswith("test") \
                    or isinstance(node, ast.ClassDef) and name.startswith("Test"):
                tests[name] = seg
            else:
                rest.append(seg)
        return tests, rest
    try:
        (was, was_rest), (now, now_rest) = read(old), read(new)
    except (SyntaxError, ValueError):
        return None
    if was_rest != now_rest:
        return None
    return {n for n in now if was.get(n) != now[n]}


def _rank(seed: str, test: str) -> str:
    return hashlib.sha256(f"{seed}\0{test}".encode()).hexdigest()


def browser_plan(ids: dict, changes: dict, seed: str) -> dict:
    """THE BROWSER TESTS THE FIRST PASS RUNS (Vincent, 2026-12-06: « réduis d'abord la première passe »), for each
    concerned file `ids` names (`{file: its browser tests' ids}`): every one of a test file the branch changes beyond its
    tests or adds (`changes[f]` None); the tests it changes (`changes[f]`, a set); and, of the rest, one, the lowest of a
    stable hash of `seed` (the tree) and its id — another tree, another test, every test in turn. The complete proof
    plays them all. `{file: {"run": ids, "changed": how many ran as changed, "of": how many it holds}}`."""
    plan = {}
    for f in sorted(ids):
        tests = sorted(ids[f])
        if f in changes and changes[f] is None:
            plan[f] = {"run": tests, "changed": len(tests), "of": len(tests)}
            continue
        names = changes.get(f) or set()
        hit = [t for t in tests if t.split("::")[1].split("[")[0] in names]
        rest = [t for t in tests if t not in hit]
        pick = [min(rest, key=lambda t: _rank(seed, t))] if rest else []
        plan[f] = {"run": sorted(hit + pick), "changed": len(hit), "of": len(tests)}
    return plan


def collection(files: list, marks: str = BROWSER_MARKS) -> list:
    """The tests of `files` these marks keep, collected: their ids, one per line (`-q`)."""
    return ["nice", "-n", "19", str(UV), "run", "--python", "3.12", *WITH, "python", "-m", "pytest", *files,
            "-q", "--collect-only", "-p", "no:cacheprovider", "-m", marks]


def pytest_collect(cmd: list, env: dict) -> tuple:
    got = subprocess.run(cmd, cwd=ROOT, env=env, capture_output=True, text=True)
    return got.returncode, got.stdout or ""


def _ids(out: str, files: list) -> list:
    return [line.strip() for line in out.splitlines()
            if line.strip().partition("::")[1] and line.strip().partition("::")[0] in files]


def plan_of(files: list, changes: dict, seed: str) -> "tuple[dict | None, str]":
    """`(the plan, '')`; `({}, '')` when no browser test is collected; `(None, why)` when the collection cannot be read —
    every browser test of `files` then runs."""
    if not files:
        return {}, ""
    code, out = pytest_collect(collection(files), dict(os.environ))
    if code == NONE:
        return {}, ""
    ids = {}
    for t in _ids(out, files):
        ids.setdefault(t.partition("::")[0], []).append(t)
    if code != 0 or not ids:
        return None, f"the collection exited {code} with {sum(map(len, ids.values()))} test id(s) read"
    return browser_plan(ids, changes, seed), ""


def branch_test_changes(files: list, paths: list, base: str) -> dict:
    """`{test file the branch changes: changed_tests(its text at the merge base, its text now)}` for those of `files`;
    every one None (every test) when the merge base cannot be read."""
    own = [f for f in files if f in paths and re.fullmatch(r"tests/(.+/)?test_[^/]+\.py", f)]
    if not own:
        return {}
    try:
        commit = _git("rev-parse", "--verify", "--end-of-options", f"{base}^{{commit}}")
        fork = _git("merge-base", commit, "HEAD")
    except subprocess.CalledProcessError:
        return dict.fromkeys(own)
    out = {}
    for f in own:
        got = subprocess.run(["git", "-C", str(ROOT), "show", f"{fork}:{f}"], capture_output=True)
        old = got.stdout.decode(errors="replace") if got.returncode == 0 else None
        p = ROOT / f
        out[f] = changed_tests(old, p.read_text(errors="replace") if p.is_file() else None)
    return out


def reasons(files: list, paths: list, graph) -> dict:
    """WHY EACH FILE IS CONCERNED: `{file: the changed paths that concern it}`, `["changed"]` for a test file the change
    itself changes. Deterministic: `concerned` asked path by path, in order."""
    why = {f: (["changed"] if f in paths else []) for f in files}
    for p in paths:
        reached = set(concerned([p], graph=graph))
        for f in files:
            if why[f] != ["changed"] and f in reached:
                why[f].append(p)
    return why


def processes(units: int) -> int:
    """How many processes a run of `units` files or tests gets: one each, `PROCESSES` at most, never none."""
    return max(1, min(PROCESSES, units))


def command(files: list, *, browser: "bool | None", extra: list, processes: int = 1) -> list:
    """pytest at low priority, on `processes` workers — `PROCESSES` at most, whatever is asked; one, no worker beside
    pytest itself: `browser` false, the files without their browser tests; true, the browser tests named (ids of the
    plan, or files); None, a re-pin's run, as before lot C (no journey, no render), on one process: it writes the
    pinned references."""
    marks = {True: BROWSER_MARKS, False: FIRST_MARKS,
             None: "not sdk_contract and not retired and not render and not journey"}[browser]
    workers = 1 if browser is None else min(processes, PROCESSES)
    return ["nice", "-n", "19", str(UV), "run", "--python", "3.12", *WITH,
            "python", "-m", "pytest", *files, "-q", "-p", "no:cacheprovider",
            *(["-n", str(workers)] if workers > 1 else []), "-m", marks, *extra]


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


def edges(graph) -> tuple:
    """`(importers, deps)`: `ci_select`'s import edges, and those of a BARE NAME (`import test_probe_pilot` after
    `sys.path.insert(0, tests/)`, `import pr_says`), which its graph cannot resolve (Opus review of #1635, finding 2:
    8 pairs missed against the real imports) — a bare name of a top-level module of `tests/` or `scripts/`."""
    got = getattr(graph, "_local_edges", None)
    if got is not None:
        return got
    stems = {}
    for t in graph.texts:
        if re.fullmatch(r"(?:tests|scripts)/[^/]+\.py", t):
            stems.setdefault(Path(t).stem, set()).add(t)
    importers = {b: set(a) for b, a in graph.importers.items()}
    for a, text in graph.texts.items():
        for m in BARE.finditer(text):
            names = [m.group(1)] if m.group(1) else [n.split()[0] for n in m.group(2).split(",") if n.split()]
            for n in names:
                for b in stems.get(n, ()):
                    if b != a:
                        importers.setdefault(b, set()).add(a)
    deps = {}
    for b, ims in importers.items():
        for a in ims:
            deps.setdefault(a, set()).add(b)
    graph._local_edges = (importers, deps)
    return graph._local_edges


def invalidated(delta: list, graph, among: "list | None" = None) -> set:
    """THE TEST FILES A CHANGE CAN REACH, never reused: those it concerns (`concerned`), those the graph ties to it
    (CI's rule, `tests_of`), those importing it at any depth through any module (bare names included, `edges`), and,
    for a changed data file, every test (of `among`) that names its folder as a path component in what it reads
    (`readers`) — a fixture read by a computed name (review of #1635, finding 1: `asset-{name}.part.json`)."""
    import ci_select
    out = set(concerned(delta, graph=graph))
    for p in delta:
        out |= graph.tests_of(p)
    importers, _ = edges(graph)
    seen, todo = set(delta), list(delta)
    while todo:
        for a in importers.get(todo.pop(), ()):
            if a not in seen:
                seen.add(a)
                todo.append(a)
    out |= {t for t in seen if ci_select.TEST_FILE.match(t)}
    folders = {Path(p).parent.name for p in delta if not p.endswith(".py") and "/" in p}
    if folders:
        named = re.compile(r"""["'](?:[^"'\n]*/)?(?:%s)(?:/[^"'\n]*)?["']""" % "|".join(map(re.escape, sorted(folders))))
        pool = among if among is not None else [t for t in graph.texts if ci_select.TEST_FILE.match(t)]
        out |= {f for f in pool if any(named.search(t) for t in readers(f, graph))}
    return out


def readers(f: str, graph) -> list:
    """The texts that read files for `f`: its own, and those of the helpers of `tests/` that are no test module and of
    the modules of `scripts/` it reaches through `tests/` and `scripts/`, at any depth. A test module imported for its
    helpers runs none of its own tests in the importer (measured on #1634: counting them blocked 164 of 284 files)."""
    _, deps = edges(graph)
    seen, todo = {f}, [f]
    while todo:
        for b in deps.get(todo.pop(), ()):
            if b.startswith(("tests/", "scripts/")) and b not in seen:
                seen.add(b)
                todo.append(b)
    read = [m for m in seen if m == f or not re.search(r"(^|/)test_[^/]+\.py$", m)]
    return [(graph.texts.get(m) if m in graph.texts else (ROOT / m).read_text(errors="replace")) or "" for m in read]


def lists_a_directory(f: str, graph) -> bool:
    """`f`, or what it reads through (`readers`: a scene of `tests/`, a script it calls), lists a directory of the
    repository (`ENUMERATES`; a line on `tmp_path` reads no repository)."""
    return any(ENUMERATES.search(line) and not TEMPORARY.search(line)
               for t in readers(f, graph) for line in t.splitlines())


def reuse(since: str, required: list, current: str, env: dict, graph,
          stamps: "Path | None" = None) -> "tuple[list, str]":
    """`(the required files green WHOLE on `since`'s tree, journeys included, that nothing changed since can reach,
    '')`, or `([], why the whole selection plays)`."""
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
    reached = invalidated(delta, graph, among=required) if delta else set()
    #: GREEN WHOLE, OR AS THE PLAN SAMPLES IT (`sampled`: unchanged since, a run here would sample it alike). A file an
    #: older receipt proved without its browser tests (`journeys` false, in neither) runs again
    proven = (set(got["whole"]) | set(got.get("sampled") or ())) & set(got["files"])
    kept = [f for f in required if f in proven and f not in reached and not (delta and lists_a_directory(f, graph))]
    return kept, ""


#: WHAT GIT EXPORTS TO ITS HOOKS (githooks(5)): left in place, every git the control runs — the tests' own repositories
#: under `git -C` among them — writes into the repository pushed (a real push, 2026-12-06: a branch moved, `core.bare`
#: set on the clone)
HOOK_VARS = ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_PREFIX", "GIT_COMMON_DIR", "GIT_OBJECT_DIRECTORY",
             "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_QUARANTINE_PATH", "GIT_NAMESPACE")
#: HOW FAR BACK A RECEIPT IS LOOKED FOR, on the first-parent line of `HEAD` (and `ORIG_HEAD`, the head before a rebase)
ANCESTORS = 10


def parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="origin/main")
    #: REFUSED (lot C): the journeys a change concerns always run; kept to say so, never to choose
    ap.add_argument("--journeys", action="store_true", help=argparse.SUPPRESS)
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--repin", action="store_true")
    mode.add_argument("--references", action="store_true")
    mode.add_argument("--pre-push", action="store_true",
                      help="git's pre-push hook: the refs on stdin; a pushed tree without a stamp is controlled here")
    ap.add_argument("--since", help="one more commit whose receipt may be reused (HEAD's line is always searched)")
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("extra", nargs="*")
    return ap


def duration(clock: dict) -> str:
    """The control's duration against `TARGET`, and why when it is over."""
    total = clock.get("end", time.time()) - clock["start"]
    if total <= TARGET:
        return f"local tests: control took {took(total)}, within the {TARGET // 60} min target ({clock.get('mode', 'nothing run')})"
    why = [clock.get("mode", "")]
    if clock.get("ran") is not None:
        why.append(f"{clock['ran']} file(s) run" + (f", {clock['browser'][0]} of {clock['browser'][1]} browser test(s)"
                                                    if clock.get("browser") else ""))
    why += [f"{k} {took(v)}" for k, v in clock.get("seconds", {}).items()]
    return (f"local tests: control took {took(total)}, OVER the {TARGET // 60} min target by "
            f"{took(total - TARGET)}: " + "; ".join(w for w in why if w))


def main(argv=None) -> int:
    """Every control says its duration against the target (`TARGET`), whatever its outcome."""
    clock = {"start": time.time(), "seconds": {}}
    try:
        return control(parser().parse_args(argv), clock)
    finally:
        clock["end"] = time.time()
        print(duration(clock), file=sys.stderr)


def pre_push(a, lines: list, clock: dict) -> int:
    """GIT'S PRE-PUSH HOOK, WHATEVER THE HARNESS: each tree pushed is stamped, or controlled here when it is the tree
    checked out (the fast path, reusing what its receipts prove), or the push is refused (exit 1). Git's own variables
    are dropped first (`HOOK_VARS`): the script finds its repository by its own path."""
    for k in HOOK_VARS:
        os.environ.pop(k, None)
    pushed =[f[1] for f in (line.split() for line in lines)
              if len(f) == 4 and re.fullmatch(r"[0-9a-f]{40,64}", f[1]) and f[1].strip("0")]
    for sha in dict.fromkeys(pushed):
        name = _git("rev-parse", f"{sha}^{{tree}}")
        if (STAMPS / name).exists():
            clock["mode"] = f"tree {name[:8]} already stamped"
            continue
        if sha != _git("rev-parse", "HEAD") or tree() != name:
            print(f"push refused: {sha[:8]} is not the tree checked out here, and its tests have not passed on this "
                  f"machine — check it out with nothing else in the working tree, then push again", file=sys.stderr)
            return 1
        code = control(parser().parse_args(["--base", a.base]), clock)
        if code or not (STAMPS / name).exists():
            print(f"push refused: tree {name[:8]} is not stamped (exit {code})", file=sys.stderr)
            return code or 1
    return 0


def control(a, clock: dict) -> int:
    #: THE SLOW PATH IS REFUSED, NOT ADVISED AGAINST (Vincent, 2026-12-06: « Il ne doit pas être possible de garder les
    #: process de livraison lents et longs »): the script alone decides to play the whole selection, and says why
    #: GIT GIVES ITS PRE-PUSH HOOK THE REMOTE'S NAME AND URL (githooks(5)): those two only
    if a.extra and not (a.pre_push and len(a.extra) <= 2):
        print(f"local tests: refused, extra arguments {' '.join(a.extra)!r}: the selection is the script's. Name a test "
              "file to pytest for feedback; only the script's own selection is stamped", file=sys.stderr)
        return 2
    if a.journeys:
        print("local tests: refused, --journeys: the journeys and render tests the change concerns always run, said "
              "with why; run `python3 scripts/local_tests.py` alone", file=sys.stderr)
        return 2
    forcing = [k for k in FORCING if os.environ.get(k)]
    if forcing:
        print(f"local tests: refused, {', '.join(forcing)} set: it would change the run without the receipt knowing; "
              "unset it", file=sys.stderr)
        return 2
    if a.pre_push:
        return pre_push(a, sys.stdin.read().splitlines(), clock)
    pins = a.repin or a.references
    try:
        paths = [] if pins else changed(a.base)
    except (OSError, subprocess.CalledProcessError) as error:
        detail = getattr(error, "stderr", None) or str(error)
        print(f"local tests: could not read changes against {a.base!r}: {os.fsdecode(detail).strip()}", file=sys.stderr)
        return 2
    #: THE ENVIRONMENT FIRST, in seconds: never 18 minutes of tests to learn a browser is missing, never a skip stamped
    started = time.time()
    try:
        env = preflight()
    except Preflight as error:
        print(f"local tests: preflight refused, nothing run: {error}", file=sys.stderr)
        return 2
    finally:
        clock["seconds"]["preflight"] = time.time() - started
    started = time.time()
    graph = None if pins else graph_of()
    if graph is not None:
        env = {**env, "vars": variables(graph)}
    files = references() if pins else concerned(paths, graph=graph)
    print(f"local tests: {len(files)} file(s) — {' '.join(files) or 'none concerned'}")
    before = None if pins else tree()
    reused, since, since_tree = [], None, None
    if not pins:
        if not before:
            mode = "complete: this tree could not be read"
        else:
            #: THE BEST RECEIPT ON HEAD'S LINE: the one that leaves least to run, never a commit chosen to replay all
            whys, seen = [], set()
            line = [a.since] if a.since else []
            line += ["HEAD", *(f"HEAD~{i}" for i in range(1, ANCESTORS + 1)), "ORIG_HEAD"]
            for candidate in line:
                try:
                    sha = _git("rev-parse", "--verify", "--end-of-options", f"{candidate}^{{commit}}")
                except subprocess.CalledProcessError:
                    continue
                if sha in seen:
                    continue
                seen.add(sha)
                kept, why = reuse(sha, files, before, env, graph)
                if why:
                    whys.append(why)
                elif since is None or len(kept) > len(reused):
                    reused, since = kept, sha
            if since:
                since_tree = _git("rev-parse", f"{since}^{{tree}}")
                mode = f"delta since {since[:8]}: {len(files) - len(reused)} file(s) to run ({len(reused)} reused)"
            else:
                mode = "complete: " + "; ".join(whys[:2]) + (
                    f" (and {len(whys) - 2} more commit(s) without a usable receipt)" if len(whys) > 2 else "")
        print(f"local tests: {mode}")
        clock["mode"] = mode
    todo = [f for f in files if f not in reused]
    #: THE BROWSER TESTS THAT RUN, AND WHY (lot C, its first pass kept short): the plan, said before any test runs
    plan, unread = ({}, "") if pins else plan_of(todo, branch_test_changes(todo, paths, a.base), before or "")
    if unread:
        print(f"local tests: browser tests: {unread} — every browser test runs in the {len(todo)} file(s) to run")
    elif plan:
        run_n, of_n = sum(len(p["run"]) for p in plan.values()), sum(p["of"] for p in plan.values())
        print(f"local tests: browser tests: {run_n} of {of_n} in {len(plan)} concerned file(s) — a changed test whole, "
              "every one of a test file changed beyond its tests, one by a stable hash of the rest of each file; the "
              "complete proof plays them all:")
        why = reasons(list(plan), paths, graph)
        for f, p in plan.items():
            sampled = len(p["run"]) - p["changed"]
            said = (f"all {p['of']}" if len(p["run"]) == p["of"] and p["changed"] == p["of"] else
                    (f"{p['changed']} changed + " if p["changed"] else "")
                    + (f"{sampled} of {p['of'] - p['changed']} by a stable hash" if sampled else ""))
            w = why.get(f) or []
            said += "; " + ("changed" if w == ["changed"] else "concerned by " + ", ".join(w[:SAID]) + (
                f" (+{len(w) - SAID} more)" if len(w) > SAID else "") if w else "concerned")
            print(f"  {f} — {said}")
    clock["seconds"]["selection"] = time.time() - started
    if a.dry:
        return 0
    #: A CONTROL WHOSE INPUTS DID NOT CHANGE IS REFUSED: its receipt already says it
    if not pins and since_tree == before and not todo:
        proof, _ = receipt_of(before)
        clock["mode"] = f"already proven by the receipt of tree {before[:8]}"
        print(f"local tests: refused, nothing changed since the receipt {STAMPS / before} "
              f"({(proof or {}).get('ended', 'no end recorded')}): it proves these {len(files)} file(s) on this tree, "
              "under this selector and environment — nothing is run again", file=sys.stderr)
        return 0
    #: A RUN THAT CANNOT BE STAMPED, said before its minutes are spent (a sandbox: the run still gives its feedback)
    blocked = "" if pins or not before else unwritable()
    if blocked:
        print(f"local tests: this run will not be stamped: {blocked}", file=sys.stderr)

    def run(files: list, env: dict, browser: "bool | None" = None) -> int:
        return pytest_run(command(files, browser=browser, extra=[], processes=processes(len(files))), env)
    if not pins:
        #: NOTHING TESTED IS NOTHING PROVEN: a source or a test changed, no test tied to it, never stamped
        code_paths = [p for p in paths if p.startswith(("src/", "tests/")) and (ROOT / p).exists()]
        if not files and code_paths:
            print(f"local tests: no test is tied to {', '.join(code_paths)} — not stamped; a test that covers the "
                  "change makes it concerned", file=sys.stderr)
            return 1
        browser = sorted(t for p in plan.values() for t in p["run"]) if plan is not None else todo
        clock["ran"] = len(todo)
        if plan:
            clock["browser"] = (len(browser), sum(p["of"] for p in plan.values()))
        #: TWO RUNS, EACH TEST ONCE: the files without their browser tests, then, that green, the browser tests of the
        #: plan (all of them when the collection could not be read). A run that collects nothing (`NONE`: every test of
        #: these files is of the other kind) proves nothing alone
        started = time.time()
        codes = [run(todo, dict(os.environ), browser=False)] if todo else []
        clock["seconds"]["tests"] = time.time() - started
        if browser and codes[-1] in (0, NONE):
            started = time.time()
            codes.append(run(browser, dict(os.environ), browser=True))
            clock["seconds"]["browser"] = time.time() - started
        code = NONE if codes and all(c == NONE for c in codes) else next((c for c in codes if c not in (0, NONE)), 0)
        #: GREEN ON A WHOLE RUN, AND ON THE TREE IT STARTED FROM: the push guard's stamp, saying what it proves
        if code == 0 and before and tree() == before:
            base = _git("rev-parse", "--verify", "--end-of-options", f"{a.base}^{{commit}}")
            ended = time.time()
            #: WHAT EACH FILE PROVES: whole, or the browser tests the plan sampled in it (named) — a file reused keeps
            #: what its receipt said of it
            earlier = (receipt_of(since_tree)[0] or {}).get("sampled") or {} if since_tree else {}
            sampled = {f: earlier[f] for f in reused if f in earlier}
            sampled.update({f: p["run"] for f, p in (plan or {}).items() if len(p["run"]) < p["of"]})
            try:
                stamp(before, receipt={
                    "version": 1, "tree": before, "base": base, "since": since, "files": sorted(files),
                    "whole": sorted(set(files) - set(sampled)), "sampled": sampled, "journeys": True,
                    "selector": selector(), "env": env,
                    "mode": mode, "ran": len(todo), "started": iso(clock["start"]), "ended": iso(ended),
                    "seconds": {k: round(v, 1) for k, v in {**clock["seconds"],
                                                            "total": ended - clock["start"]}.items()}})
            except OSError as error:
                print(f"local tests: green, NOT stamped: {error}", file=sys.stderr)
                return 1
            print(f"stamped: tree {before[:8]} passed — it may be pushed")
        return code
    clock["mode"] = f"{'re-pin' if a.repin else 'references'}: every reference test, {len(files)} file(s)"
    started = time.time()
    code, pages = pinned_pages(run, files, keep=a.repin)
    clock["seconds"]["tests"] = time.time() - started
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
