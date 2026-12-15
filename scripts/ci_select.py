#!/usr/bin/env python3
"""THE TESTS A PULL REQUEST PAYS FOR, ON ONE DEPENDENCY GRAPH (CI budget, CADRAGE-r3 §2.2; Vincent, 2026-11-26:
« optimiser la CI pour optimiser les minutes et rester dans le quota » ; « que ce soit contrôlé automatiquement »).
A PR pays the tests its change concerns; the whole proof of a commit plays every test (browser-nightly.yml) and Mainnet
installs nothing without it (scripts/full_suite_green.py, deploy/mainnet-env.sh) — so the selection is an economy with a
net, never the capital's guarantee.

    python3 scripts/ci_select.py --base <sha>             the test files, one line, space-separated — or ALL
    python3 scripts/ci_select.py --base <sha> --journeys  the selected files holding a journey — or ALL, or NONE
    python3 scripts/ci_select.py --base <sha> --browser   the changed test files that drive a browser — or NONE
    python3 scripts/ci_select.py --base <sha> --outputs   the three, as `files=…`, `journeys=…`, `browser=…` lines,
                                                          and the selected render files, `render=…`
    python3 scripts/ci_select.py --replay <prs.json>      November's PRs replayed on today's tree (`gh pr list --json
                                                          headRefName,files`): categories and shares of the suite

THE GRAPH: every Python file of src/, tests/, scripts/ and deploy/, read by `ast` (Python 3.12, as CI runs it). A
depends on B when A imports B (an import loads its packages' `__init__` too), or when A NAMES B — by its path, or by its
file name when that name is unique in the repository (tests load scripts, units and data by their path).

THE RULE: a test file is selected when it depends on the changed file
1. directly;
2. or through a module OF THE SAME PACKAGE (src/openinterests/<package>/) that depends on it, at any depth;
3. and, in both cases, through the test modules it imports, at any depth (scenes, doubles, shared helpers).
Unchanged beside it: a changed test file plays itself (its browser tests in the journeys job), a selected file
holding a render test plays its render tests there too; a changed pinned
reference plays every reference test; THE CAPITAL CORE (`CORE`) plays on every PR; what rules every test (`EVERY`)
pays ALL.

THE FALLBACK: a changed path that is not a document and that the rule ties to no test pays ALL, the path said on
stderr; a changed Python file the analysis cannot read pays ALL; an error of the selection fails the job. NOT FOLLOWED,
said: a dependency between two packages of src/ through no import of the test (69 % of the suite measured), one with
neither import nor name (a path built at run time) — the proof sees those, Mainnet never serves without it."""
from __future__ import annotations

import argparse
import ast
import collections
import json
import re
import statistics
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import local_tests  # noqa: E402

#: WHAT RULES EVERY TEST: a change here pays the whole suite — the suite's settings, the workflows, this selection and
#: what it reads, the pinned dependencies
EVERY = re.compile(r"^(tests/(.+/)?conftest\.py|pyproject\.toml|\.github/workflows/|scripts/ci_select\.py"
                   r"|scripts/ci_delivery_lane\.py|scripts/local_tests\.py|deploy/[^/]*requirements[^/]*\.txt)")
#: The former documents lane, retained for comparing the historical replay and local selector callers.
DOCS = re.compile(r"^(docs/|memory/|[^/]+\.md$)")
#: A TEXT READ BY PEOPLE AND AGENTS, WHEREVER IT LIVES (a skill, a README; the design's replay counted .claude/ as such):
#: it plays the tests that name it, and never pays ALL for want of one
TEXT = re.compile(r"\.md$")
#: THE CAPITAL CORE, ON EVERY PR — the guarantees no selection may forget
CORE = ("tests/test_ci_budget.py", "tests/test_ci_gating.py", "tests/test_ci_heavy_lane.py", "tests/test_ci_runners.py",
        "tests/test_ci_triggers.py", "tests/test_identity_check.py", "tests/test_hl_transport.py",
        "tests/test_mainnet_go.py", "tests/test_mainnet_go_relay.py", "tests/test_mainnet_go_restart.py",
        "tests/test_l4_canary_porte.py")
#: A TEST FILE, WHEREVER UNDER tests/
TEST_FILE = re.compile(r"^tests/(.+/)?test_[^/]+\.py$")
#: A JOURNEY TEST: marked `journey` in its file
JOURNEY = re.compile(r"\bmark\.journey\b")
#: A TEST FILE THAT DRIVES A BROWSER (tests/conftest.py marks `browser` from the code): Playwright, or a render test
BROWSER = re.compile(r"playwright|\bmark\.render\b")
#: A TEST FILE HOLDING A RENDER TEST: marked `render` in its file (one test, or the module)
RENDER = re.compile(r"\bmark\.render\b")
#: THE GRAPH'S PYTHON FILES
GRAPHED = ("src/", "tests/", "scripts/", "deploy/")
#: A NAME SHORT ENOUGH TO APPEAR BY CHANCE NAMES NOTHING (the replay's thresholds, CADRAGE-r3 §2.2)
NAME_MIN, STEM_MIN = 8, 6


