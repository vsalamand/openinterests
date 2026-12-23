"""The one delivery chain (`scripts/deliver.py`): two lanes chosen by the files, and the Mainnet gestures it runs, each
judged first by the Mainnet guard in its own process — never a wrapper that would hide them from it (the escape #1573
closed)."""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _load(file):
    spec = importlib.util.spec_from_file_location(Path(file).stem, ROOT / "scripts" / file)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    if file == "deliver.py":
        #: NO TEST READS MAINNET: open and up unless a test says otherwise (its own read is tested on `mainnet` stubbed)
        mod.real_machine_left, mod.machine_left = mod.machine_left, lambda: ""
    return mod


def _all_gestures(deliver, sha):
    stamp = "20261215T120000"
    return deliver.gestures(sha, Path.home() / ".cache" / "openinterests" / f"oi-{sha}.bundle") + [
        deliver.swap_command(sha, stamp), deliver.swap_command(sha, stamp, rollback=True), deliver.swap_reading(stamp),
        deliver.INSPECT, deliver.SERVED_READ]


def test_every_mainnet_gesture_deliver_runs_passes_the_guard_without_a_click(monkeypatch, tmp_path):
    deliver, guard = _load("deliver.py"), _load("mainnet_guard.py")
    sha = "3131a32c344beb3533700d0f80df910d428ee832"
    monkeypatch.setattr(guard, "on_main", lambda s: s == sha)
    commands = _all_gestures(deliver, sha)
    assert len(commands) == 8 and commands[4].endswith(f"mainnet-swap.sh {sha} --rollback\"")
    for c in commands:
        assert guard.reason(c) is None, c


def test_the_checks_after_the_swap_read_mainnet_s_incidents_through_inspect():
    """Vincent's objection on 6f1bc041 (2026-11-30): the checks after the swap name `inspect`, never a bare incident
    check, which reads Testnet by default."""
    deliver, guard = _load("deliver.py"), _load("mainnet_guard.py")
    assert "mainnet-env.sh inspect" in deliver.INSPECT and "incidents.py check" not in deliver.INSPECT
    assert guard.reason(deliver.INSPECT) is None


def test_a_commit_outside_main_is_never_installed(monkeypatch):
    deliver, guard = _load("deliver.py"), _load("mainnet_guard.py")
    monkeypatch.setattr(guard, "on_main", lambda s: False)
    assert guard.reason(deliver.swap_command("f" * 40, "x"))


@pytest.mark.parametrize("readings, done", [
    (["active\n", "active\n", "inactive\n12:01:02 DONE: abcdef01 served, trading open under its GO\n"], True),
    (["active\n", "inactive\n12:01:02 STOP: the reopen did not complete\n"], False),
    (["active\n", "inactive\n"], False),                     # exit 5: no DONE line, the unit gone
])
def test_the_swap_is_read_until_done_or_stop(monkeypatch, readings, done):
    """The swap's log read until a `DONE:` line; a `STOP:` line (prefixed by the time on its later lines) or the unit
    ended without one stops the chain."""
    import pytest
    deliver = _load("deliver.py")
    left = list(readings)
    ran = []
    monkeypatch.setattr(deliver, "mainnet", lambda c: (ran.append(c), "" if "systemd-run" in c else left.pop(0))[1])
    monkeypatch.setattr(deliver.time, "sleep", lambda s: None)
    if done:
        deliver.swap("a" * 40)
    else:
        with pytest.raises(RuntimeError, match="without DONE"):
            deliver.swap("a" * 40)
    assert "mainnet-swap.sh " + "a" * 40 in ran[0] and not left


def test_a_command_the_guard_would_ask_for_stops_the_chain_never_run(monkeypatch):
    """The lighter circuit (2026-12-15): `deliver.py` runs the Mainnet gestures itself, each judged first by
    `mainnet_guard.reason` in its own process — the escape #1573 closed (a wrapper hiding ssh) stays closed."""
    import pytest
    import sys
    deliver = _load("deliver.py")
    sys.path.insert(0, str(ROOT / "scripts"))
    import mainnet_guard
    ran = []
    monkeypatch.setattr(deliver.subprocess, "run", lambda *a, **k: ran.append(a))
    monkeypatch.setattr(mainnet_guard, "on_main", lambda s: True)
    for asked in ("ssh -F ~/.cache/openinterests/mainnet-gestes/acces/ssh_config mnew 'rm -rf /var/lib/openinterests-mainnet'",
                  "ssh -F ~/.cache/openinterests/mainnet-gestes/acces/ssh_config mnew 'systemctl stop openinterests-mainnet-web'",
                  "scp -F ~/.cache/openinterests/mainnet-gestes/acces/ssh_config go.json mnew:/etc/openinterests-mainnet/go.json"):
        with pytest.raises(deliver.Held, match="not run"):
            deliver.mainnet(asked)
    assert ran == []
    #: AND A GUARD THAT CANNOT JUDGE FAILS CLOSED
    monkeypatch.setattr(mainnet_guard, "reason", lambda c: 1 / 0)
    with pytest.raises(deliver.Held):
        deliver.mainnet(deliver.INSPECT)
    assert ran == []


def test_the_bundle_starts_from_a_commit_served_never_from_one_only_proven(monkeypatch, tmp_path):
    """Install of ff84a4a1, 2026-11-30: the bundle started at c70f1689, proven here but never installed — the machine
    lacked it (« Repository lacks these prerequisite commits »). The base is the newest commit read served
    (`deliver.py --served`, its delivery log), never a proof alone."""
    import json
    import subprocess
    deliver = _load("deliver.py")
    repo = tmp_path / "r"
    subprocess.run(["git", "init", "-q", "-b", "main", str(repo)], check=True)
    shas = []
    for i in range(3):
        subprocess.run(["git", "-C", str(repo), "-c", "user.email=a@b", "-c", "user.name=a", "commit", "-q",
                        "--allow-empty", "-m", f"c{i}"], check=True)
        shas.append(subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"], capture_output=True, text=True,
                                   check=True).stdout.strip())
    served, proven_only, new = shas
    proofs, logs = tmp_path / "proofs", tmp_path / "deliveries"
    proofs.mkdir()
    logs.mkdir()
    for s in (served, proven_only):
        (proofs / f"{s}.json").write_text("{}")
    (logs / f"{served}.json").write_text(json.dumps({"commit": served, "served": "2026-11-30T14:27:27Z"}))
    (logs / f"{proven_only}.json").write_text(json.dumps({"commit": proven_only, "proof": "green"}))
    monkeypatch.setattr(deliver, "ROOT", repo)
    monkeypatch.setattr(deliver, "PROOFS", proofs)
    monkeypatch.setattr(deliver, "LOGS", logs)
    monkeypatch.setattr(deliver, "CACHE", tmp_path)
    monkeypatch.setattr(deliver.subprocess, "run", _no_fetch(subprocess.run, monkeypatch))
    deliver.bundle(new)
    heads = subprocess.run(["git", "bundle", "list-heads", str(tmp_path / f"oi-{new}.bundle")], capture_output=True,
                           text=True, check=True).stdout
    needs = subprocess.run(["git", "bundle", "verify", str(tmp_path / f"oi-{new}.bundle")], cwd=repo,
                           capture_output=True, text=True).stdout + new
    assert new in heads and served in needs and proven_only not in needs.replace(new, "")


def _no_fetch(run, _mp):
    """The test's own repository has no remote: `git fetch origin main` is skipped, every other call runs."""
    def wrapped(cmd, *a, **k):
        if "fetch" in cmd:
            return None
        return run(cmd, *a, **k)
    return wrapped


# -- two lanes, chosen by the files (the lighter circuit, Vincent 2026-12-15): no capital path, the local record is
# installed at once and the full proof runs after; a capital path, the full proof first, then the installation -------

