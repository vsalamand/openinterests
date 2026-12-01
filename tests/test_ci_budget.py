"""THE CI STAYS WITHIN ITS QUOTA, AND NOTHING LETS IT DRIFT BACK (Vincent, 2026-11-26: « optimiser la CI pour optimiser
les minutes et rester dans le quota » ; « que ce soit contrôlé automatiquement tout ça pour pas que ça se perde avec le
temps »). November 2026: 18 336 billed minutes for 3 000 included — every PR paid the whole suite (65 %) and every
journey (31 %), red runs to their end (22 %). Each guard below fails if the CI goes back: a PR pays the tests its change
concerns and stops at its first failure; its journeys only after green tests, only those concerned, none in economy
unless orders, accounts or execution change; the whole proof of a commit each night; the month's budget applied before
the next spending. Framing: openinterests-reviews/72-ci-budget/CADRAGE.md."""
from __future__ import annotations

import datetime as dt
import importlib.util
import sys
import types
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
TESTS = ROOT / ".github" / "workflows" / "tests.yml"
NIGHTLY = ROOT / ".github" / "workflows" / "browser-nightly.yml"
sys.path.insert(0, str(ROOT / "scripts"))
import ci_select  # noqa: E402


def _flow(p):
    f = yaml.safe_load(p.read_text())
    return f, f.get("on", f.get(True))


def _run(job: dict, name: str) -> str:
    return next(s["run"] for s in job["steps"] if s.get("name") == name)


