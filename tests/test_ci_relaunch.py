"""NO RERUN, NO RELAUNCH WHOSE INPUTS DID NOT CHANGE, REFUSED BY THE TOOLING (Vincent, 2026-12-06: « Il ne doit pas être
possible de garder les process de livraison lents et longs » — refus de `gh run rerun` et des relances sans changement
des entrées). The refusal lives in the workflow itself, whatever harness dispatches it: the Claude Code hook
(`scripts/proof_dispatch_guard.py`) sees only Claude's own commands. Each job of the Mainnet proof (`browser-nightly.yml`) opens
on the same step: an attempt after the first is refused, and so is a run of a SHA a completed run on main already
answered under the same definition — a success, or a failure where a lane's tests ran and failed (the failure is
theirs), cancelled after such a failure included (by hand; `scripts/deliver.py` no longer cancels it). A run
cancelled before, or whose lanes never ran their tests (the spending limit, a runner lost, even after `plan`:
Opus review of #1640, C2), answered nothing."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
FLOWS = ROOT / ".github" / "workflows"
NIGHTLY = FLOWS / "browser-nightly.yml"
STEP = "No rerun, no relaunch whose inputs did not change"
SHA, MAIN, OLD_MAIN, ME = "a" * 40, "b" * 40, "c" * 40, 900
TITLE = f"browser-nightly {SHA}"

#: A `gh` THAT ANSWERS FROM A FILE: the runs listed, each run's jobs, the definition's blob at a commit
FAKE_GH = r"""#!/usr/bin/env python3
import json, os, sys
a = sys.argv[1:]
with open(os.environ["FAKE_CALLS"], "a") as f:
    f.write(" ".join(a) + "\n")
said = json.load(open(os.environ["FAKE_GH"]))
if a[:2] == ["run", "list"]:
    print(json.dumps(said["runs"]))
elif a[:2] == ["run", "view"]:
    print(json.dumps({"jobs": said["jobs"][a[2]]}))
elif a[0] == "api" and "/contents/" in a[1]:
    print(json.dumps({"sha": said["definitions"][a[1].rsplit("ref=", 1)[1]]}))
else:
    sys.exit(f"unexpected gh {a}")
"""


def flow(path: Path) -> dict:
    return yaml.safe_load(path.read_text())


#: THE DAILY RUN'S GATE (2026-12-17): it plays no test and decides whether the others run; a scheduled run on a head
#: already answered must end without a red, so it never opens on the refusal
GATE = "due"


def first_steps(path: Path) -> dict:
    return {name: job["steps"][0] for name, job in flow(path)["jobs"].items() if name != GATE}


def test_every_job_of_the_proof_opens_on_the_refusal():
    steps = first_steps(NIGHTLY)
    assert set(steps) == set(flow(NIGHTLY)["jobs"]) - {GATE} and len(steps) >= 6
    #: AND EVERY JOB THAT PLAYS OR JUDGES A TEST RUNS ONLY WHEN THE GATE SAYS SO
    for name, job in flow(NIGHTLY)["jobs"].items():
        if name != GATE:
            assert GATE in ([job["needs"]] if isinstance(job["needs"], str) else job["needs"]), name
            assert "needs.due.outputs.prove == 'true'" in job["if"], name
    assert all(s.get("name") == STEP for s in steps.values()), {k: s.get("name") for k, s in steps.items()}
    assert len({json.dumps(s, sort_keys=True) for s in steps.values()}) == 1      # one step, every job


@pytest.mark.parametrize("path", [FLOWS / "qa.yml", FLOWS / "tests.yml"])
def test_the_other_dispatched_checks_refuse_an_attempt_after_the_first(path, tmp_path):
    for name, step in first_steps(path).items():
        script = tmp_path / f"{name}.sh"
        script.write_text(step["run"])
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        got = subprocess.run(["bash", str(script)], env=dict(env, GITHUB_RUN_ATTEMPT="2", GITHUB_SHA=SHA),
                             capture_output=True, text=True)
        assert got.returncode == 1 and "::error::" in got.stdout, (path.name, name)
        assert subprocess.run(["bash", str(script)], env=dict(env, GITHUB_RUN_ATTEMPT="1", GITHUB_SHA=SHA),
                              capture_output=True, text=True).returncode == 0


def run_step(tmp_path, *, attempt="1", runs=(), jobs=None, definitions=None):
    """The proof's first step, run as GitHub runs it, `gh` answering from `runs`, `jobs` and `definitions`."""
    step = first_steps(NIGHTLY)["plan"]
    script = tmp_path / "step.sh"
    script.write_text(step["run"])
    bin_ = tmp_path / "bin"
    bin_.mkdir(exist_ok=True)
    gh = bin_ / "gh"
    gh.write_text(FAKE_GH.replace("/usr/bin/env python3", sys.executable, 1))
    gh.chmod(0o755)
    answers = tmp_path / "gh.json"
    answers.write_text(json.dumps({"runs": list(runs), "jobs": jobs or {},
                                   "definitions": definitions or {MAIN: "d1", OLD_MAIN: "d1"}}))
    calls = tmp_path / "calls"
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(PATH=f"{bin_}:{env['PATH']}", FAKE_GH=str(answers), FAKE_CALLS=str(calls), GITHUB_RUN_ATTEMPT=attempt,
               GITHUB_RUN_ID=str(ME), GITHUB_SHA=MAIN, RUNNER_TEMP=str(tmp_path), SHA=SHA, GH_TOKEN="t",
               REPO="o/r")
    env.update({k: str(v) for k, v in step.get("env", {}).items() if k not in ("SHA", "GH_TOKEN", "REPO")})
    got = subprocess.run(["bash", str(script)], env=env, capture_output=True, text=True, timeout=30)
    return got, (calls.read_text() if calls.exists() else "")