def _chain(tmp_path, monkeypatch):
    """A repository whose first commit Mainnet serves (it lists the capital paths), then a change of a document, one of
    an order's module, a new file; origin/main at the last; the full proof and the installation replaced by a record."""
    import json
    import subprocess
    deliver = _load("deliver.py")
    repo = tmp_path / "r"
    subprocess.run(["git", "init", "-q", "-b", "main", str(repo)], check=True)
    (repo / "deploy").mkdir()
    (repo / "deploy" / "capital-paths.txt").write_bytes((ROOT / "deploy" / "capital-paths.txt").read_bytes())
    shas = []
    for path in ("README.md", "docs/PILOTAGE.md", "src/openinterests/orders/place.py", "src/openinterests/newdir/x.py"):
        (repo / path).parent.mkdir(parents=True, exist_ok=True)
        (repo / path).write_text(path)
        subprocess.run(["git", "-C", str(repo), "add", "-A"], check=True)
        subprocess.run(["git", "-C", str(repo), "-c", "user.email=a@b", "-c", "user.name=a", "commit", "-qm", path],
                       check=True)
        shas.append(subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"], capture_output=True, text=True,
                                   check=True).stdout.strip())
    subprocess.run(["git", "-C", str(repo), "update-ref", "refs/remotes/origin/main", shas[-1]], check=True)
    stamps = tmp_path / "local-green"
    stamps.mkdir()
    for d in ("proofs", "deliveries"):
        (tmp_path / d).mkdir()
    monkeypatch.setattr(deliver, "ROOT", repo)
    monkeypatch.setattr(deliver, "PROOFS", tmp_path / "proofs")
    monkeypatch.setattr(deliver, "LOGS", tmp_path / "deliveries")
    monkeypatch.setattr(deliver, "CACHE", tmp_path)
    monkeypatch.setattr(deliver, "STAMPS", stamps)
    monkeypatch.setattr(deliver.subprocess, "run", _no_fetch(subprocess.run, monkeypatch))
    proved, steps = [], []
    deliver.played = []
    monkeypatch.setattr(deliver, "prove", lambda sha, log, save, play=False: (
        proved.append(sha), steps.append(("prove", sha)), deliver.played.append(play)))
    monkeypatch.setattr(deliver, "bundle", lambda sha: tmp_path / f"oi-{sha}.bundle")
    def install(sha, packed, log, save):
        steps.append(("install", sha))
        #: EACH INSTALLATION LATER THAN THE ONE BEFORE: the newest served is the one Mainnet serves
        log["install_started"] = log["installed"] = log["served"] = f"2026-12-15T10:{len(steps):02d}:00Z"
        save()
    monkeypatch.setattr(deliver, "install", install)
    deliver.real_rollback = deliver.rollback

    def rollback(prev, sha, log, save):
        steps.append(("rollback", prev))
        deliver.release_pending()
    monkeypatch.setattr(deliver, "rollback", rollback)
    deliver.steps = steps
    #: THE FULL PROOFS ON MAIN, AS GITHUB LISTS THEM: none by default (the daily proof, 2026-12-17)
    deliver.runs = []
    monkeypatch.setattr(deliver, "proof_runs", lambda: list(deliver.runs))
    #: EACH RUN LISTED RED ANSWERED RED (its tests failed) unless `deliver.silent` names it
    deliver.silent = set()
    monkeypatch.setattr(deliver, "answered_red", lambda run_id: run_id not in deliver.silent)
    #: MAINNET READ OPEN AND ITS SERVICES UP, unless a test says otherwise (incident of 2026-12-17)
    monkeypatch.setattr(deliver, "machine_left", lambda: "")

    def stamp(sha, base=None, files=("tests/t.py",)):
        tree = subprocess.run(["git", "-C", str(repo), "rev-parse", f"{sha}^{{tree}}"], capture_output=True,
                              text=True, check=True).stdout.strip()
        (stamps / tree).write_text(json.dumps({"version": 1, "tree": tree, "base": base or shas[0],
                                               "files": list(files), "whole": [], "journeys": False, "selector": {},
                                               "env": {}}))
        return tree
    return deliver, shas, proved, stamp


def test_a_diff_without_capital_is_installed_on_its_local_record_its_proof_due_at_the_daily_run(tmp_path, monkeypatch):
    """L1 of the lighter circuit, and the daily proof (Vincent, 2026-12-17, « oui si c'est la reco »): installed without
    a prior full proof, no proof dispatched after it; marked « proof due », PENDING.json released at once, so the next
    fast delivery goes on the same day."""
    import json
    deliver, (served, docs, _, _), proved, stamp = _chain(tmp_path, monkeypatch)
    tree = stamp(docs)
    assert deliver.main(["--sha", docs, "--served-commit", served]) == 0
    assert deliver.steps == [("install", docs)] and proved == [] and deliver.pending() is None
    record = json.loads((tmp_path / "proofs" / f"{docs}.json").read_text())
    assert (record["commit"], record["workflow"], record["tree"]) == (docs, "local", tree)
    log = json.loads((tmp_path / "deliveries" / f"{docs}.json").read_text())
    assert log["path"] == "fast" and log["proof_due"] == "daily" and [u for u, _ in deliver.unproven()] == [docs]
    #: THE NEXT FAST DELIVERY, THE SAME DAY: not held
    after = _beside(deliver, docs, "README.md", "# again")
    stamp(after)
    assert deliver.main(["--sha", after]) == 0 and deliver.steps[-1] == ("install", after) and proved == []
    assert [u for u, _ in deliver.unproven()] == [docs, after]


def test_a_diff_touching_the_capital_is_proven_before_it_is_installed(tmp_path, monkeypatch):
    """L2: the capital lane, unchanged — the full proof green first."""
    deliver, (served, _, orders, _), proved, stamp = _chain(tmp_path, monkeypatch)
    stamp(orders)
    assert deliver.main(["--sha", orders, "--served-commit", served]) == 0
    assert deliver.steps == [("prove", orders), ("install", orders)]
    assert not (tmp_path / "proofs" / f"{orders}.json").exists()


def test_a_red_full_proof_stops_the_capital_lane_before_anything_is_installed(tmp_path, monkeypatch):
    deliver, (served, _, orders, _), proved, stamp = _chain(tmp_path, monkeypatch)

    def red(sha, log, save, play=False):
        raise RuntimeError("not proven: run 1 red: fast (1)")
    monkeypatch.setattr(deliver, "prove", red)
    assert deliver.main(["--sha", orders, "--served-commit", served]) == 1 and deliver.steps == []


def test_a_file_added_under_src_is_proven_first(tmp_path, monkeypatch):
    """Security review of the circuit (2026-12-15): a new module is read by nothing the capital list names yet — a file
    ADDED under src/ takes the capital lane; the same file changed later, the fast one."""
    import subprocess
    deliver, (served, docs, orders, new), proved, stamp = _chain(tmp_path, monkeypatch)
    stamp(new, base=orders)
    assert deliver.main(["--sha", new, "--served-commit", orders]) == 0
    assert deliver.steps == [("prove", new), ("install", new)]
    hits, why = deliver.needs_full(orders, new)
    assert hits == ["src/openinterests/newdir/x.py"] and "added under src/" in why
    changed = _beside(deliver, new, "src/openinterests/newdir/x.py")
    assert deliver.needs_full(new, changed)[0] == []
    machine = _beside(deliver, changed, "scripts/machine/x.py")
    assert deliver.needs_full(changed, machine)[0] == ["scripts/machine/x.py"]
    assert subprocess.run(["git", "-C", str(deliver.ROOT), "status", "--short"], capture_output=True,
                          text=True).stdout == ""


RUNNER = "##[error]Process completed with exit code 1."
DELIVERY_RED = "FAILED tests/test_pr_says.py::test_x - assert 1"


def _red(jobs, raw, conclusion="failure"):
    """A red proof's record as `watch` writes it: the run's conclusion, each job's, the red jobs' lines verbatim."""
    return {"proof_conclusion": conclusion, "proof_conclusions": jobs, "proof_raw": raw}


#: THE ONE CASE THAT KEEPS THE NEW RELEASE: only delivery-tooling tests failed, every line read
KEEP = _red({"plan": "success", "fast (1)": "failure", "browser (1)": "success"},
            {"fast (1)": {"failed": [DELIVERY_RED, "FAILED tests/test_harness_rules.py::test_y[a-b] - x"],
                          "errors": [RUNNER]}})


@pytest.mark.parametrize("record, back", [
    (KEEP, False),
    #: A PRODUCT TEST, A CAPITAL SCRIPT'S TEST, ONE BESIDE A DELIVERY TEST
    (_red({"fast (1)": "failure"}, {"fast (1)": {"failed": ["FAILED tests/test_pages_policy.py::test_a - x"],
                                                 "errors": [RUNNER]}}), True),
    (_red({"fast (1)": "failure"}, {"fast (1)": {"failed": ["FAILED tests/test_deliver.py::test_a - x"],
                                                 "errors": [RUNNER]}}), True),
    (_red({"fast (1)": "failure"}, {"fast (1)": {"failed": [DELIVERY_RED, "FAILED tests/test_web.py::test_y"],
                                                 "errors": [RUNNER]}}), True),
    #: SECURITY REVIEW OF THE CIRCUIT (2026-12-15): an unfinished job, a cancelled one, a skipped one
    (_red({"fast (1)": "failure", "browser (1)": "in_progress"}, KEEP["proof_raw"]), True),
    (_red({"fast (1)": "failure", "browser (1)": "cancelled"}, KEEP["proof_raw"]), True),
    (_red({"fast (1)": "failure", "verify": "skipped"}, KEEP["proof_raw"]), True),
    #: a FAILED line the strict reading does not parse, an `::error::` annotation, another runner error
    (_red({"fast (1)": "failure"}, {"fast (1)": {"failed": [DELIVERY_RED, "FAILED test_y (tests/test_pr_says.py:3)"],
                                                 "errors": [RUNNER]}}), True),
    (_red({"fast (1)": "failure"}, {"fast (1)": {"failed": [DELIVERY_RED],
                                                 "errors": [RUNNER, "::error::a test was SKIPPED"]}}), True),
    (_red({"fast (1)": "failure"}, {"fast (1)": {"failed": [DELIVERY_RED], "errors": ["##[error]exit code 2."]}}),
     True),
    #: a red job whose log was not read, a red job without a FAILED line, no conclusion, nothing recorded
    (_red({"fast (1)": "failure", "verify": "failure"}, KEEP["proof_raw"]), True),
    (_red({"verify": "failure"}, {"verify": {"failed": [], "errors": [RUNNER]}}), True),
    #: REVIEW 2 OF THE CIRCUIT (2026-12-15): no concluded run, nothing recorded — no red: pending, never rolled back
    (_red(KEEP["proof_conclusions"], KEEP["proof_raw"], conclusion=None), "pending"),
    ({}, "pending"),
])
def test_a_red_daily_proof_puts_the_last_proven_release_back_unless_only_the_tooling_failed(
        tmp_path, monkeypatch, record, back):
    """L1 with the daily proof (2026-12-17): the daily full proof of a commit containing a fast release served, red →
    `mainnet-swap.sh <last proven sha> --rollback`, unless every red line names a test of the delivery's own tooling
    (`keep_release`, an allowlist: anything unread rolls back); no concluded red, no verdict: nothing rolled back."""
    import json
    deliver, (served, docs, _, _), proved, stamp = _chain(tmp_path, monkeypatch)
    _proven_served(tmp_path, served)
    stamp(docs)
    assert deliver.main(["--sha", docs]) == 0 and deliver.steps == [("install", docs)]
    deliver.runs = [_listed(9, docs, "failure")]

    def red(run_id, log, save):
        log.update(record)
        if record.get("proof_conclusion") == "failure":
            raise RuntimeError(f"not proven: run {run_id} red")
    monkeypatch.setattr(deliver, "watch", red)
    assert deliver.main(["--resume"]) == (0 if back is False else 1)
    assert deliver.steps == [("install", docs)] + ([("rollback", served)] if back is True else [])
    assert deliver.pending() is None
    got = json.loads((tmp_path / "deliveries" / f"{docs}.json").read_text())
    assert ("proof_due" in got) == (back == "pending") and bool(got.get("kept")) == (back is False)