def _module(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


# -- the workflows ----------------------------------------------------------------------------------------------------

def test_a_pr_pays_only_the_tests_its_change_concerns_and_stops_at_its_first_failure():
    f, _ = _flow(TESTS)
    lane = _run(f["jobs"]["select"], "Decide the lane from the paths the change touches")
    assert "scripts/ci_select.py --base" in lane and 'cat /tmp/selected >> "$GITHUB_OUTPUT"' in lane
    run = _run(f["jobs"]["fast"], "The fast suite, part ${{ matrix.shard }}")
    assert 'TARGET="$FILES"; STOP="-x"' in run and "python -m pytest $TARGET" in run and "$STOP" in run
    assert "python -m pytest tests -q" not in run                      # never the whole tree unconditionally


def test_the_journeys_are_decided_by_the_selection_and_skipped_when_none():
    """Lot 2 of discovery 79: `select` decides; the journeys' parts start with the fast suite, never after it."""
    f, _ = _flow(TESTS)
    select, part, verdict = f["jobs"]["select"], f["jobs"]["journey"], f["jobs"]["journeys"]
    assert {"journeys", "browser", "render", "files", "heavy", "lane"} <= set(select["outputs"])
    lane = _run(select, "Decide the lane from the paths the change touches")
    assert 'scripts/ci_select.py --base "$BASE" --outputs' in lane
    cond = ("needs.select.outputs.journeys != 'NONE' || needs.select.outputs.browser != 'NONE' || "
            "needs.select.outputs.render != 'NONE'")
    assert part["needs"] == "select" and part["if"] == cond
    assert f["jobs"]["fast"]["needs"] == "select"                       # together, never one after the other
    assert verdict["if"] == "${{ always() && (" + cond + ") }}"
    step = next(s for s in part["steps"] if s.get("name") == "The journeys in a browser, part ${{ matrix.shard }}")
    assert step["env"]["FILES"] == "${{ needs.select.outputs.journeys }}"
    assert "python -m pytest $TARGET" in step["run"] and '"$RC" -ne 5' in step["run"]


def test_downloads_are_cached():
    f, _ = _flow(TESTS)
    for name in ("fast", "heavy", "sdk", "inventory", "journey"):
        assert any("actions/cache@" in str(s.get("uses", "")) for s in f["jobs"][name]["steps"]), name


SDK_STEP = "Verify the SDK form contract in its exact environment"
#: THE FILES THAT CARRY THE SDK FORM CONTRACT TODAY (CADRAGE-r3 §2.1): two of them were named by no workflow, at no commit
SDK_FILES = {"tests/test_account_siwe.py", "tests/test_orders_actions.py", "tests/test_orders_sdk.py",
             "tests/test_probe_pilot.py", "tests/test_wiring_sdk_contract.py"}


def test_the_sdk_contract_is_found_by_its_marker_in_both_workflows():
    """CADRAGE-r3 §2.1: the SDK form contract is found by its marker, never by a list copied into a workflow — the
    byte-for-byte signature (`test_orders_sdk.py`, `test_orders_actions.py`) had never run in CI. One step, the same in
    `tests.yml` (each PR) and in the proof (the night)."""
    import subprocess
    from tests import conftest
    pr = _run(_flow(TESTS)[0]["jobs"]["sdk"], SDK_STEP)
    night = _run(_flow(NIGHTLY)[0]["jobs"]["sdk"], SDK_STEP)
    assert pr == night
    search = f"grep -rlF --include='test_*.py' '{conftest.SDK_CONTRACT_SEARCH}' tests"
    assert search in pr and '-m "sdk_contract and not retired"' in pr
    code = "\n".join(x for x in pr.splitlines() if not x.lstrip().startswith("#"))
    assert "tests/test_" not in code and "::test_" not in code                   # no file, no test copied in
    line = next(x for x in pr.splitlines() if search in x)
    found = subprocess.run(["bash", "-c", line.split("=", 1)[1].strip().removeprefix("$(").removesuffix(")")],
                           cwd=ROOT, capture_output=True, text=True, check=True).stdout.split()
    assert SDK_FILES <= set(found), found
    assert 'grep -qE "^SKIPPED "' in pr and 'SDK_RC' in pr                       # a skip or a collection error fails


def test_a_marked_test_outside_the_found_files_stops_the_collection(tmp_path):
    """CADRAGE-r3 §2.1: a test carrying `sdk_contract` from a file the step's search does not find (a marker given by a
    helper) would never run — every suite's collection stops on it, whatever its `-m`."""
    import subprocess
    tests = tmp_path / "tests"
    tests.mkdir()
    (tests / "__init__.py").write_text("")
    for helper in ("conftest.py", "part_wait.py"):
        (tests / helper).write_bytes((ROOT / "tests" / helper).read_bytes())
    #: the marker written in two pieces: this file is no SDK contract, and the step's search must not find it
    (tests / "test_found.py").write_text("import pytest\n\n\n@pytest.mark" ".sdk_contract\ndef test_a():\n    pass\n\n\n"
                                         "def test_b():\n    pass\n")
    env = dict(__import__("os").environ, PYTHONPATH=f"{ROOT / 'src'}:{tmp_path}")
    run = lambda *a: subprocess.run([sys.executable, "-m", "pytest", "tests", "-q", "-p", "no:cacheprovider", *a],  # noqa: E731
                                    cwd=tmp_path, env=env, capture_output=True, text=True, timeout=120)
    ok = run("-m", "not sdk_contract")
    assert ok.returncode == 0, ok.stdout + ok.stderr
    (tests / "marks.py").write_text("import pytest\n\nCONTRACT = getattr(pytest.mark, 'sdk_' + 'contract')\n")
    (tests / "test_hidden.py").write_text("from tests.marks import CONTRACT\n\n\n@CONTRACT\ndef test_c():\n    pass\n")
    for selection in (("-m", "not sdk_contract"), ("-m", "sdk_contract"), ()):
        stopped = run(*selection)
        assert stopped.returncode != 0 and "tests/test_hidden.py" in stopped.stdout + stopped.stderr, selection


#: THE MARKERS THAT SPLIT THE TREE BETWEEN THE PROOF'S JOBS (`render` brings `browser`: tests/conftest.py)
MARKERS = ("sdk_contract", "render", "heavy", "browser", "journey")


def _selections(flow: dict) -> list:
    """Every pytest run of the proof as `(job, what it plays, its -m expression)` — `tests` (the whole tree) or the SDK
    step's files found by their marker; any other target is returned as written, so that a test can refuse it."""
    import re
    out = []
    for name, job in flow["jobs"].items():
        for step in job["steps"]:
            run = step.get("run") or ""
            for m in re.finditer(r"python -m pytest (\S+)(.*?)-m (\"[^\"]+\"|\S+)", run.replace("\\\n", " "), re.S):
                #: A COLLECTION PLAYS NOTHING (`plan`'s inventory): never counted as a lane (review of abba9d7b)
                if "--collect-only" in m.group(2):
                    continue
                out.append((name, m.group(1), m.group(3).strip('"')))
    return out


def test_every_marker_combination_is_played_by_a_job_of_the_proof(tmp_path):
    """CADRAGE-r3 §2.1: the proof's selections are marker expressions over the WHOLE tree — every possible combination
    of the markers is played by at least one of them, so that a changed selection leaving a hole fails here."""
    import itertools
    from _pytest.mark.expression import Expression
    flow = _flow(NIGHTLY)[0]
    got = _selections(flow)
    runs = sum((s.get("run") or "").count("python -m pytest") - (s.get("run") or "").count("--collect-only")
               for j in flow["jobs"].values() for s in j["steps"])
    assert got and len(got) == runs, ("a pytest run of the proof is not read as `<target> … -m <expression>`", got)
    for job, target, _expr in got:
        assert target in ("tests", "$SDK_FILES"), (job, target)          # the whole tree, or the SDK contract found
    plays = [(job, Expression.compile(expr)) for job, target, expr in got
             if target == "tests" or expr == "sdk_contract and not retired"]
    for bits in itertools.product((False, True), repeat=len(MARKERS)):
        on = {m for m, b in zip(MARKERS, bits) if b}
        if "render" in on and "browser" not in on:
            continue
        matcher = lambda name, **kw: name in on  # noqa: E731
        assert any(e.evaluate(matcher) for _job, e in plays), f"tests marked {sorted(on)} are played by no job"


PROVED = "${{ inputs.sha || github.sha }}"
A, B = "a" * 40, "b" * 40


def test_every_job_of_the_proof_checks_out_the_whole_history():
    """The first titled proof of main (run 45907765348 on 443c4b6e, 2026-11-27) went red on 74 tests that read
    `origin/main` or the cleanup tags (the devbox's « origin/main illisible », the bricks registry): the exact commit was
    checked out shallow, without main's ref nor the tags — the PR's `tests` job has always taken the whole history."""
    f, _ = _flow(NIGHTLY)
    assert {"fast", "browser", "heavy", "sdk", "plan", "verify"} <= set(f["jobs"])
    for name in f["jobs"]:
        co = next(s for s in f["jobs"][name]["steps"] if str(s.get("uses", "")).startswith("actions/checkout@"))
        assert (co.get("with") or {}).get("fetch-depth") == 0, name


def test_the_proof_runs_and_names_one_exact_commit():
    """CADRAGE-r3 §2.1: `workflow_dispatch` takes the exact SHA; the run's title, each job's checkout and each job's first
    check (« HEAD is this SHA, and this SHA belongs to main ») read one expression — never a branch's moving head."""
    flow, on = _flow(NIGHTLY)
    assert on["workflow_dispatch"]["inputs"]["sha"]["type"] == "string"
    assert flow["run-name"] == f"browser-nightly {PROVED}"
    for name, job in flow["jobs"].items():
        checkout, check = job["steps"][0], job["steps"][1]
        assert checkout["uses"].startswith("actions/checkout@") and checkout["with"]["ref"] == PROVED, name
        assert check["name"] == "The exact commit, of main" and check["env"]["SHA"] == PROVED, name
        assert 'git rev-parse HEAD)" = "$SHA"' in check["run"] and "compare/$SHA...main" in check["run"], name
        assert "inputs.sha" not in check["run"]                         # never interpolated into the shell's text


def _green_jobs():
    return {n: "success" for n in _module("full_suite_green").needed()}


def _run_of(sha, **more):
    return dict({"databaseId": 7, "status": "completed", "conclusion": "success", "displayTitle": f"browser-nightly {sha}",
                 "headBranch": "main", "event": "workflow_dispatch", "createdAt": "2026-11-26T03:00:00Z"}, **more)


def test_a_commit_is_proven_only_by_a_finished_nightly_run_on_it_with_every_job_green():
    m = _module("full_suite_green")
    ok, why = m.proven(A, runs=lambda: [_run_of(A)], jobs_of=lambda i: _green_jobs())
    assert ok and "green" in why
    ok, why = m.proven(A, runs=lambda: [_run_of(A)], jobs_of=lambda i: dict(_green_jobs(), browser="failure"))
    assert not ok and "browser=failure" in why
    ok, why = m.proven(A, runs=lambda: [_run_of(A, status="in_progress")], jobs_of=lambda i: _green_jobs())
    assert not ok and "still" in why
    ok, why = m.proven(A, runs=lambda: [], jobs_of=lambda i: _green_jobs())
    assert not ok and "no browser-nightly run" in why


def test_a_run_red_overall_or_with_any_job_not_green_never_proves():
    """Codex code review of 255a8a47 (P2): a job of main's workflow absent from the checkout reading it was ignored —
    the run's own conclusion and every job it returned must be green, beside the jobs the workflow names."""
    m = _module("full_suite_green")
    ok, why = m.proven(A, runs=lambda: [_run_of(A, conclusion="failure")], jobs_of=lambda i: _green_jobs())
    assert not ok and "conclusion failure" in why
    ok, why = m.proven(A, runs=lambda: [_run_of(A)], jobs_of=lambda i: dict(_green_jobs(), later="failure"))
    assert not ok and "later=failure" in why


def test_a_run_titled_for_another_commit_never_proves_this_one():
    """The scheduled run's head is main's head; a run dispatched for B is titled B: neither proves A unless titled A —
    and never a run on another branch, whose workflow is not the proof's definition."""
    m = _module("full_suite_green")
    green = lambda i: _green_jobs()  # noqa: E731
    assert not m.proven(A, runs=lambda: [_run_of(B, headSha=A)], jobs_of=green)[0]
    assert not m.proven(A, runs=lambda: [_run_of(A + "0")], jobs_of=green)[0]
    assert not m.proven(A, runs=lambda: [_run_of(A, headBranch="ci/other")], jobs_of=green)[0]
    assert m.main(["a" * 7]) == 2                                      # a full SHA only


def test_the_needed_jobs_are_the_workflow_s_own():
    """A job added to the proof is required by the reader without a second edit: read from the workflow, never copied."""
    m = _module("full_suite_green")
    #: A LANE SPREAD OVER SEVERAL MACHINES (discovery 79): each part required by the name GitHub gives it
    flow = _flow(NIGHTLY)[0]["jobs"]
    parts = {f"{k} ({s})" for k, j in flow.items() for s in ((j.get("strategy") or {}).get("matrix") or {}).get("shard", [])}
    whole = {k for k, j in flow.items() if not (j.get("strategy") or {}).get("matrix")}
    assert set(m.needed()) == parts | whole
    assert {"browser (1)", "browser (4)", "fast (2)", "heavy (2)", "sdk", "plan", "verify"} <= set(m.needed())
    assert "NEEDED" not in (ROOT / "scripts" / "full_suite_green.py").read_text()
    ok, why = m.proven(A, runs=lambda: [_run_of(A)], jobs_of=lambda i: {n: "success" for n in m.needed()
                                                                        if n != "heavy (2)"})
    assert not ok and "heavy (2)=None" in why
    #: A RUN OF THE PROOF AS IT WAS (three whole jobs) never proves a commit once the proof is spread
    ok, why = m.proven(A, runs=lambda: [_run_of(A)], jobs_of=lambda i: {"fast": "success", "browser": "success",
                                                                        "heavy": "success"})
    assert not ok and "browser (1)=None" in why


def test_the_record_names_the_commit_its_run_and_its_jobs(tmp_path, monkeypatch, capsys):
    """`--record` writes what the Mainnet machine reads before installing (deploy/mainnet-env.sh, `proof_holds`)."""
    import json
    m = _module("full_suite_green")
    monkeypatch.setattr(m, "runs_listed", lambda: [_run_of(A)])
    monkeypatch.setattr(m, "jobs", lambda i: _green_jobs())
    assert m.main([A, "--record", str(tmp_path)]) == 0
    rec = json.loads((tmp_path / f"{A}.json").read_text())
    assert rec["commit"] == A and rec["run"] == 7 and rec["workflow"] == "browser-nightly.yml"
    assert rec["jobs"] == _green_jobs() and rec["read_at"].endswith("Z")
    assert "PROVEN" in capsys.readouterr().out
    monkeypatch.setattr(m, "jobs", lambda i: dict(_green_jobs(), heavy="cancelled"))
    assert m.main([B, "--record", str(tmp_path)]) == 1 and not (tmp_path / f"{B}.json").exists()

    def unread():
        raise RuntimeError("HTTP 502")
    monkeypatch.setattr(m, "runs_listed", unread)
    assert m.main([A]) == 2 and "not read" in capsys.readouterr().out


def test_the_night_is_the_whole_proof_of_a_commit():
    f, on = _flow(NIGHTLY)
    assert on["schedule"] and "workflow_dispatch" in on
    fast = f["jobs"]["fast"]
    assert "python -m pytest tests" in _run(fast, "The whole fast suite, part ${{ matrix.shard }} of 2")
    assert "sdk_contract" in _run(f["jobs"]["sdk"], "Verify the SDK form contract in its exact environment")
    assert {"fast", "browser", "heavy", "sdk"} <= set(f["jobs"])
    #: THE VERIFIER IS A JOB OF THE PROOF: every part's outcomes held against every test collected, its refusal a red
    verify = f["jobs"]["verify"]
    assert set(verify["needs"]) == set(f["jobs"]) - {"verify"} and verify["if"] == "${{ !cancelled() }}"
    #: JUDGED BY THE DEFINITION THAT RAN (review of abba9d7b): main's verifier and parts, at `github.workflow_sha`,
    #: never the proved commit's own copy
    judge = _run(verify, "Every required test played, in its part")
    assert 'git show "$WORKFLOW_SHA:scripts/proof_coverage.py"' in judge
    assert 'git show "$WORKFLOW_SHA:.github/workflows/browser-nightly.yml"' in judge
    assert verify["steps"][-1]["env"]["WORKFLOW_SHA"] == "${{ github.workflow_sha }}"


# -- the selection ----------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("path", ["tests/conftest.py", "pyproject.toml", ".github/workflows/tests.yml",
                                  "scripts/ci_select.py", "scripts/local_tests.py"])