def earlier(run_id=800, *, conclusion="success", status="completed", title=TITLE, head=OLD_MAIN, branch="main"):
    return {"databaseId": run_id, "displayTitle": title, "headSha": head, "status": status, "conclusion": conclusion,
            "headBranch": branch}


def lane(name, step, conclusion):
    """A lane's job as `gh run view --json jobs` gives it: its steps and theirs conclusions."""
    return {"name": name, "conclusion": conclusion,
            "steps": [{"name": "Set up job", "conclusion": "success"},
                      {"name": STEP, "conclusion": "success"},
                      {"name": "The exact commit, of main", "conclusion": "success"},
                      {"name": step, "conclusion": conclusion}]}


#: THE TESTS OF A LANE FAILED: its tests ran and answered
TESTS_RED = [{"name": "plan", "conclusion": "success", "steps": []},
             lane("fast (1)", "The whole fast suite, part 1 of 2", "failure")]


def _skipped():
    """A scheduled run whose head was already answered: its gate green, every other job skipped."""
    return [{"name": "due", "conclusion": "success", "steps": [{"name": "The head not answered yet",
                                                                "conclusion": "success"}]},
            {"name": "plan", "conclusion": "skipped", "steps": []}, {"name": "verify", "conclusion": "skipped",
                                                                      "steps": []}]


def _green():
    return [{"name": "due", "conclusion": "success", "steps": []}, {"name": "plan", "conclusion": "success", "steps": []},
            lane("fast (1)", "The whole fast suite, part 1 of 3", "success"),
            {"name": "verify", "conclusion": "success",
             "steps": [{"name": "Every required test played, in its part", "conclusion": "success"}]}]


def _verify_refused():
    return [{"name": "due", "conclusion": "success", "steps": []}, {"name": "plan", "conclusion": "success", "steps": []},
            lane("fast (1)", "The whole fast suite, part 1 of 3", "success"),
            lane("sdk", "Verify the SDK form contract in its exact environment", "success"),
            {"name": "verify", "conclusion": "failure",
             "steps": [{"name": "Every required test played, in its part", "conclusion": "failure"}]}]