class Graph:
    """One graph of the repository at `root`: imports read by `ast`, names read in the text."""

    def __init__(self, root: Path = ROOT):
        self.root = root
        got = subprocess.run(["git", "-C", str(root), "ls-files"], capture_output=True, text=True)
        if got.returncode != 0:
            raise RuntimeError(f"ci_select: git ls-files failed: {got.stderr.strip()[:200]}")
        self.tracked = [t for t in got.stdout.split("\n") if t and (root / t).exists()]
        self.names = collections.Counter(Path(t).name for t in self.tracked)
        self.py = [t for t in self.tracked if t.endswith(".py") and t.startswith(GRAPHED)]
        self.texts = {t: (root / t).read_text(encoding="utf-8", errors="replace") for t in self.py}
        self.modules = {m: t for t in self.py if (m := self._module(t))}
        self.unread, deps = set(), collections.defaultdict(set)
        for rel, text in self.texts.items():
            try:
                tree = ast.parse(text, filename=rel)
            except (SyntaxError, ValueError):
                self.unread.add(rel)
                continue
            me = self._module(rel)
            pkg = me.split(".") if me else []
            if not rel.endswith("__init__.py"):
                pkg = pkg[:-1]
            for n in ast.walk(tree):
                if isinstance(n, ast.Import):
                    for a in n.names:
                        deps[rel] |= self._resolve(a.name)
                elif isinstance(n, ast.ImportFrom):
                    base = n.module or ""
                    if n.level:
                        base = ".".join(pkg[:len(pkg) - n.level + 1] + ([base] if base else []))
                    deps[rel] |= self._resolve(base)
                    for a in n.names:
                        deps[rel] |= self._resolve(f"{base}.{a.name}")
            if me:
                deps[rel] |= self._resolve(me)
        self.importers = collections.defaultdict(set)
        for a, bs in deps.items():
            for b in bs:
                if a != b:
                    self.importers[b].add(a)
        self._named = {}

    @staticmethod
    def _module(rel: str) -> str:
        if not rel.endswith(".py"):
            return ""
        if rel.startswith("src/"):
            return rel[4:-3].replace("/", ".").removesuffix(".__init__")
        return rel[:-3].replace("/", ".").removesuffix(".__init__")

    def _resolve(self, name: str) -> set:
        """The files an import of `name` loads: each of its packages' `__init__`, and itself."""
        parts, out = name.split("."), set()
        for i in range(1, len(parts) + 1):
            hit = self.modules.get(".".join(parts[:i]))
            if hit:
                out.add(hit)
        return out

    def needles(self, path: str) -> list:
        """What names `path`: its path; its file name when unique; a script's or a unit's Python stem when unique."""
        out, name = [path], Path(path).name
        if path.startswith("src/") and path.endswith(".py"):
            return out
        if self.names[name] == 1 and len(name) >= NAME_MIN:
            out.append(name)
        if path.endswith(".py") and self.names[name] == 1 and len(Path(path).stem) >= STEM_MIN:
            out.append(Path(path).stem)
        return out

    def named(self, path: str) -> set:
        if path not in self._named:
            ns = self.needles(path)
            self._named[path] = {t for t, text in self.texts.items() if t != path and any(n in text for n in ns)}
        return self._named[path]

    def _upward(self, start: set, through) -> set:
        """Every file reaching `start` by imports, continuing only past the files `through` accepts."""
        seen, todo = set(start), list(start)
        while todo:
            for a in self.importers.get(todo.pop(), ()):
                if a not in seen:
                    seen.add(a)
                    if through(a):
                        todo.append(a)
        return seen

    def upstream_tests(self, path: str) -> set:
        """THE DEDICATED TEST OF EVERY MODULE OF `src/` REACHING `path` AT ANY DEPTH, in any package (the lighter circuit,
        Vincent 2026-12-15; postmortem of the delivery circuit: `chart_indicators.py` reached `page_scripts.py` through
        `market_page.py`, and its test, `tests/test_pages_policy.py`, was first seen red in the full proof, #1722).
        Bounded: a reached module brings its test only when exactly one test file imports it — the climb over every
        importer's tests selects about 500 files for a module of the chart (measured on 3c305949), this one adds six."""
        if not (path.startswith("src/") and path.endswith(".py")):
            return set()
        out = set()
        for mod in self._upward({path}, lambda a: a.startswith("src/")):
            if mod == path or not mod.startswith("src/"):
                continue
            tests = {a for a in self.importers.get(mod, ()) if TEST_FILE.match(a) and (self.root / a).exists()}
            if len(tests) == 1:
                out |= tests
        return out

    def tests_of(self, path: str) -> set:
        """The test files the rule ties to one changed path (CADRAGE-r3 §2.2, rules 1–3)."""
        first = {path} | self.importers.get(path, set()) | self.named(path)
        #: 2. THROUGH ITS PACKAGE, AT ANY DEPTH
        m = re.match(r"^(src/openinterests/[^/]+/)", path)
        if m and path.endswith(".py"):
            pkg = m.group(1)
            for mod in self._upward({path}, lambda a: a.startswith(pkg)):
                if mod.startswith(pkg):
                    first |= {mod} | self.importers.get(mod, set())
        #: A SCRIPT OR A UNIT REACHED: the tests that import or name it
        for f in list(first):
            if f.startswith(("scripts/", "deploy/")):
                first |= self.named(f) | self.importers.get(f, set())
        #: 3. THROUGH THE TEST MODULES THEY IMPORT, AT ANY DEPTH
        found = set()
        for f in first:
            if f.startswith("tests/"):
                found |= self._upward({f}, lambda a: a.startswith("tests/"))
        return {t for t in found if TEST_FILE.match(t) and (self.root / t).exists()}

    def helpers_text(self, test: str) -> str:
        """A test file's text and every tests/ module it imports, at any depth."""
        seen, todo = {test}, [test]
        deps = collections.defaultdict(set)
        for b, importers in self.importers.items():
            for a in importers:
                deps[a].add(b)
        while todo:
            for b in deps.get(todo.pop(), ()):
                if b.startswith("tests/") and b not in seen:
                    seen.add(b)
                    todo.append(b)
        return "\n".join(self.texts.get(f, "") for f in sorted(seen))