def test_what_rules_every_test_pays_the_whole_suite(path):
    assert ci_select.select([path]) == "ALL"


def test_a_source_change_pays_its_tests_and_the_capital_core():
    """Its own tests, those of its package's dependants, the core — never ALL; never the whole tree either (CADRAGE-r3
    §2.2: the selection is an economy measured on November's PRs, `ci_select.py --replay`)."""
    got = ci_select.select(["src/openinterests/market/candles.py"], _graph())
    assert isinstance(got, list) and set(ci_select.CORE) <= set(got) and "tests/test_capture_own_slice.py" in got
    assert len(got) < len([t for t in _graph().py if ci_select.TEST_FILE.match(t)])


def test_a_script_is_concerned_by_the_tests_that_name_it():
    assert "tests/test_state_backup.py" in ci_select.select(["scripts/machine/state_backup.py"], _graph())


def test_a_pinned_reference_changed_pays_every_reference_test():
    assert set(ci_select.local_tests.references()) <= set(ci_select.select(["tests/fixtures/ux/registry.json"]))


def test_the_capital_core_names_files_that_exist():
    for f in ci_select.CORE:
        assert (ROOT / f).exists(), f


def test_a_changed_journey_test_plays_itself():
    """Codex framing review, 2026-11-26: a journey test changed gave `NONE`."""
    got = ci_select.journeys(["tests/test_account_open_orders_journey.py"], _graph())
    assert "tests/test_account_open_orders_journey.py" in got