@pytest.mark.parametrize("event, runs, jobs, prove", [
    ("workflow_dispatch", [earlier(conclusion="success")], {"800": _green()}, "true"),     # a dispatch always proves
    ("schedule", [], {}, "true"),                                                         # not answered yet
    ("schedule", [earlier(ME, status="in_progress", conclusion=None)], {}, "true"),       # itself
    ("schedule", [earlier(title=f"browser-nightly {'e' * 40}")], {"800": _green()}, "true"),   # another head
    ("schedule", [earlier(status="in_progress", conclusion=None)], {}, "false"),          # one still going
    ("schedule", [earlier(conclusion="success")], {"800": _green()}, "false"),            # green
    ("schedule", [earlier(conclusion="failure")], {"800": TESTS_RED}, "false"),           # red on its tests
    ("schedule", [earlier(conclusion="failure")], {"800": _verify_refused()}, "false"),   # verify's refusal
    #: REVIEWS OF #1737: A SKIPPED RUN, A RUN LOST OR CANCELLED BEFORE ITS TESTS ANSWERED NOTHING
    ("schedule", [earlier(conclusion="success")], {"800": _skipped()}, "true"),
    ("schedule", [earlier(conclusion="failure")], {"800": [{"name": "plan", "conclusion": "failure", "steps": []}]},
     "true"),
    ("schedule", [earlier(conclusion="cancelled")], {"800": [lane("fast (1)", "Install", "cancelled")]}, "true"),
    ("schedule", [earlier(conclusion="failure")], {}, "true"),                            # GitHub unread: proven
])
def test_the_daily_run_proves_a_head_only_once(tmp_path, event, runs, jobs, prove):
    """The daily proof of main's head (Vincent, 2026-12-17): its gate reads the runs titled with the head as the refusal
    does; an answer (a run going, a success whose `verify` passed, a lane's tests failed, `verify`'s refusal after
    every lane played) skips every other job; nothing else does."""
    step = flow(NIGHTLY)["jobs"][GATE]["steps"][0]
    assert step["id"] == "due" and step["env"]["SHA"] == "${{ inputs.sha || github.sha }}"
    bin_ = tmp_path / "bin"
    bin_.mkdir()
    (bin_ / "gh").write_text(FAKE_GH.replace("/usr/bin/env python3", sys.executable, 1))
    (bin_ / "gh").chmod(0o755)
    answers, out, script = tmp_path / "gh.json", tmp_path / "out", tmp_path / "due.sh"
    answers.write_text(json.dumps({"runs": runs, "jobs": jobs, "definitions": {}}))
    script.write_text(step["run"])
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    got = subprocess.run(["bash", str(script)], capture_output=True, text=True, env=dict(
        env, PATH=f"{bin_}:{env['PATH']}", EVENT=event, SHA=SHA, GITHUB_RUN_ID=str(ME), GITHUB_OUTPUT=str(out),
        REPO="o/r", GH_TOKEN="x", FAKE_GH=str(answers), FAKE_CALLS=str(tmp_path / "calls")), timeout=30)
    assert got.returncode == 0, got.stderr
    assert out.read_text() == f"prove={prove}\n", got.stdout + got.stderr


def test_the_refusal_reads_a_run_with_the_daily_gate_as_before(tmp_path):
    """Correctness review of #1737: every run carries the `due` job; read as a lane, it hid `verify`'s refusal after every
    lane's tests ran green (adversarial review F8), and a relaunch went. A skipped scheduled run, ended in success,
    answers nothing: a dispatch of its head goes."""
    got, _ = run_step(tmp_path, runs=[earlier(conclusion="failure")], jobs={"800": _verify_refused()})
    assert got.returncode == 1 and "run 800" in got.stdout
    assert run_step(tmp_path, runs=[earlier(conclusion="success")], jobs={"800": _skipped()})[0].returncode == 0
    assert run_step(tmp_path, runs=[earlier(conclusion="success")], jobs={"800": _green()})[0].returncode == 1


def test_the_token_may_read_the_runs_it_judges():
    """Opus review of #1640, B1: on this private repository, a token without `actions: read` gets 403 from `gh run
    list` — every job of the proof would fail, no Mainnet installation possible. The permission, and only that."""
    permissions = flow(NIGHTLY)["permissions"]
    assert permissions == {"contents": "read", "actions": "read"}