def changed(base: str) -> list:
    got = subprocess.run(["git", "-C", str(ROOT), "diff", "--name-only", "--no-renames", "-z", f"{base}...HEAD"],
                         capture_output=True)
    if got.returncode != 0:
        raise SystemExit(f"ci_select: cannot diff against {base}: {got.stderr.decode(errors='replace').strip()}")
    return sorted(p for p in got.stdout.decode(errors="surrogateescape").split("\0") if p)


def _references(graph: Graph) -> set:
    return set(local_tests.references(graph.root / "tests"))


def select(paths: list, graph: "Graph | None" = None, *, said=None, conservative=False) -> "list | str":
    """`ALL`, or the sorted test files these paths concern, the capital core always among them. `said(path)` is told
    each path that pays ALL for want of a test (the job's log names it).
    CI checks every changed path, including documents. Historical replay retains its original exclusions."""
    graph = graph or Graph()
    if not conservative:
        paths = [p for p in paths if not DOCS.match(p)]
    if any(EVERY.match(p) for p in paths):
        return "ALL"
    picked, unplaced = set(), []
    for p in paths:
        if not conservative and TEXT.search(p):
            picked |= graph.tests_of(p)
            continue
        if p.startswith("tests/fixtures/"):
            picked |= _references(graph)
            continue
        if p in graph.unread:
            unplaced.append(f"{p} (not readable by the analysis)")
            continue
        got = graph.tests_of(p)
        if not got:
            unplaced.append(p)
        picked |= got
    if unplaced:
        for p in unplaced:
            (said or (lambda x: print(f"ci_select: ALL — no test placed for {x}", file=sys.stderr)))(p)
        return "ALL"
    picked |= {c for c in CORE if (graph.root / c).exists()}
    return sorted(picked)


def journeys(paths: list, graph: "Graph | None" = None, *, selected=None) -> "list | str":
    """What the journeys job plays with `-m journey`: ALL as above; else the selected files that hold a journey —
    a changed journey test included —; NONE when none."""
    graph = graph or Graph()
    got = selected if selected is not None else select(paths, graph, said=lambda _p: None)
    if got == "ALL":
        return "ALL"
    return [f for f in got if f not in CORE and JOURNEY.search(graph.texts.get(f, ""))] or "NONE"


def browser(paths: list, graph: "Graph | None" = None) -> "list | str":
    """The changed test files that drive a browser (they or the test modules they import): the journeys job plays
    their browser tests too (`-m "browser and not sdk_contract"`) — a changed browser test plays itself. NONE when none."""
    graph = graph or Graph()
    return [p for p in sorted(paths) if TEST_FILE.match(p) and (graph.root / p).exists()
            and BROWSER.search(graph.helpers_text(p))] or "NONE"