@pytest.mark.parametrize("changed", ["src/openinterests/orders/relay.py", "src/openinterests/app/web_decide.py",
                                     "scripts/machine/dashboard_server.py"])
def test_the_servers_exposing_orders_reach_the_journeys_of_their_scenes(changed):
    """Codex framing reviews, 2026-11-26: orders/relay.py and app/web_decide.py missed a journey reaching them through a
    shared scene — reached now by the test modules the journey imports (CADRAGE-r3 §2.2, rule 3), no list of sensitive
    folders."""
    assert "tests/test_account_open_orders_journey.py" in ci_select.journeys([changed], _graph())


def test_no_journey_when_no_journey_is_concerned():
    assert ci_select.journeys(["scripts/machine/state_backup.py"], _graph()) == "NONE"


_GRAPH = []


def _graph():
    """One graph of the repository for the selection's tests (it reads every Python file once)."""
    if not _GRAPH:
        _GRAPH.append(ci_select.Graph())
    return _GRAPH[0]


@pytest.mark.parametrize("changed, consumer", [
    ("tests/test_asset_page.py", "tests/test_account_open_orders_journey.py"),
    ("tests/test_orders_enable_journey.py", "tests/test_account_open_orders_journey.py"),
    ("tests/test_parcours_common.py", "tests/test_asset_page_references.py"),
    ("tests/test_parcours_common.py", "tests/test_four_journeys_references.py"),
])
def test_a_changed_shared_test_module_selects_its_consumers_at_any_depth(changed, consumer):
    """Codex code review of 22f1f855 (P2): a test module others import — a scene, a double, a shared browser — changed:
    every test importing it, at any depth, plays; its journeys in the journeys job."""
    got = ci_select.select([changed], _graph())
    assert consumer in got and changed in got, got
    if "journey" in consumer and "references" not in consumer:
        assert consumer in ci_select.journeys([changed], _graph())