def _keep(tmp_path, sha):
    import json
    return json.loads((tmp_path / "proofs" / f"{sha}.json").read_text()).get("keep")


def test_each_local_record_names_every_release_resume_could_put_back(tmp_path, monkeypatch):
    """Incident of 2026-12-21 (90 releases filled Mainnet's disk), adversarial review of #1805, C3: the machine keeps the
    release served, the one before it, and those its record names `keep` — whatever `--resume` can put back while it is
    served. P proven; F1 to F3 served, awaiting their proof; the daily proof runs on F3 and has not answered; F4 and F5
    delivered. Answered red, `--resume` puts P back; green, F3 is the last proven: both kept."""
    deliver, (p, f1, _, _), proved, stamp = _chain(tmp_path, monkeypatch)
    _proven_served(tmp_path, p)
    fs = [f1]
    stamp(f1)
    assert deliver.main(["--sha", f1]) == 0
    assert _keep(tmp_path, f1) == [p]
    for n in (2, 3):
        fs.append(_beside(deliver, fs[-1], "README.md", f"# F{n}"))
        stamp(fs[-1])
        assert deliver.main(["--sha", fs[-1]]) == 0
        assert _keep(tmp_path, fs[-1]) == [p]                 # no proof running: P, the one `--resume` names
    deliver.runs = [_listed(9, fs[2], None, status="in_progress")]
    for n in (4, 5):
        fs.append(_beside(deliver, fs[-1], "README.md", f"# F{n}"))
        stamp(fs[-1])
        assert deliver.main(["--sha", fs[-1]]) == 0 and deliver.steps[-1] == ("install", fs[-1])
        assert _keep(tmp_path, fs[-1]) == [p, fs[2]]
    #: ANSWERED GREEN: F3 the last proven, P no longer named; red: P put back (`settle`, its own tests)
    deliver.runs = [_listed(9, fs[2], "success")]
    monkeypatch.setattr(deliver, "_script", lambda name: type("F", (), {"proof": staticmethod(
        lambda commit, runs=None: (True, "", {"run": 9}))}))
    assert deliver.settle(act=False)[0] == "waiting"
    assert deliver.last_proven(fs[4]) == fs[2] and deliver.rollback_keeps(fs[4]) == [fs[2]]


def test_runs_unread_keep_every_release_awaiting_its_proof(tmp_path, monkeypatch):
    deliver, (p, f1, _, _), proved, stamp = _chain(tmp_path, monkeypatch)
    _proven_served(tmp_path, p)
    stamp(f1)
    assert deliver.main(["--sha", f1]) == 0
    f2 = _beside(deliver, f1, "README.md", "# F2")

    def unread():
        raise deliver.Unread("gh down")
    monkeypatch.setattr(deliver, "proof_runs", unread)
    assert deliver.rollback_keeps(f2) == [p, f1]


def _proven_served(tmp_path, sha, served="2026-12-14T00:00:00Z"):
    """The release Mainnet serves, proven whole (its delivery log, as the capital lane leaves it)."""
    import json
    (tmp_path / "deliveries" / f"{sha}.json").write_text(json.dumps(
        {"commit": sha, "path": "capital", "proof": "green", "installed": served, "served": served}))


def _listed(ident, sha, conclusion, status="completed", event="schedule"):
    """A full proof on main as `gh run list` gives it."""
    return {"databaseId": ident, "status": status, "conclusion": conclusion if status == "completed" else "",
            "displayTitle": f"browser-nightly {sha}", "headBranch": "main", "createdAt": f"2026-12-17T03:{ident:02d}:00Z",
            "event": event}


def test_a_green_daily_proof_proves_every_fast_release_its_commit_contains(tmp_path, monkeypatch):
    """The daily proof of main's head (2026-12-17): green, it proves every fast release served since the last proven one
    that its commit contains; one served after it waits for the next day. A run whose jobs were skipped (its head
    already answered) is never a green; a green capital delivery's log proves what it contains."""
    import json
    deliver, (served, docs, _, _), proved, stamp = _chain(tmp_path, monkeypatch)
    _proven_served(tmp_path, served)
    stamp(docs)
    assert deliver.main(["--sha", docs]) == 0
    second = _beside(deliver, docs, "README.md", "# second")
    stamp(second)
    assert deliver.main(["--sha", second]) == 0
    third = _beside(deliver, second, "README.md", "# third")
    stamp(third)
    assert deliver.main(["--sha", third]) == 0
    fsg = deliver._script("full_suite_green")
    jobs = {"skipped": {n: ("success" if n == "due" else "skipped") for n in fsg.needed()}, "green": {
        n: "success" for n in fsg.needed()}}
    monkeypatch.setattr(fsg, "jobs", lambda run_id: jobs["skipped" if run_id == 8 else "green"])
    #: A SKIPPED RUN ON THE HEAD: NO PROOF
    deliver.runs = [_listed(8, third, "success")]
    assert deliver.main(["--resume"]) == 0 and len(deliver.unproven()) == 3
    deliver.runs = [_listed(8, third, "success"), _listed(9, second, "success")]
    assert deliver.main(["--resume"]) == 0
    assert [u for u, _ in deliver.unproven()] == [third]
    for u in (docs, second):
        got = json.loads((tmp_path / "deliveries" / f"{u}.json").read_text())
        assert got["proof"] == "green" and got["proven_by"] == {"commit": second, "run": 9} and "proof_due" not in got
    #: A CAPITAL DELIVERY'S GREEN LOG CONTAINING THE LAST ONE PROVES IT
    capital = _beside(deliver, third, "deploy/x.sh")
    (tmp_path / "deliveries" / f"{capital}.json").write_text(json.dumps({"commit": capital, "proof": "green"}))
    assert deliver.settle(act=False)[0] == "proven" and deliver.unproven() == []
    assert deliver.steps == [("install", docs), ("install", second), ("install", third)]


def test_watch_records_what_the_rollback_reads(monkeypatch):
    """The run's conclusion, each job's (a cancelled one included), and each red job's lines whole, never cut."""
    import pytest
    deliver = _load("deliver.py")
    lines = "".join(f"2026-12-15T10:00:00.1Z FAILED tests/test_pr_says.py::test_{i} - x\n" for i in range(30))
    lines += "2026-12-15T10:00:01.1Z ##[error]Process completed with exit code 1.\n"
    ended = {"status": "completed", "conclusion": "failure", "jobs": [
        _job("plan"), _job("fast (1)", conclusion="failure", ident=12), _job("browser (1)", conclusion="cancelled")]}
    _fake_gh(monkeypatch, deliver, [ended], logs={"12": lines})
    log = {}
    with pytest.raises(RuntimeError):
        deliver.watch(1, log, lambda: None)
    assert log["proof_conclusion"] == "failure"
    assert log["proof_conclusions"] == {"plan": "success", "fast (1)": "failure", "browser (1)": "cancelled"}
    assert len(log["proof_raw"]["fast (1)"]["failed"]) == 30 and log["proof_raw"]["fast (1)"]["errors"] == [RUNNER]
    assert not deliver.keep_release(log)                    # the cancelled job
    log["proof_conclusions"]["browser (1)"] = "success"
    assert deliver.keep_release(log)