def render(paths: list, graph: "Graph | None" = None, *, selected=None) -> "list | str":
    """What the journeys job plays with `-m "render and not journey and not sdk_contract"`: THE SELECTED FILES HOLDING A
    RENDER TEST (`mark.render`), the capital core and the changed browser files apart (they play whole above). A red
    proof, 2026-12-01 (#1612 at 58021c7a): three render tests of `tests/test_entry_choice_page.py`, selected for a change
    of `market/chart.py`, played by no lane of the PR — the fast lane deselects `render`, the journeys lane played
    journeys and changed browser tests only. A selection of ALL plays them all (ALL): what rules every test rules them
    too. NONE when none."""
    graph = graph or Graph()
    got = selected if selected is not None else select(paths, graph, said=lambda _p: None)
    if got == "ALL":
        return "ALL"
    changed = browser(paths, graph)
    changed = set() if changed == "NONE" else set(changed)
    return [f for f in got if f not in CORE and f not in changed and RENDER.search(graph.texts.get(f, ""))] or "NONE"


def _line(got) -> str:
    return got if isinstance(got, str) else " ".join(got)


def replay(prs: list, graph: "Graph | None" = None) -> dict:
    """November's PRs on today's tree (CADRAGE-r3 §2.2): their categories, the share of the suite's test functions and
    of the journeys' a targeted PR pays. A path gone since is not judged (the tree is today's)."""
    graph = graph or Graph()
    tests = [t for t in graph.py if TEST_FILE.match(t)]
    count = {t: len(re.findall(r"^\s*(?:async )?def test_", graph.texts[t], re.M)) for t in tests}
    total = sum(count.values())
    jour = {t for t in tests if JOURNEY.search(graph.texts[t])}
    jtotal = sum(count[t] for t in jour) or 1
    cats, shares, jshares, unplaced = collections.Counter(), [], [], collections.Counter()
    for pr in prs:
        paths = [f["path"] for f in pr["files"] if (graph.root / f["path"]).exists() or f["path"].startswith("tests/fixtures/")]
        if not [p for p in paths if not DOCS.match(p)] and all(DOCS.match(f["path"]) for f in pr["files"]):
            cats["docs"] += 1
            continue
        if any(EVERY.match(f["path"]) for f in pr["files"]):
            cats["all: what rules every test"] += 1
            continue
        missed = []
        got = select(paths, graph, said=missed.append)
        if got == "ALL":
            cats["all: a path not placed"] += 1
            unplaced.update(missed)
            continue
        cats["targeted"] += 1
        shares.append(sum(count.get(t, 0) for t in got) / total)
        jshares.append(sum(count.get(t, 0) for t in got if t in jour and t not in CORE) / jtotal)

    def stats(xs):
        xs = sorted(xs)
        return {"mean": round(statistics.mean(xs), 3), "median": round(statistics.median(xs), 3),
                "p90": round(xs[int(0.9 * len(xs))], 3)} if xs else {}
    return {"prs": len(prs), "categories": dict(cats), "share": stats(shares), "journeys": stats(jshares),
            "no journey": sum(1 for x in jshares if x == 0), "unplaced": unplaced.most_common(15)}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--journeys", action="store_true")
    mode.add_argument("--browser", action="store_true")
    mode.add_argument("--outputs", action="store_true")
    mode.add_argument("--replay")
    a = ap.parse_args(argv)
    #: THE GRAPH IS READ AS CI RUNS IT: an older Python reads 3.12's syntax as unreadable files, and would pay ALL
    if sys.version_info < (3, 12):
        print("ci_select: Python 3.12 or later reads the graph (as CI) — not run", file=sys.stderr)
        return 2
    graph = Graph()
    if a.replay:
        print(json.dumps(replay(json.loads(Path(a.replay).read_text()), graph), indent=2, ensure_ascii=False))
        return 0
    if not a.base:
        ap.error("--base is required")
    paths = changed(a.base)
    if a.outputs:
        got = select(paths, graph, conservative=True)
        print(f"files={_line(got)}")
        print(f"journeys={_line(journeys(paths, graph, selected=got))}")
        print(f"browser={_line(browser(paths, graph))}")
        print(f"render={_line(render(paths, graph, selected=got))}")
    elif a.journeys:
        print(_line(journeys(paths, graph)))
    elif a.browser:
        print(_line(browser(paths, graph)))
    else:
        print(_line(select(paths, graph)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