def test_a_change_selects_the_tests_of_its_package_s_dependants():
    """CADRAGE-r3 §2.2, rule 2: `ideas/pivot4h.py` changed — `ideas/plans.py` imports it, and a test of `plans` that never
    names `pivot4h` plays: a package's responsibility guarded by its real border, for every package."""
    text = (ROOT / "tests" / "test_execution_partial_fills.py").read_text()
    assert "pivot4h" not in text and "openinterests.ideas" in text
    assert "tests/test_execution_partial_fills.py" in ci_select.select(["src/openinterests/ideas/pivot4h.py"], _graph())
    #: and orders' own: sizing changed, a test of the relay that imports it
    assert "tests/test_account_routes.py" in ci_select.select(["src/openinterests/orders/sizing.py"], _graph())


#: PATHS NO FILE NAMES — written in pieces, or this file would name them
NOWHERE = ["src/openinterests/app/vendor/" + "x.js", "deploy/nothing-" + "names-me.conf",
           "scripts/nothing_names_" + "me_at_all.py", "web/nothing/" + "named.css"]


@pytest.mark.parametrize("path", NOWHERE)
def test_a_path_nothing_places_pays_everything(path):
    """CADRAGE-r3 §2.2: a changed path no rule ties to a test pays ALL, the path said — never « the core alone »
    (reproduced on 22f1f855: a non-Python file under src/ chose the 11 files of the core)."""
    said = []
    assert ci_select.select([path], _graph(), said=said.append) == "ALL" and said == [path]
    assert ci_select.select([path, "src/openinterests/market/candles.py"], _graph(), said=said.append) == "ALL"


def test_a_non_python_file_under_src_is_placed_by_the_tests_that_name_it():
    got = ci_select.select(["src/openinterests/orders/signer/signer.js"], _graph())
    assert got == "ALL" or set(got) - set(ci_select.CORE), got


def test_a_text_plays_the_tests_that_name_it_and_never_pays_everything():
    skill = ".claude/skills/livraison/SKILL.md"
    got = ci_select.select([skill, "." + "claude/skills/nothing/" + "NOWHERE.md"], _graph())
    assert got != "ALL" and "tests/test_ci_budget.py" in got


def test_a_python_file_the_analysis_cannot_read_pays_everything(tmp_path):
    for rel, text in {"src/openinterests/__init__.py": "", "src/openinterests/x.py": "def broken(:\n",
                      "tests/test_x.py": "from openinterests import x\n", "tests/test_ci_budget.py": ""}.items():
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_text(text)
    import subprocess
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    subprocess.run(["git", "-C", str(tmp_path), "add", "-A"], check=True)
    g = ci_select.Graph(tmp_path)
    said = []
    assert ci_select.select(["src/openinterests/x.py"], g, said=said.append) == "ALL" and "not readable" in said[0]


def test_a_changed_browser_test_is_played_by_the_journeys_job():
    """Codex framing review, 2026-11-26: a changed browser test that is no journey was played by no PR job."""
    assert ci_select.browser(["tests/test_markets_columns_browser.py", "tests/test_pr_says.py"], _graph()) == [
        "tests/test_markets_columns_browser.py"]
    assert ci_select.browser(["tests/test_pr_says.py", "src/openinterests/app/ui.py"], _graph()) == "NONE"
    f, _ = _flow(TESTS)
    step = next(s for s in f["jobs"]["journey"]["steps"] if s.get("name") == "The journeys in a browser, part ${{ matrix.shard }}")
    run = step["run"]
    assert step["env"]["CHANGED_BROWSER"] == "${{ needs.select.outputs.browser }}"
    assert 'MARKS="browser and not sdk_contract and not retired"' in run and '-m "$MARKS"' in run


def test_the_render_tests_of_the_selection_play_in_the_pr():
    """A RED PROOF, 2026-12-01 (#1612 at 58021c7a): a change of `market/chart.py` selected
    `tests/test_entry_choice_page.py`, whose tests are all `render` tests — the fast lane deselects them, the journeys
    lane played journeys and changed browser tests only: three of them failed in the nightly proof first. The selected
    files holding a render test play their render tests in the journeys job; the capital core and the changed browser
    files apart; a selection of ALL plays them all (review of 8a410b67: a PR touching `chart.py` and a workflow
    played none)."""
    g = _graph()
    got = ci_select.render(["src/openinterests/market/chart.py"], g)
    assert "tests/test_entry_choice_page.py" in got and not set(ci_select.CORE) & set(got)
    assert all(ci_select.RENDER.search(g.texts[f]) for f in got)
    changed = "tests/test_entry_choice_page.py"
    assert changed not in ci_select.render([changed], g) and changed in ci_select.browser([changed], g)
    assert ci_select.render(["tests/conftest.py", "src/openinterests/market/chart.py"], g) == "ALL"
    assert ci_select.render(["tests/test_pr_says.py"], g) == "NONE"
    #: THE JOURNEYS JOB PLAYS THEM, collected by the inventory, counted in its parts
    f, _ = _flow(TESTS)
    lane = _run(f["jobs"]["select"], "Decide the lane from the paths the change touches")
    assert "render=NONE" in lane and 'n=$(( $(words "$J") + $(words "$B") + $(words "$R") ))' in lane
    marks = '-m "render and not journey and not sdk_contract and not retired"'
    step = next(s for s in f["jobs"]["journey"]["steps"] if s.get("name") == "The journeys in a browser, part ${{ matrix.shard }}")
    assert step["env"]["RENDER"] == "${{ needs.select.outputs.render }}"
    assert 'if [ "$RENDER" = ALL ]; then RT=tests; else RT="$RENDER"; fi' in step["run"]
    assert "python -m pytest $RT $OUT" in step["run"] and marks in step["run"]
    inventory = _run(f["jobs"]["inventory"], "Collect the selection, lane by lane")
    assert "python -m pytest $RT --collect-only" in inventory and marks in inventory