def test_a_lane_s_tests_that_hang_end_red_before_their_job_is_cancelled():
    """Reviews of #1737 (R1, constat A): a job cut by its own timeout is cancelled, and a cancelled test step answers
    nothing (the daily gate replays the head, `deliver.py` rolls nothing back). Each lane's test step stops at its own
    limit, at least 5 minutes before its job's, so a hang ends that step red: an answer."""
    prefixes = ("Every browser test", "The whole fast suite", "Every heavy test", "Verify the SDK form contract")
    seen = 0
    for name, job in flow(NIGHTLY)["jobs"].items():
        for s in job["steps"]:
            if str(s.get("name", "")).startswith(prefixes):
                seen += 1
                assert int(s["timeout-minutes"]) <= int(job["timeout-minutes"]) - 5, name
    assert seen == 4


def test_each_lane_s_test_step_is_one_the_refusal_reads():
    """C2: the refusal reads a lane's test step by its name's opening; renamed, it would never see a lane answer."""
    script = first_steps(NIGHTLY)["plan"]["run"]
    for name, job in flow(NIGHTLY)["jobs"].items():
        if name in (GATE, "plan", "verify"):
            continue
        assert any(any(s.get("name", "").startswith(p) and p in script for p in (
            "Every browser test", "The whole fast suite", "Every heavy test", "Verify the SDK form contract"))
            for s in job["steps"]), name


def test_a_rerun_is_refused_before_github_is_asked(tmp_path):
    got, calls = run_step(tmp_path, attempt="2")
    assert got.returncode == 1 and "never rerun" in got.stdout and calls == ""


def test_a_first_run_of_a_sha_goes(tmp_path):
    got, _ = run_step(tmp_path, runs=[earlier(ME, status="in_progress", conclusion=None),
                                      earlier(801, title=f"browser-nightly {'e' * 40}")])
    assert got.returncode == 0, got.stdout + got.stderr


@pytest.mark.parametrize("conclusion", ["success", "failure"])
def test_a_sha_already_answered_under_the_same_definition_is_refused(tmp_path, conclusion):
    got, _ = run_step(tmp_path, runs=[earlier(conclusion=conclusion)],
                      jobs={"800": _green() if conclusion == "success" else TESTS_RED})
    assert got.returncode == 1 and "run 800" in got.stdout and "::error::" in got.stdout


@pytest.mark.parametrize("step", ["Every browser test, part 2 of 4", "Every heavy test, part 1 of 2",
                                  "Verify the SDK form contract in its exact environment"])
def test_any_lane_whose_tests_failed_answered(tmp_path, step):
    jobs = {"800": [{"name": "plan", "conclusion": "success", "steps": []}, lane("x", step, "failure")]}
    assert run_step(tmp_path, runs=[earlier(conclusion="failure")], jobs=jobs)[0].returncode == 1


@pytest.mark.parametrize("case", ["cancelled", "failed before plan", "another definition", "plan green, lanes never ran",
                                  "a lane lost before its tests", "a lane's tests cancelled", "another ref"])
def test_a_run_that_answered_nothing_or_under_another_definition_lets_a_relaunch_go(tmp_path, case):
    """C2 (Opus review of #1640): the spending limit reached, or a runner lost, after `plan` — the lanes never ran their
    tests: no answer, the merged commit stays provable. m1: a run of another ref is no proof `full_suite_green.py`
    reads, nor an answer here."""
    run = earlier(conclusion="cancelled" if case == "cancelled" else "failure")
    plan_green = {"name": "plan", "conclusion": "success", "steps": []}
    jobs = {"800": [{"name": "plan", "conclusion": "failure", "steps": []}]}
    definitions = None
    if case == "another definition":
        definitions = {MAIN: "d2", OLD_MAIN: "d1"}
        run["conclusion"], jobs = "success", {"800": TESTS_RED}
    if case == "plan green, lanes never ran":
        jobs = {"800": [plan_green, {"name": "fast (1)", "conclusion": "failure", "steps": []},
                        {"name": "verify", "conclusion": "failure",
                         "steps": [{"name": "Every required test played, in its part", "conclusion": "failure"}]}]}
    if case == "a lane lost before its tests":
        jobs = {"800": [plan_green, dict(lane("fast (1)", "Install", "failure"))]}
    if case == "a lane's tests cancelled":
        jobs = {"800": [plan_green, lane("fast (1)", "The whole fast suite, part 1 of 2", "cancelled")]}
    if case == "another ref":
        run = earlier(conclusion="success", branch="feature/x")
        jobs = {"800": TESTS_RED}
    got, _ = run_step(tmp_path, runs=[run], jobs=jobs, definitions=definitions)
    assert got.returncode == 0, got.stdout + got.stderr