def test_the_rollback_swaps_the_previous_release_and_moves_the_served_mark(tmp_path, monkeypatch):
    import json
    deliver = _load("deliver.py")
    monkeypatch.setattr(deliver, "LOGS", tmp_path)
    swapped = []
    monkeypatch.setattr(deliver, "swap", lambda sha, rollback=False: swapped.append((sha, rollback)))
    prev, bad = "1" * 40, "2" * 40
    (tmp_path / f"{prev}.json").write_text(json.dumps({"commit": prev, "served": "2026-12-14T00:00:00Z"}))
    log = {"served": "2026-12-15T10:00:00Z"}
    (tmp_path / f"{bad}.json").write_text(json.dumps({"commit": bad, **log}))
    deliver.rollback(prev, bad, log, lambda: (tmp_path / f"{bad}.json").write_text(json.dumps({"commit": bad, **log})))
    assert swapped == [(prev, True)] and "served" not in log and log["rolled_back"]
    assert deliver.served_commit() == prev


def test_a_commit_not_on_origin_main_is_refused_before_anything(tmp_path, monkeypatch, capsys):
    import subprocess
    deliver, (served, docs, _, _), proved, stamp = _chain(tmp_path, monkeypatch)
    off = subprocess.run(["git", "-C", str(deliver.ROOT), "-c", "user.email=a@b", "-c", "user.name=a", "commit-tree",
                          f"{docs}^{{tree}}", "-p", docs, "-m", "off main"], capture_output=True, text=True,
                         check=True).stdout.strip()
    stamp(off)
    assert deliver.main(["--sha", off, "--served-commit", served]) == 2
    assert "not a commit of origin/main" in capsys.readouterr().out
    assert proved == [] and not (tmp_path / "proofs" / f"{off}.json").exists()


def _beside(deliver, parent, path, text=None):
    """A commit on `parent` changing `path`, origin/main moved to it."""
    import subprocess
    repo = str(deliver.ROOT)
    subprocess.run(["git", "-C", repo, "checkout", "-q", parent], check=True)
    (deliver.ROOT / path).parent.mkdir(parents=True, exist_ok=True)
    (deliver.ROOT / path).write_text(text if text is not None else "# changed " + path)
    subprocess.run(["git", "-C", repo, "add", "-A"], check=True)
    subprocess.run(["git", "-C", repo, "-c", "user.email=a@b", "-c", "user.name=a", "commit", "-qm", path], check=True)
    sha = subprocess.run(["git", "-C", repo, "rev-parse", "HEAD"], capture_output=True, text=True,
                         check=True).stdout.strip()
    subprocess.run(["git", "-C", repo, "update-ref", "refs/remotes/origin/main", sha], check=True)
    return sha


def test_a_receipt_on_a_base_the_commit_lacks_or_without_a_test_is_never_a_local_record(tmp_path, monkeypatch, capsys):
    deliver, (served, docs, _, new), proved, stamp = _chain(tmp_path, monkeypatch)
    stamp(docs, base=new)
    assert deliver.main(["--sha", docs, "--served-commit", served]) == 1
    assert "no usable local receipt" in capsys.readouterr().out and deliver.steps == []
    assert not (tmp_path / "proofs" / f"{docs}.json").exists()
    #: a diff without capital that is not documents only (a test changed) still needs a receipt that ran a test file
    tested = _beside(deliver, served, "tests/test_x.py")
    stamp(tested, files=())
    assert deliver.main(["--sha", tested, "--served-commit", served]) == 1
    assert "not documents only" in capsys.readouterr().out and proved == []
    assert not (tmp_path / "proofs" / f"{tested}.json").exists()


def test_a_delivery_of_documents_only_is_recorded_on_a_receipt_that_ran_no_test_file(tmp_path, monkeypatch):
    """The second adverse review of a4446d29: `local_tests.py` selects no test for documents alone, and the demand of
    one test file left such a delivery at a dead end."""
    import json
    deliver, (served, docs, _, _), proved, stamp = _chain(tmp_path, monkeypatch)
    stamp(docs, files=())
    assert deliver.main(["--sha", docs, "--served-commit", served]) == 0
    assert deliver.steps == [("install", docs)]
    assert json.loads((tmp_path / "proofs" / f"{docs}.json").read_text())["receipt"]["files"] == 0
    assert deliver.documents_only(["docs/PILOTAGE.md", "README.md", "docs/history/x.jsonl"])
    assert not deliver.documents_only(["docs/strategies/configs/1-long.json"])
    assert not deliver.documents_only(["docs/PILOTAGE.md", "tests/test_x.py"]) and not deliver.documents_only([])


def test_a_commit_not_descending_from_the_served_one_is_proven_first(tmp_path, monkeypatch):
    deliver, (served, docs, _, new), proved, stamp = _chain(tmp_path, monkeypatch)
    stamp(docs)
    assert deliver.main(["--sha", docs, "--served-commit", new]) == 0
    assert deliver.steps == [("prove", docs), ("install", docs)]


def test_the_served_commit_unknown_is_proven_first(tmp_path, monkeypatch):
    deliver, (_, docs, _, _), proved, stamp = _chain(tmp_path, monkeypatch)
    stamp(docs)
    assert deliver.main(["--sha", docs]) == 0 and deliver.steps == [("prove", docs), ("install", docs)]