def test_a_journey_played_by_the_journeys_step_is_not_played_again_by_the_changed_browser_step():
    """Cause: CI run 46274452380 (#1568): the 333 journeys passed in 20 min, then the changed browser tests played those
    of the changed files again, and the job was cut at its 25 minutes twice — a green head never merged."""
    f, _ = _flow(TESTS)
    run = _run(f["jobs"]["journey"], "The journeys in a browser, part ${{ matrix.shard }}")
    second = run[run.index("A CHANGED BROWSER TEST PLAYS ITSELF"):]
    assert 'if [ "$FILES" != NONE ]; then MARKS="$MARKS and not journey"; fi' in second


def test_the_selection_lives_on_one_graph_without_a_list_of_sensitive_folders():
    text = (ROOT / "scripts" / "ci_select.py").read_text()
    for gone in ("GUARDED", "through_helpers", "named_by"):
        assert gone not in text, gone


# -- the budget and the proof -------------------------------------------------------------------------------------------

def test_the_month_s_budget_is_said_day_by_day_and_over_is_flagged():
    m = _module("actions_minutes")
    runs = {"1": {"created_at": "2026-12-10T10:00:00Z", "jobs": [{"min": 900}]},
            "2": {"created_at": "2026-12-11T10:00:00Z", "jobs": [{"min": 40}]}}
    s = m.summary(runs, today=dt.date(2026, 12, 11))
    assert round(s["daily"]) == 97 and round(s["prorata"]) == round(3000 * 11 / 31) and s["today"] == 40
    assert s["over"] is False and "within" in m.line(s)
    s = m.summary({"1": {"created_at": "2026-12-02T10:00:00Z", "jobs": [{"min": 400}]}}, today=dt.date(2026, 12, 2))
    assert s["over"] is True and "OVER BUDGET" in m.line(s)


def test_no_budget_switch_lives_in_the_ci():
    """CADRAGE-r3 §2.3: no home-made brake — a variable or mode that removes checks according to a counter (applied after
    the merge, on a counter that can miss spending, keeping a stale policy when its reading failed). The form of the CI
    reduces the cost; GitHub's budget alerts (Vincent, 2026-11-26: alerts only, never a stop); the counter observes."""
    for f in [*(ROOT / ".github" / "workflows").glob("*.yml"), *(ROOT / "scripts").glob("*.py"),
              *(ROOT / "scripts").glob("*.sh")]:
        assert "CI_" + "ECONOMY" not in f.read_text(), f
    assert "guarded" not in TESTS.read_text()
    assert "--apply" not in (ROOT / "scripts" / "actions_minutes.py").read_text()
    merge = (ROOT / "scripts" / "merge_when_green.sh").read_text()
    assert "budget --apply" not in merge and "COST DRIFT" in merge
    assert "^journeys\\s+pass" not in merge and "^journeys\\s+(pass|skipping)" in merge


def test_the_description_is_judged_at_merge_without_a_billed_job():
    """CADRAGE-r3 §2.3: `pr-says.yml` billed a minute at each opening, push and edit of a description (≈ 1 520 minutes
    a month measured); the merge script — the one path of a merge, already the only one requiring it — runs
    `scripts/pr_says.py` itself on the description and the files of the head it merges: the same refusal, no minute."""
    assert not (ROOT / ".github" / "workflows" / "pr-says.yml").exists()
    merge = (ROOT / "scripts" / "merge_when_green.sh").read_text()
    assert 'pr_says.py" "$body" "$files"' in merge and "gh pr diff \"$PR\" --name-only" in merge
    assert "^says" not in merge and "pr-says.yml" not in merge
    for f in ("scripts/pr_says.py", "CLAUDE.md", ".claude/skills/livraison/SKILL.md"):
        assert "pr-says" not in (ROOT / f).read_text(), f


NOW = dt.datetime(2026, 11, 27, 9, 0, tzinfo=dt.timezone.utc)


def _proof_run(rid, hours_ago, conclusion="success", event="schedule", sha=A, head=None):
    """A finished proof: of `sha`, dispatched while main's head was `head` (itself, for a proof of main's head)."""
    at = (NOW - dt.timedelta(hours=hours_ago)).strftime("%Y-%m-%dT%H:%M:%SZ")
    return {"databaseId": rid, "status": "completed", "conclusion": conclusion, "displayTitle": f"browser-nightly {sha}",
            "headBranch": "main", "event": event, "createdAt": at, "startedAt": at, "headSha": head or sha}