def test_a_run_cancelled_at_its_first_red_lane_answered_one_cancelled_before_any_did_not(tmp_path):
    """Review of 50169177: a proof cancelled after a red part (as `scripts/deliver.py` did, Vincent, 2026-12-08: « On laisse
    pas courir 70 minutes »), so the run ends `cancelled`. A lane's tests failed there: it answered, red, and the same
    SHA is never relaunched until green. Cancelled before any lane's tests failed (by hand, a runner lost): it answered
    nothing, and the SHA stays provable."""
    cancelled = earlier(conclusion="cancelled")
    red = [{"name": "plan", "conclusion": "success", "steps": []},
           lane("browser (1)", "Every browser test, part 1 of 4", "failure"),
           lane("fast (1)", "The whole fast suite, part 1 of 3", "cancelled")]
    got, _ = run_step(tmp_path, runs=[cancelled], jobs={"800": red})
    assert got.returncode == 1 and "run 800" in got.stdout and "::error::" in got.stdout
    calm = [{"name": "plan", "conclusion": "success", "steps": []},
            lane("browser (1)", "Every browser test, part 1 of 4", "cancelled")]
    got, _ = run_step(tmp_path, runs=[cancelled], jobs={"800": calm})
    assert got.returncode == 0, got.stdout + got.stderr


def test_verify_s_refusal_after_every_lane_s_tests_ran_answered(tmp_path):
    """Opus review of #1640 (second reading), r2, and adversarial review, F8: every lane's tests green, `verify` refuses
    (a test played nowhere, an empty part) — the same answer for the same SHA and definition. Lanes that never ran their
    tests leave `verify` red too: that stays no answer (C2, above)."""
    lanes = [{"name": "plan", "conclusion": "success", "steps": []},
             lane("fast (1)", "The whole fast suite, part 1 of 2", "success"),
             lane("sdk", "Verify the SDK form contract in its exact environment", "success"),
             {"name": "verify", "conclusion": "failure",
              "steps": [{"name": "Every required test played, in its part", "conclusion": "failure"}]}]
    got, _ = run_step(tmp_path, runs=[earlier(conclusion="failure")], jobs={"800": lanes})
    assert got.returncode == 1 and "run 800" in got.stdout


@pytest.mark.parametrize("status", ["queued", "in_progress"])
def test_a_proof_of_the_same_sha_already_running_refuses_the_later_one(tmp_path, status):
    """F8: two dispatches seconds apart both started — two proofs billed. The later one (a greater id) stops; the
    earlier one goes on."""
    got, _ = run_step(tmp_path, runs=[earlier(ME - 1, status=status, conclusion=None, head=MAIN)])
    assert got.returncode == 1 and f"run {ME - 1}" in got.stdout
    #: OPUS REVIEW OF #1640 on 96b45ce7, t2: a run stuck in the queue holds the SHA until it runs or is cancelled —
    #: the refusal says how to free it, a cancelled run answering nothing
    assert f"gh run cancel {ME - 1}" in got.stdout
    assert run_step(tmp_path, runs=[earlier(ME - 1, status="completed", conclusion="cancelled", head=MAIN)],
                    jobs={str(ME - 1): []})[0].returncode == 0
    assert run_step(tmp_path, runs=[earlier(ME + 1, status=status, conclusion=None, head=MAIN)])[0].returncode == 0


def test_github_unread_refuses_never_a_silent_pass(tmp_path):
    got, _ = run_step(tmp_path, runs=[earlier(conclusion="failure")], jobs={})   # `gh run view` fails: no such run
    assert got.returncode != 0