def test_a_served_commit_without_the_capital_list_is_proven_first(tmp_path, monkeypatch):
    """The first delivery after the rename: the served commit has no `deploy/capital-paths.txt`."""
    import subprocess
    deliver, (served, docs, _, _), proved, stamp = _chain(tmp_path, monkeypatch)
    repo = str(deliver.ROOT)
    subprocess.run(["git", "-C", repo, "checkout", "-q", served], check=True)
    subprocess.run(["git", "-C", repo, "rm", "-q", "deploy/capital-paths.txt"], check=True)
    subprocess.run(["git", "-C", repo, "-c", "user.email=a@b", "-c", "user.name=a", "commit", "-qm", "old"], check=True)
    old = subprocess.run(["git", "-C", repo, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    hits, why = deliver.needs_full(old, old)
    assert hits is None and "lists no capital path" in why


def test_the_served_commit_is_the_newest_delivery_marked_served(tmp_path, monkeypatch):
    import json
    deliver, (served, docs, _, _), proved, stamp = _chain(tmp_path, monkeypatch)
    logs = tmp_path / "deliveries"
    (logs / "old.json").write_text(json.dumps({"commit": "1" * 40, "served": "2026-12-01T00:00:00Z"}))
    (logs / "new.json").write_text(json.dumps({"commit": served, "served": "2026-12-08T00:00:00Z"}))
    (logs / "unserved.json").write_text(json.dumps({"commit": "2" * 40}))
    assert deliver.served_commit() == served
    stamp(docs)
    assert deliver.main(["--sha", docs]) == 0 and deliver.steps == [("install", docs)]


def test_without_the_local_receipt_of_the_tree_the_chain_stops_and_says_how(tmp_path, monkeypatch, capsys):
    deliver, (served, docs, _, _), proved, _ = _chain(tmp_path, monkeypatch)
    assert deliver.main(["--sha", docs, "--served-commit", served]) == 1
    out = capsys.readouterr().out
    assert deliver.steps == [] and "no usable local receipt" in out and "scripts/local_tests.py" in out
    assert not (tmp_path / "proofs" / f"{docs}.json").exists()


# -- each red part said at once (Vincent, 2026-12-08: « On laisse pas courir 70 minutes si, tout de suite, on se
# rend compte que ça va pas »; run 48053423402 on 76e2abab, four parts red in their first seven minutes) ----------------

#: A RED PART'S LOG AS GITHUB GIVES IT (run 48053423402, browser (1), shortened): time stamps, pytest's section, its count
RED_LOG = """2026-12-08T11:53:30.9042540Z _____________ test_no_two_names_on_the_chart_laid_over_each_other ______________
2026-12-08T11:53:30.9055481Z E               AssertionError: [135, 138, 154]
2026-12-08T11:53:30.9055848Z E               assert (3 == 3 and False)
2026-12-08T11:53:30.9057595Z tests/test_entry_choice_page.py:218: AssertionError
2026-12-08T11:53:30.9067097Z 1 failed, 234 passed in 215.56s (0:03:35)
2026-12-08T11:53:31.0000000Z ##[error]Process completed with exit code 1.
"""


def _job(name, status="completed", conclusion="success", ident=1):
    return {"name": name, "status": status, "conclusion": conclusion if status == "completed" else "",
            "databaseId": ident}


def _fake_gh(monkeypatch, deliver, views, logs=None):
    """`gh` replaced: each `run view` returns the next view, `api …/logs` the job's log, the rest recorded."""
    import json
    calls, left = [], list(views)

    def gh(*args):
        calls.append(args)
        if args[:2] == ("run", "view"):
            return json.dumps(left.pop(0))
        if args[0] == "api" and args[1].endswith("/logs"):
            return (logs or {}).get(args[1].split("/")[-2], "")
        return ""
    monkeypatch.setattr(deliver, "gh", gh)
    monkeypatch.setattr(deliver.time, "sleep", lambda s: None)
    return calls


def test_a_red_part_is_said_at_once_and_the_proof_runs_to_its_end_to_say_every_red_part(monkeypatch, capsys):
    """Vincent, 2026-12-08: delivery speed first. A proof lasts about 11 minutes; cancelled at its first red, it hid the
    failures of the other parts (9193d13e: browser (2) to (4) unfinished, their failures found by the next proof, one
    more cycle). Each red part is printed as soon as it is red, so the fix starts at once; the run is never cancelled."""
    import pytest
    deliver = _load("deliver.py")
    running = {"status": "in_progress", "conclusion": "", "jobs": [
        _job("plan"), _job("browser (1)", "in_progress", ident=11), _job("fast (1)", "in_progress", ident=12)]}
    red = {"status": "in_progress", "conclusion": "", "jobs": [
        _job("plan"), _job("browser (1)", conclusion="failure", ident=11), _job("fast (1)", "in_progress", ident=12)]}
    ended = {"status": "completed", "conclusion": "failure", "jobs": [
        _job("plan"), _job("browser (1)", conclusion="failure", ident=11), _job("fast (1)", conclusion="failure",
                                                                               ident=12)]}
    second = RED_LOG.replace("test_no_two_names_on_the_chart_laid_over_each_other", "test_a_second_failure")
    calls = _fake_gh(monkeypatch, deliver, [running, red, red, ended], logs={"11": RED_LOG, "12": second})
    log, saved, early = {}, [], []
    monkeypatch.setattr("builtins.print", lambda *a, **k: early.append((len(calls), " ".join(map(str, a)))))
    with pytest.raises(RuntimeError, match="red: browser \\(1\\), fast \\(1\\)"):
        deliver.watch(48053423402, log, lambda: saved.append(dict(log)))
    #: NEVER CANCELLED, READ TO ITS END
    assert not any(c[:2] == ("run", "cancel") for c in calls)
    assert [c[:2] for c in calls].count(("run", "view")) == 4
    #: THE FIRST RED PART PRINTED AT THE SECOND READING, BEFORE THE RUN ENDED; ITS LOG READ ONCE
    said_first = [n for n, x in early if "browser (1) red" in x]
    assert said_first and said_first[0] < len(calls)
    assert sum(1 for c in calls if c[0] == "api" and c[1].endswith("/11/logs")) == 1
    assert log["proof"] == "red" and saved and saved[-1]["proof"] == "red"
    assert log["proof_jobs"] == {"green": ["plan"], "red": ["browser (1)", "fast (1)"], "unfinished": []}
    said = log["proof_failures"]["browser (1)"]
    assert said[0] == ("FAILED test_no_two_names_on_the_chart_laid_over_each_other (tests/test_entry_choice_page.py:218)"
                       ": AssertionError: [135, 138, 154]")
    assert "1 failed, 234 passed in 215.56s (0:03:35)" in said
    assert "test_a_second_failure" in log["proof_failures"]["fast (1)"][0]


def test_pytest_s_short_summary_names_each_failure_and_a_message_opened_by_a_colon_keeps_its_next_line():
    deliver = _load("deliver.py")
    assert deliver.failures("2026-12-08T11:55:54Z FAILED tests/test_a.py::test_b - assert 1 == 2\n") == [
        "FAILED tests/test_a.py::test_b: assert 1 == 2"]
    got = deliver.failures("___ test_x ___\nE           SystemExit: ANCRES PÉRIMÉES :\n"
                           "E             mutation 1321 : ancre trouvée 2 fois\ntests/test_m.py:190: \n")
    assert got == ["FAILED test_x (tests/test_m.py:190): SystemExit: ANCRES PÉRIMÉES : mutation 1321 : ancre trouvée 2 fois"]


def test_a_green_proof_is_followed_to_its_end_and_never_cancelled(monkeypatch):
    deliver = _load("deliver.py")
    going = {"status": "in_progress", "conclusion": "", "jobs": [_job("plan"), _job("fast (1)", "in_progress")]}
    done = {"status": "completed", "conclusion": "success", "jobs": [_job("plan"), _job("fast (1)"), _job("verify")]}
    calls = _fake_gh(monkeypatch, deliver, [going, going, done])
    deliver.watch(7, {}, lambda: None)
    assert not any(c[:2] == ("run", "cancel") for c in calls)




def test_the_proof_file_is_composed_from_the_receipt_and_the_review_and_the_guard_reads_it(tmp_path, monkeypatch):
    """The lighter circuit (2026-12-15): the proof file of a merge was written by hand at each merge; `deliver.py`
    composes it from the local receipt of the head's tree and the review's receipt, as the merge guard reads it."""
    import json
    import subprocess
    import sys
    deliver, (served, docs, _, _), proved, stamp = _chain(tmp_path, monkeypatch)
    tree = stamp(docs, base=docs)
    monkeypatch.setattr(deliver, "MERGE_PROOFS", tmp_path / "merge-proofs")
    monkeypatch.setattr(deliver, "gh", lambda *a: docs + "\n")
    subprocess.run(["git", "-C", str(deliver.ROOT), "update-ref", "refs/remotes/origin/main", docs], check=True)
    receipt = f"Opus relecteur, fresh context, head {docs[:12]} base {docs[:8]} read: approve, no finding"
    out = deliver.compose_proof(1722, receipt, "relecteur (Opus)")
    proof = json.loads(out.read_text())
    assert (proof["head"], proof["base"], proof["pr"]) == (docs, docs, 1722) and tree in proof["local"]["receipt"]
    sys.path.insert(0, str(ROOT / "scripts"))
    import merge_guard
    assert merge_guard.load_proof(out, 1722) == (docs, docs)
    #: REVIEW 1 OF THE CIRCUIT (2026-12-15): the receipt names the head and the base it read, and they are these
    for said, why in (("approve, no finding", "names no head"), (f"head {docs[:8]}, approve", "names no base"),
                      (f"head {served[:8]} base {docs[:8]}: approve", "the review read the head"),
                      (f"head {docs[:8]} base {served[:8]}: approve", "the review read the base")):
        with pytest.raises(RuntimeError, match=why):
            deliver.compose_proof(1722, said, "relecteur (Opus)")
    (tmp_path / "local-green" / tree).unlink()
    with pytest.raises(RuntimeError, match="no local receipt"):
        deliver.compose_proof(1722, receipt, "relecteur (Opus)")


def test_a_pr_without_the_review_s_receipt_or_a_proof_is_refused(capsys, monkeypatch, tmp_path):
    deliver = _load("deliver.py")
    #: ITS OWN DELIVERY LOGS: a delivery pending on this machine (run of 2026-12-17) answered first, never this refusal
    monkeypatch.setattr(deliver, "LOGS", tmp_path)
    assert deliver.main(["1722"]) == 2 and "--review" in capsys.readouterr().out


def test_the_delivery_tests_test_no_capital_script():
    """A red made of these alone leaves a release served: none is the test of a script the capital list names."""
    import fnmatch
    deliver = _load("deliver.py")
    entries = [x.strip() for x in (ROOT / "deploy" / "capital-paths.txt").read_text().splitlines()
               if x.strip() and not x.startswith("#")]
    for t in deliver.DELIVERY_TESTS:
        assert (ROOT / t).exists(), t
        script = "scripts/" + t[len("tests/test_"):]
        assert not any(fnmatch.fnmatchcase(p, e + "*" if e.endswith("/") else e) for p in (t, script) for e in entries), t
    assert "tests/test_deliver.py" not in deliver.DELIVERY_TESTS


# -- review 1 of the circuit (2026-12-15): a durable fast lane, one delivery at a time ---------------------------------

def test_a_failed_reading_of_the_swap_is_never_read_done_and_is_read_again(monkeypatch):
    """Finding 1: the error of a failed reading carries the command, whose text names `DONE:` — it was read DONE. Only
    the reading's stdout counts; an ssh failure is read again at the next poll; Held and a timeout stop the chain."""
    import subprocess
    deliver = _load("deliver.py")
    monkeypatch.setattr(deliver.time, "sleep", lambda s: None)
    left = [RuntimeError(f"`{deliver.swap_reading('x')}` failed (255): ssh: connect to host mnew port 22: timed out"),
            "active\n", "inactive\n12:01:02 DONE: aaaaaaaa served\n"]

    def mainnet(c):
        if "systemd-run" in c:
            return ""
        got = left.pop(0)
        if isinstance(got, Exception):
            raise got
        return got
    monkeypatch.setattr(deliver, "mainnet", mainnet)
    deliver.swap("a" * 40)
    assert left == []
    for stop in (deliver.Held("not run"), subprocess.TimeoutExpired("ssh", 300)):
        def stopped(c, stop=stop):
            if "systemd-run" in c:
                return ""
            raise stop
        monkeypatch.setattr(deliver, "mainnet", stopped)
        with pytest.raises(type(stop)):
            deliver.swap("a" * 40)


def test_the_release_is_marked_served_at_done_and_an_unread_inspect_never_stops_the_proof(tmp_path, monkeypatch):
    """Finding 2: the mark waited for `inspect`; an inspect that failed left the release served, unmarked, unproven."""
    deliver = _load("deliver.py")
    monkeypatch.setattr(deliver, "LOGS", tmp_path)
    monkeypatch.setattr(deliver, "swap", lambda sha: None)

    def mainnet(c):
        if "inspect" in c:
            raise RuntimeError("`inspect` failed (255): ssh down")
        return ""
    monkeypatch.setattr(deliver, "mainnet", mainnet)
    assert deliver.hold("a" * 40, "b" * 40, "fast")
    log = {}
    deliver.install("a" * 40, tmp_path / "x.bundle", log, lambda: None)
    assert log["served"] and deliver.pending()["state"] == "installed"


def test_a_chain_ended_after_the_swap_is_pending_refuses_any_other_delivery_and_resumes_to_its_proof_due(
        tmp_path, monkeypatch, capsys):
    """Findings 2 and 4: the process ends between the swap and the end of the delivery (here a reading that does not
    parse); PENDING.json stays, a new delivery is refused, `--resume` marks its proof due and releases it."""
    import json
    deliver, (served, docs, _, new), proved, stamp = _chain(tmp_path, monkeypatch)
    stamp(docs)
    real_after = deliver.after_install

    def dies(sha, served, log, save):
        raise ValueError("Expecting value: line 1 column 1")
    monkeypatch.setattr(deliver, "after_install", dies)
    with pytest.raises(ValueError):
        deliver.main(["--sha", docs, "--served-commit", served])
    held = json.loads((tmp_path / "deliveries" / "PENDING.json").read_text())
    assert (held["sha"], held["previous"], held["lane"], held["state"]) == (docs, served, "fast", "installing")
    assert deliver.served_commit() == docs
    #: ANOTHER DELIVERY REFUSED, BEFORE ANYTHING
    assert deliver.main(["--sha", new, "--served-commit", served]) == 2
    assert "a delivery is pending" in capsys.readouterr().out and deliver.steps == [("install", docs)]
    assert deliver.main(["1722", "--review", "head x"]) == 2
    #: TWO DELIVERIES STARTED TOGETHER: ONE ALONE HOLDS IT
    assert not deliver.hold(new, served, "fast")
    #: RESUMED: ITS PROOF DUE AT THE DAILY RUN, THEN RELEASED; NOTHING DISPATCHED
    monkeypatch.setattr(deliver, "after_install", real_after)
    assert deliver.main(["--resume"]) == 0
    assert deliver.steps == [("install", docs)] and proved == [] and deliver.pending() is None
    assert json.loads((tmp_path / "deliveries" / f"{docs}.json").read_text())["proof_due"] == "daily"


@pytest.mark.parametrize("logged, machine, due, left", [
    ({}, None, False, False),                                         # never swapped: nothing to undo
    ({"install_started": "t", "served": "t"}, None, True, False),     # served: its proof due at the daily run
    #: REVIEW 2 OF THE CIRCUIT (2026-12-15): a swap never read DONE — the machine read, never a rollback
    ({"install_started": "t"}, "previous", False, False),             # the release before served: never installed
    ({"install_started": "t"}, "sha", True, False),                   # itself served: marked, its proof due
    ({"install_started": "t"}, "other", False, True),                 # anything else: stop, still pending
    ({"install_started": "t"}, "unread", False, True),
])
def test_resume_reads_the_machine_and_never_guesses_a_rollback(tmp_path, monkeypatch, logged, machine, due, left):
    import json
    deliver, (served, docs, _, new), proved, stamp = _chain(tmp_path, monkeypatch)
    log_file = tmp_path / "deliveries" / f"{docs}.json"
    log_file.write_text(json.dumps({"commit": docs, **logged}))
    on = {"previous": served, "sha": docs, "other": new, "unread": None, None: None}[machine]
    monkeypatch.setattr(deliver, "served_on_machine", lambda: on)
    assert deliver.hold(docs, served, "fast")
    deliver.main(["--resume"])
    assert deliver.steps == [] and proved == [] and (deliver.pending() is not None) == left
    assert not (tmp_path / "deliveries" / deliver.ROLLED_BACK_NAME).exists()
    got = json.loads(log_file.read_text())
    assert ("install_refused" in got) == (machine == "previous") and bool(got.get("served")) == due
    assert (got.get("proof_due") == "daily") == due


@pytest.mark.parametrize("lane, on", [("fast", "previous"), ("fast", "sha"), ("capital", "previous")])
def test_resume_never_says_nothing_to_undo_while_the_swap_left_mainnet_closed(tmp_path, monkeypatch, capsys, lane, on):
    """Incident of 2026-12-17, 13:17 UTC: the swap to e68c8ef2 left the three services at their start limit and trading
    closed; `--resume` said « e68c8ef2 was never installed; nothing to undo ». It reads the machine, whichever release
    is served: trading closed or a service down is said loudly and written for the session start, until a `--resume`
    reads Mainnet open and up. The delivery itself is let go as before: trading closed by Vincent's own decision never
    stops every merge (review of the delta)."""
    import json
    deliver, (served, docs, _, new), proved, stamp = _chain(tmp_path, monkeypatch)
    (tmp_path / "deliveries" / f"{docs}.json").write_text(json.dumps({"commit": docs, "install_started": "t"}))
    monkeypatch.setattr(deliver, "served_on_machine", lambda: {"previous": served, "sha": docs}[on])
    left = "trading closed (no trading.env); openinterests-mainnet-approval.service failed"
    monkeypatch.setattr(deliver, "machine_left", lambda: left)
    assert deliver.hold(docs, served, lane)
    assert deliver.main(["--resume"]) == 1
    out = capsys.readouterr().out
    assert "MAINNET LEFT CLOSED" in out and left in out and "nothing to undo" not in out
    assert deliver.pending() is None                                                   # merges never held for it
    digest = _load("daily_digest.py")
    said = digest.left_closed(tmp_path / "deliveries")
    assert said.startswith("MAINNET LEFT CLOSED") and left in said and docs[:8] in said
    #: STILL CLOSED: the next `--resume`, no delivery pending, says it again
    capsys.readouterr()
    deliver.main(["--resume"])
    assert "MAINNET LEFT CLOSED" in capsys.readouterr().out
    #: PUT BACK OPEN AND UP: the next `--resume` reads it, and the session start says nothing more
    monkeypatch.setattr(deliver, "machine_left", lambda: "")
    deliver.main(["--resume"])
    assert digest.left_closed(tmp_path / "deliveries") == "" and deliver.steps == [] and proved == []


def test_a_rollback_found_already_done_still_reads_whether_mainnet_was_left_closed(tmp_path, monkeypatch, capsys):
    """Adversarial review of the delta: the rollback's swap put the previous release back, its reopen failed; the
    resumed rollback stops on « already served » and was read done, Mainnet closed, in silence."""
    deliver = _load("deliver.py")
    monkeypatch.setattr(deliver, "LOGS", tmp_path)
    prev, bad = "1" * 40, "2" * 40

    def stop(sha, rollback=False):
        raise RuntimeError("the swap to 11111111 ended without DONE: read … (STOP: 11111111 is already served — "
                           "nothing done)")
    monkeypatch.setattr(deliver, "swap", stop)
    monkeypatch.setattr(deliver, "served_on_machine", lambda: prev)
    monkeypatch.setattr(deliver, "machine_left", lambda: "trading closed (no trading.env)")
    assert deliver.hold(bad, prev, "fast")
    deliver.rollback(prev, bad, {"served": "t"}, lambda: None)
    assert "MAINNET LEFT CLOSED" in capsys.readouterr().out
    assert "trading closed" in _load("daily_digest.py").left_closed(tmp_path)


def test_the_machine_is_read_open_and_up_from_one_read_only_command(monkeypatch):
    deliver = _load("deliver.py")
    seen = []

    def read(c):
        seen.append(c)
        return answers.pop(0)
    monkeypatch.setattr(deliver, "mainnet", read)
    answers = ["open\nactive\nactive\nactive\nactive\n",
               "closed\nfailed\nactive\nactive\ninactive\n"]
    assert deliver.real_machine_left() == ""
    got = deliver.real_machine_left()
    assert got.startswith("trading closed") and "openinterests-mainnet-approval.service failed" in got
    assert "openinterests-mainnet-signer.service inactive" in got
    assert _load("mainnet_guard.py").reason(seen[0]) is None                           # a read: never a click

    def down(c):
        raise RuntimeError("ssh: connect timed out")
    monkeypatch.setattr(deliver, "mainnet", down)
    assert deliver.real_machine_left().startswith("Mainnet unread")                          # unread is never « all is well »


def test_a_rollback_whose_swap_says_already_served_is_done_when_the_machine_serves_the_release_put_back(
        tmp_path, monkeypatch):
    deliver = _load("deliver.py")
    monkeypatch.setattr(deliver, "LOGS", tmp_path)
    prev, bad = "1" * 40, "2" * 40

    def stop(sha, rollback=False):
        raise RuntimeError("the swap to 11111111 ended without DONE: read … (STOP: 11111111 is already served — "
                           "nothing done)")
    monkeypatch.setattr(deliver, "swap", stop)
    for on, done in ((prev, True), (bad, False), (None, False)):
        assert deliver.hold(bad, prev, "fast")
        monkeypatch.setattr(deliver, "served_on_machine", lambda on=on: on)
        log = {"served": "t"}
        if done:
            deliver.rollback(prev, bad, log, lambda: None)
            assert deliver.pending() is None and "served" not in log and deliver.rolled_back()["sha"] == bad
        else:
            with pytest.raises(RuntimeError):
                deliver.rollback(prev, bad, log, lambda: None)
            assert deliver.pending()["state"] == "rollback_failed"
            deliver.release_pending()


def test_a_dispatch_that_fails_or_a_record_refused_is_no_red_and_rolls_nothing_back(tmp_path, monkeypatch):
    """Review 2 of the circuit (2026-12-15): `gh workflow run` failing, or the record refused after a run that concluded
    success, raised the same RuntimeError as a red, and the fast lane rolled back on it."""
    deliver = _load("deliver.py")
    monkeypatch.setattr(deliver, "LOGS", tmp_path)
    monkeypatch.setattr(deliver.time, "sleep", lambda s: None)

    def gh(*args):
        raise RuntimeError("gh workflow run: HTTP 502")
    monkeypatch.setattr(deliver, "gh", gh)
    with pytest.raises(deliver.Unread, match="not dispatched"):
        deliver.prove("a" * 40, {}, lambda: None)
    monkeypatch.setattr(deliver, "watch", lambda run, log, save: log.update(proof_conclusion="success"))
    monkeypatch.setattr(deliver.subprocess, "run", lambda *a, **k: type("R", (), {"returncode": 1, "stdout": ""})())
    with pytest.raises(deliver.Unread, match="record was refused"):
        deliver.prove("a" * 40, {"proof_run": 7}, lambda: None)


def test_the_daily_proof_unread_or_read_without_a_red_rolls_nothing_back_and_holds_the_next_delivery(
        tmp_path, monkeypatch, capsys):
    """The daily proof (2026-12-17): the runs on main unread, or a run listed red whose reading says otherwise, are no
    verdict: nothing rolled back, the release still awaiting its proof; a new delivery is refused while unread."""
    deliver, (served, docs, _, _), proved, stamp = _chain(tmp_path, monkeypatch)
    _proven_served(tmp_path, served)
    stamp(docs)
    assert deliver.main(["--sha", docs]) == 0

    def unread():
        raise deliver.Unread("the full proofs on main unread (HTTP 502)")
    monkeypatch.setattr(deliver, "proof_runs", unread)
    assert deliver.main(["--resume"]) == 1 and "unread" in capsys.readouterr().out
    after = _beside(deliver, docs, "README.md", "# again")
    stamp(after)
    assert deliver.main(["--sha", after]) == 2 and "nothing delivered" in capsys.readouterr().out
    monkeypatch.setattr(deliver, "proof_runs", lambda: [_listed(9, docs, "failure")])
    monkeypatch.setattr(deliver, "watch", lambda run_id, log, save: log.update(proof_conclusion="success"))
    assert deliver.main(["--resume"]) == 1
    assert deliver.steps == [("install", docs)] and [u for u, _ in deliver.unproven()] == [docs]
    assert deliver.pending() is None and deliver.rolled_back() is None


def test_a_run_that_answered_nothing_is_passed_over_and_a_cancelled_red_is_a_red(tmp_path, monkeypatch, capsys):
    """Reviews of #1737: a run failed or cancelled before its tests (a runner lost, a relaunch refused while the first
    run goes on) answered nothing, as the daily gate reads it: no rollback, the release waits for the next daily run;
    the commit's first answer that is red decides, even after one that answered nothing; a run cancelled after a lane's
    tests failed is a red."""
    deliver, (served, docs, _, _), proved, stamp = _chain(tmp_path, monkeypatch)
    _proven_served(tmp_path, served)
    stamp(docs)
    assert deliver.main(["--sha", docs]) == 0
    deliver.runs, deliver.silent = [_listed(9, docs, "failure"), _listed(10, docs, "cancelled")], {9, 10}
    assert deliver.main(["--resume"]) == 0 and "await the daily full proof" in capsys.readouterr().out
    assert deliver.steps == [("install", docs)] and [u for u, _ in deliver.unproven()] == [docs]
    deliver.silent = {9}
    read = []

    def red(run_id, log, save):
        read.append(run_id)
        log.update(_red({"fast (1)": "failure"}, {"fast (1)": {"failed": ["FAILED tests/test_web.py::test_a - x"],
                                                               "errors": [RUNNER]}}, conclusion="cancelled"))
        raise RuntimeError(f"not proven: run {run_id} red")
    monkeypatch.setattr(deliver, "watch", red)
    assert deliver.main(["--resume"]) == 1 and read == [10]
    assert deliver.steps == [("install", docs), ("rollback", served)]


def test_a_capital_delivery_s_own_red_takes_no_fast_release_back_before_the_next_daily_run(tmp_path, monkeypatch, capsys):
    """2026-12-16 to 22: five roll backs took seven fast releases back, each for the red proof of a capital delivery
    merged above it and never installed. That red leaves the releases served, awaiting their proof, until the daily
    run's next hour (03:00 UTC), then counts; that commit installed, or not a capital delivery, it counts at once."""
    import json
    deliver, (served, docs, orders, _), proved, stamp = _chain(tmp_path, monkeypatch)
    _proven_served(tmp_path, served)
    stamp(docs)
    assert deliver.main(["--sha", docs]) == 0
    log = tmp_path / "deliveries" / f"{orders}.json"
    deliver.runs = [dict(_listed(9, orders, "failure", event="workflow_dispatch"), createdAt="2026-12-17T14:00:00Z")]
    own = {"commit": orders, "path": "capital", "proof": "red"}
    log.write_text(json.dumps(own))
    monkeypatch.setattr(deliver, "now", lambda: "2026-12-18T02:59:59Z")
    assert deliver.main(["--resume"]) == 0 and "await the daily full proof" in capsys.readouterr().out
    assert deliver.steps == [("install", docs)] and [u for u, _ in deliver.unproven()] == [docs]

    def red(run_id, got, save):
        got.update(_red({"fast (1)": "failure"}, {"fast (1)": {"failed": ["FAILED tests/test_web.py::test_a - x"],
                                                              "errors": [RUNNER]}}))
        raise RuntimeError(f"not proven: run {run_id} red")
    monkeypatch.setattr(deliver, "watch", red)
    for other in (dict(own, installed="2026-12-17T15:00:00Z"), dict(own, path="fast")):
        log.write_text(json.dumps(other))
        assert deliver.settle(act=False)[0] == "red"
    log.write_text(json.dumps(own))
    assert deliver.settle(act=False)[0] == "waiting"
    #: THE DAY'S OWN RUN ON THAT SAME COMMIT IS THE DAY'S ANSWER
    dispatched = deliver.runs
    deliver.runs = [dict(dispatched[0], event="schedule", createdAt="2026-12-18T03:00:10Z")]
    monkeypatch.setattr(deliver, "now", lambda: "2026-12-18T04:00:00Z")
    assert deliver.settle(act=False)[0] == "red"
    deliver.runs = dispatched
    monkeypatch.setattr(deliver, "now", lambda: "2026-12-18T02:59:59Z")
    #: A PROOF OF THE SMALL HOURS IS THAT NIGHT'S
    early = dict(deliver.runs[0], createdAt="2026-12-18T01:00:00Z")
    assert deliver.own_red(early)
    monkeypatch.setattr(deliver, "now", lambda: "2026-12-18T03:00:00Z")
    assert not deliver.own_red(early)
    assert deliver.main(["--resume"]) == 1 and deliver.steps[-1] == ("rollback", served)


@pytest.mark.parametrize("jobs, red", [
    #: a lane's tests failed; `verify` refused after every lane played; a run cancelled after a lane's tests failed
    ([{"name": "fast (1)", "steps": [{"name": "The whole fast suite, part 1 of 3", "conclusion": "failure"}]}], True),
    ([{"name": "due", "steps": [{"name": "The head not answered yet", "conclusion": "success"}]},
      {"name": "fast (1)", "steps": [{"name": "The whole fast suite, part 1 of 3", "conclusion": "success"}]},
      {"name": "verify", "steps": [{"name": "Every required test played, in its part", "conclusion": "failure"}]}],
     True),
    #: a relaunch refused in its first step; `plan` red; `verify` red while a lane never ran its tests; nothing
    ([{"name": "plan", "steps": [{"name": "No rerun, no relaunch whose inputs did not change",
                                  "conclusion": "failure"}]}], False),
    ([{"name": "due", "steps": []}, {"name": "plan", "steps": [{"name": "Plan", "conclusion": "failure"}]}], False),
    ([{"name": "fast (1)", "steps": [{"name": "Install", "conclusion": "failure"}]},
      {"name": "verify", "steps": [{"name": "Every required test played, in its part", "conclusion": "failure"}]}],
     False),
    ([], False),
])
def test_a_run_answered_red_only_when_its_tests_did(monkeypatch, jobs, red):
    import json
    deliver = _load("deliver.py")
    monkeypatch.setattr(deliver, "gh", lambda *a: json.dumps({"jobs": jobs}))
    assert deliver.answered_red(7) is red

    def down(*a):
        raise RuntimeError("HTTP 502")
    monkeypatch.setattr(deliver, "gh", down)
    with pytest.raises(deliver.Unread):
        deliver.answered_red(7)


def test_the_capital_lane_s_proof_plays_every_test_and_the_fast_lane_dispatches_none(tmp_path, monkeypatch):
    """Review 2 of the circuit (2026-12-15): the proof before a capital installation, and the one that clears a
    rollback's marks, ignore the quarantine (`quarantine=play`, the workflow's OI_QUARANTINE). The fast lane dispatches
    no proof (the daily one, 2026-12-17, keeps the quarantine: a scheduled run has no `quarantine` input)."""
    import json
    deliver, (served, docs, orders, _), proved, stamp = _chain(tmp_path, monkeypatch)
    stamp(docs)
    assert deliver.main(["--sha", orders, "--served-commit", served]) == 0 and deliver.played == [True]
    assert deliver.main(["--sha", docs, "--served-commit", served]) == 0 and deliver.played == [True]
    assert deliver.dispatch_args("a" * 40, True)[-2:] == ["-f", "quarantine=play"]
    assert "quarantine=play" not in deliver.dispatch_args("a" * 40, False)
    flow = (ROOT / ".github" / "workflows" / "browser-nightly.yml").read_text()
    assert "      quarantine:\n" in flow and "OI_QUARANTINE: ${{ inputs.quarantine == 'play' && 'play' || '' }}" in flow
    #: A PLAYED PROOF'S RECORD SAYS SO: the one that clears the machine's mark of a rollback
    fresh = _load("deliver.py")
    monkeypatch.setattr(fresh, "LOGS", tmp_path)
    monkeypatch.setattr(fresh, "PROOFS", tmp_path / "proofs")
    sha = "c" * 40
    (tmp_path / "proofs" / f"{sha}.json").write_text(json.dumps({"commit": sha, "workflow": "browser-nightly.yml"}))
    monkeypatch.setattr(fresh, "watch", lambda run, log, save: None)
    monkeypatch.setattr(fresh.subprocess, "run", lambda *a, **k: type("R", (), {"returncode": 0, "stdout": ""})())
    fresh.prove(sha, {"proof_run": 7, "proof_played": True}, lambda: None)
    assert json.loads((tmp_path / "proofs" / f"{sha}.json").read_text())["quarantine"] == "played"


def test_a_failed_rollback_stays_pending_and_is_tried_again(tmp_path, monkeypatch):
    """Finding 3: a rollback that failed left the red release marked served, said nowhere."""
    import json
    deliver = _load("deliver.py")
    monkeypatch.setattr(deliver, "LOGS", tmp_path)
    prev, bad = "1" * 40, "2" * 40
    assert deliver.hold(bad, prev, "fast")

    def down(sha, rollback=False):
        raise RuntimeError("the swap to 11111111 ended without DONE")
    monkeypatch.setattr(deliver, "swap", down)
    log = {"served": "2026-12-15T10:00:00Z"}
    with pytest.raises(RuntimeError):
        deliver.rollback(prev, bad, log, lambda: None)
    held = deliver.pending()
    assert held["state"] == "rollback_failed" and "without DONE" in held["why"] and log["served"]
    sys_path = str(ROOT / "scripts")
    import sys
    sys.path.insert(0, sys_path)
    import daily_digest
    assert daily_digest.pending(tmp_path / "PENDING.json").startswith("ROLLBACK FAILED: 22222222")
    swapped = []
    monkeypatch.setattr(deliver, "swap", lambda sha, rollback=False: swapped.append(sha))
    (tmp_path / f"{bad}.json").write_text(json.dumps({"commit": bad, **log}))
    assert deliver.main(["--resume"]) == 1 and swapped == [prev] and deliver.pending() is None
    assert deliver.served_commit() == prev


def test_after_a_rollback_the_next_delivery_takes_the_capital_lane_until_a_full_proof_is_green(tmp_path, monkeypatch):
    """Finding 5: the commit rolled back was installed again by the next fast delivery, which contained it."""
    import json
    deliver, (served, docs, _, _), proved, stamp = _chain(tmp_path, monkeypatch)
    _proven_served(tmp_path, served)
    stamp(docs)
    monkeypatch.setattr(deliver, "rollback", deliver.real_rollback)
    monkeypatch.setattr(deliver, "swap", lambda sha, rollback=False: deliver.steps.append(("swap", sha, rollback)))
    assert deliver.main(["--sha", docs]) == 0
    second = _beside(deliver, docs, "README.md", "# second")
    stamp(second)
    assert deliver.main(["--sha", second]) == 0
    #: THE DAILY PROOF OF THE HEAD, RED ON A PRODUCT TEST: A NEW DELIVERY REFUSED, `--resume` PUTS THE LAST PROVEN BACK
    deliver.runs = [_listed(9, second, "failure")]

    def red(run_id, log, save):
        log.update(_red({"fast (1)": "failure"}, {"fast (1)": {"failed": ["FAILED tests/test_web.py::test_a"],
                                                               "errors": [RUNNER]}}))
        raise RuntimeError(f"not proven: run {run_id} red")
    monkeypatch.setattr(deliver, "watch", red)
    third = _beside(deliver, second, "README.md", "# third")
    stamp(third)
    assert deliver.main(["--sha", third]) == 2 and deliver.steps[-1] == ("install", second)
    assert deliver.main(["--resume"]) == 1
    assert deliver.steps[-1] == ("swap", served, True) and deliver.pending() is None
    assert deliver.served_commit() == served and deliver.unproven() == []
    for u in (docs, second):
        got = json.loads((tmp_path / "deliveries" / f"{u}.json").read_text())
        assert got["rolled_back"] and "served" not in got and "proof_due" not in got
    assert deliver.rolled_back()["sha"] == second
    deliver.runs = []
    after = _beside(deliver, second, "README.md", "# again")
    stamp(after)
    hits, why = deliver.needs_full(served, after)
    assert hits is None and "was rolled back" in why
    monkeypatch.setattr(deliver, "prove", lambda sha, log, save, play=False: deliver.steps.append(("prove", sha)))
    #: REVIEW 2 OF THE CIRCUIT: THE MARK STAYS WHEN THE CAPITAL LANE'S INSTALLATION FAILS
    monkeypatch.setattr(deliver, "install", lambda *a: (_ for _ in ()).throw(RuntimeError("the swap ended without DONE")))
    assert deliver.main(["--sha", after, "--served-commit", served]) == 1 and deliver.rolled_back()
    assert deliver.pending()["lane"] == "capital" and deliver.main(["--resume"]) == 0 and deliver.rolled_back()
    monkeypatch.setattr(deliver, "install", lambda sha, packed, log, save: deliver.steps.append(("install", sha)))
    assert deliver.main(["--sha", after, "--served-commit", served]) == 0
    assert deliver.steps[-2:] == [("prove", after), ("install", after)]
    assert deliver.needs_full(served, after)[0] == []
    assert json.loads((tmp_path / "deliveries" / f"{docs}.json").read_text())["rolled_back"]


def test_a_green_proof_alone_never_clears_the_rolled_back_mark(tmp_path, monkeypatch):
    """Review 2 of the circuit (2026-12-15): cleared by `prove`, the mark went before the capital lane's installation."""
    deliver = _load("deliver.py")
    monkeypatch.setattr(deliver, "LOGS", tmp_path)
    (tmp_path / deliver.ROLLED_BACK_NAME).write_text('{"sha": "x"}')
    monkeypatch.setattr(deliver, "watch", lambda run, log, save: None)
    monkeypatch.setattr(deliver.subprocess, "run", lambda *a, **k: type("R", (), {"returncode": 0, "stdout": ""})())
    deliver.prove("a" * 40, {"proof_run": 7}, lambda: None)
    assert deliver.rolled_back() is not None


def test_only_the_listed_paths_take_the_capital_lane_a_file_that_imports_the_capital_is_fast(tmp_path, monkeypatch):
    """Vincent, 2026-12-15, on review 1's finding 8 (56 files of src/ import orders/, execution/ or account/): « Non, je
    préfère que ça couvre plus de choses, l'avoir rapide. J'accepte le risque. » The capital lane is the paths
    deploy/capital-paths.txt lists, a file added under src/, and the delivery after a rollback: nothing read from the
    imports."""
    deliver, (served, docs, orders, new), proved, stamp = _chain(tmp_path, monkeypatch)
    caller = _beside(deliver, new, "src/openinterests/newdir/x.py", "from openinterests.orders import place\n")
    assert deliver.needs_full(new, caller)[0] == []
    listed = _beside(deliver, caller, "src/openinterests/orders/place.py", "# changed\n")
    assert deliver.needs_full(caller, listed)[0] == ["src/openinterests/orders/place.py"]