@pytest.mark.parametrize("case, runs, want", [
    ("red", [_proof_run(2, 6, "failure"), _proof_run(1, 30)], "red"),
    ("older than 36 h", [_proof_run(1, 37)], "37 h old"),
    ("absent", [], "no finished proof of main"),
    ("still going only", [dict(_proof_run(1, 1), status="in_progress", conclusion="")], "no finished proof of main"),
    ("unreadable", None, None),
    ("replaced by a proof run by hand", [_proof_run(3, 2, event="workflow_dispatch", sha=B), _proof_run(2, 30, "failure")],
     None),
    #: Codex adversarial reviews of b1f2abc4 and 255a8a47 (high): an older commit re-proven green — once, or more
    #: than any window of runs — after main's head failed its proof: a proof for Mainnet, never the queue's
    ("an older commit re-proven green", [_proof_run(4, 1, event="workflow_dispatch", sha=A, head=B),
                                         _proof_run(3, 6, "failure", sha=B)], "red"),
    ("an older commit re-proven 25 times", [_proof_run(10 + k, 1, event="workflow_dispatch", sha=A, head=B)
                                            for k in range(25)] + [_proof_run(3, 6, "failure", sha=B)], "red"),
    ("only proofs of older commits", [_proof_run(4, 1, event="workflow_dispatch", sha=A, head=B)],
     "no finished proof of main"),
    ("the commits since unreadable", [_proof_run(1, 1)], None),
    #: Codex code review of 547777b8 (P1): main's older scheduled proof RE-RUN by hand after the newer one failed — GitHub
    #: keeps its SHA and title, and moves its start: the order is the dispatch's, never the latest start
    ("an older proof of main re-run after a newer red one",
     [dict(_proof_run(1, 30), startedAt=(NOW - dt.timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ")),
      _proof_run(3, 6, "failure", sha=B)], "red"),
])
def test_main_without_a_fresh_green_proof_stops_the_merge_line(case, runs, want):
    """CADRAGE-r3 §2.6: before any merge, a finished proof of a commit of main, green, started within 36 hours — the
    night stayed red from 20 to 26 November while PRs kept merging. Red, too old, absent (GitHub may delay or drop a
    scheduled run) or unreadable: refused, the red jobs or the age said, and the commits since the last green proof."""
    m = _module("full_suite_green")

    def listed():
        if runs is None:
            raise RuntimeError("HTTP 502")
        return runs
    jobs = lambda i: {"fast": "success", "browser": "failure", "heavy": "cancelled"}  # noqa: E731

    def since(sha):
        """The commits of main since `sha`: B is main's head, A four commits behind it."""
        if case == "the commits since unreadable":
            raise RuntimeError("HTTP 502")
        return {A: 4, B: 0}[sha]
    if case == "unreadable":
        with pytest.raises(RuntimeError):
            m.main_fresh(runs=listed, jobs_of=jobs, now=NOW, ahead=since)
        return
    ok, why = m.main_fresh(runs=listed, jobs_of=jobs, now=NOW, ahead=since)
    if want is None:
        assert ok, why
        if case == "the commits since unreadable":
            return
        return
    assert not ok and want in why, why
    if case == "red":
        assert "browser=failure" in why and "heavy=cancelled" in why
        assert "4 commit(s) of main since the last green proof" in why
    if case == "the commits since unreadable":
        assert ok
    if case == "an older commit re-proven green":
        assert f"{B[:8]}) is red" in why, why


def test_the_merge_script_asks_main_s_fresh_proof_and_its_way_out():
    merge = (ROOT / "scripts" / "merge_when_green.sh").read_text()
    assert 'full_suite_green.py" --main-fresh' in merge and "--repairs-night" in merge
    assert "gh workflow run browser-nightly.yml --ref main" in merge
    assert merge.count("fresh_or_refused") >= 3                       # defined, at the start, before `gh pr merge`
    assert merge.rindex("fresh_or_refused") < merge.index('if gh pr merge "$PR" --merge')


def test_the_freshness_follows_the_proof_s_schedule():
    """The age a proof may have is the proof's cadence plus a margin: a cron changed without it fails here."""
    import re
    m = _module("full_suite_green")
    cron = _flow(NIGHTLY)[1]["schedule"][0]["cron"]
    minute, hour, dom, month, dow = cron.split()
    assert re.fullmatch(r"\d+", minute) and re.fullmatch(r"\d+", hour) and (dom, month, dow) == ("*", "*", "*"), \
        f"the proof's cadence is no longer daily ({cron}): FRESH_HOURS must follow it"
    assert m.CADENCE_HOURS == 24 and m.FRESH_HOURS == m.CADENCE_HOURS + m.MARGIN_HOURS == 36


def test_the_delivery_skill_names_the_proof_never_tests_yml():
    """CADRAGE-r3 §2.1: `tests.yml` run by hand does not prove a commit (it plays no browser test but the journeys) —
    neither the Mainnet skill nor the Mainnet rule recommends it; the skill names the proof and its record."""
    skill = (ROOT / ".claude" / "skills" / "deployer-mainnet" / "SKILL.md").read_text()
    rules = (ROOT / ".claude" / "rules" / "mainnet.md").read_text() + (ROOT / ".claude" / "skills" / "livraison" / "SKILL.md").read_text()
    assert "gh workflow run tests.yml" not in skill + rules
    assert "scripts/full_suite_green.py <sha>" in skill and "browser-nightly.yml --ref main -f sha=<sha>" in skill
    assert "scripts/full_suite_green.py <sha> --record" in rules
    assert "deploy/mainnet-env.sh replace <sha>" in skill and "apply <sha>" in skill
    tests_yml = TESTS.read_text()
    assert "before any Mainnet installation" not in tests_yml and "avant toute installation Mainnet" not in tests_yml


BACKUP = ROOT / ".github" / "workflows" / "backup.yml"


def _signal(tmp_path, ping: str, result: str):
    """The backup's signal step run as written, with a fake curl recording its arguments."""
    import os
    import subprocess
    step = _flow(BACKUP)[0]["jobs"]["report"]["steps"][0]
    bin_ = tmp_path / "bin"
    bin_.mkdir(exist_ok=True)
    (bin_ / "curl").write_text('#!/bin/sh\nprintf "%s\\n" "$*" >> "$CURL_LOG"\n')
    (bin_ / "curl").chmod(0o755)
    log = tmp_path / "curl.log"
    env = dict(os.environ, PATH=f"{bin_}:{os.environ['PATH']}", CURL_LOG=str(log), PING=ping, RESULT=result)
    done = subprocess.run(["bash", "-c", step["run"]], env=env, capture_output=True, text=True)
    return step, done, (log.read_text() if log.exists() else "")


def test_the_backup_reports_each_verified_archive_outside_actions(tmp_path):
    """CADRAGE-r3 §2.3: a backup that stops — Actions stopped, a machine unreachable, an archive refused — must be seen
    outside Actions (Vincent, 2026-11-26). After both machines' archives, one signal to a healthchecks.io check (its
    address the secret OI_BACKUP_PING_URL): success only when every archive was kept, `/fail` otherwise, nothing when
    Actions does not run — its absence alerts. Without the secret, said, never a failure; the address never printed."""
    flow = _flow(BACKUP)[0]
    job = flow["jobs"]["report"]
    assert job["needs"] == "backup" and job["if"] == "always()"
    step, done, calls = _signal(tmp_path, "", "success")
    assert step["env"] == {"PING": "${{ secrets.OI_BACKUP_PING_URL }}", "RESULT": "${{ needs.backup.result }}"}
    assert "secrets." not in step["run"]                                    # the secret reaches the shell as a variable
    assert done.returncode == 0 and "OI_BACKUP_PING_URL is not set" in done.stdout and calls == ""
    url = "https://hc-ping.example/secret-uuid-never-printed"
    step, done, calls = _signal(tmp_path, url, "success")
    assert done.returncode == 0 and calls.split()[-1] == url and url not in done.stdout + done.stderr
    (tmp_path / "curl.log").unlink()
    step, done, calls = _signal(tmp_path, url, "failure")
    assert done.returncode == 0 and calls.split()[-1] == f"{url}/fail" and url not in done.stdout + done.stderr
    assert flow["jobs"]["backup"]["strategy"]["fail-fast"] is False         # one machine's failure never hides the other


def test_a_collection_of_the_plan_plays_no_test_and_counts_for_no_lane():
    """Fresh-context review of abba9d7b: `plan`'s `--collect-only` lines read as lanes playing `not sdk_contract` and
    `sdk_contract` — the marker test passed whatever the lanes selected. A collection plays nothing."""
    got = _selections(_flow(NIGHTLY)[0])
    assert not [g for g in got if g[0] == "plan"], got
    assert {"browser", "fast", "heavy", "sdk"} == {job for job, _t, _e in got}


def test_the_pr_s_two_verdicts_hold_every_part_against_the_selection_and_never_read_green_when_skipped():
    """Lot 2 of discovery 79 (Vincent: « Garde la même couverture requise »): the checks Vincent's tools read keep their
    names — `tests` (the ruleset's) and `journeys` (the merge script's) —; each holds its parts' outcomes against the
    selection collected apart (`inventory`), by node id (scripts/proof_coverage.py). `tests` ALWAYS runs: a skipped
    required check reads green, a cancelled run must read red."""
    f, _ = _flow(TESTS)
    jobs = f["jobs"]
    assert {"select", "inventory", "fast", "heavy", "sdk", "journey", "tests", "journeys"} == set(jobs)
    assert jobs["tests"]["if"] == "${{ always() }}"
    assert set(jobs["tests"]["needs"]) == {"select", "inventory", "fast", "heavy", "sdk"}
    assert set(jobs["journeys"]["needs"]) == {"select", "inventory", "journey"}
    green = _run(jobs["tests"], "Every part green")
    assert '("success", "skipped")' in green and "toJSON(needs)" in str(jobs["tests"]["steps"])
    judge = _run(jobs["tests"], "Every test of the selection played, the SDK contract in its part")
    assert "scripts/proof_coverage.py verdict --parts" in judge and "--lenient fast,heavy" in judge
    jj = _run(jobs["journeys"], "Every journey of the selection played")
    assert "--no-sdk" in jj and "--lenient" not in jj                       # a journey skipped is refused, as before
    for key in ("fast", "heavy", "journey"):
        assert "fromJSON(needs.select.outputs." in str(jobs[key]["strategy"]["matrix"]["shard"]), key
    inv = _run(jobs["inventory"], "Collect the selection, lane by lane")
    assert "|| [ $? -eq 5 ]" in inv and "|| true" not in inv.replace('grep -E "^tests/.*::" || true', "")
    #: A LANE SELECTED THAT COLLECTS NOTHING IS RED, as pytest's 5 was before (fresh-context review of 6be79a51: the
    #: heavy perimeter touched with every heavy marker gone read green)
    assert '[ "$FILES" != NONE ] && [ "$NFAST" -eq 0 ]' in inv and '[ -n "$HEAVY" ] && [ "$NHEAVY" -eq 0 ]' in inv
    #: A PART RE-RUN IN THE SAME RUN (the merge script re-runs failed journeys once) replaces its outcomes
    for key in ("fast", "heavy", "sdk", "journey"):
        up = next(s for s in jobs[key]["steps"] if str(s.get("uses", "")).startswith("actions/upload-artifact@"))
        assert up["with"].get("overwrite") is True, key
