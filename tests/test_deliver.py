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
    return mod


def _all_gestures(deliver, sha):
    stamp = "20261215T120000"
    return deliver.gestures(sha, Path.home() / ".cache" / "openinterests" / f"oi-{sha}.bundle") + [
        deliver.swap_command(sha, stamp), deliver.swap_reading(stamp), deliver.INSPECT]


def test_every_mainnet_gesture_deliver_runs_passes_the_guard_without_a_click(monkeypatch, tmp_path):
    deliver, guard = _load("deliver.py"), _load("mainnet_guard.py")
    sha = "3131a32c344beb3533700d0f80df910d428ee832"
    monkeypatch.setattr(guard, "on_main", lambda s: s == sha)
    commands = _all_gestures(deliver, sha)
    assert len(commands) == 6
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
    monkeypatch.setattr(deliver, "prove", lambda sha, log, save: (proved.append(sha), steps.append(("prove", sha))))
    monkeypatch.setattr(deliver, "bundle", lambda sha: tmp_path / f"oi-{sha}.bundle")
    monkeypatch.setattr(deliver, "install", lambda sha, packed, log, save: steps.append(("install", sha)))
    monkeypatch.setattr(deliver, "rollback", lambda prev, sha, log, save: steps.append(("rollback", prev)))
    deliver.steps = steps

    def stamp(sha, base=None, files=("tests/t.py",)):
        tree = subprocess.run(["git", "-C", str(repo), "rev-parse", f"{sha}^{{tree}}"], capture_output=True,
                              text=True, check=True).stdout.strip()
        (stamps / tree).write_text(json.dumps({"version": 1, "tree": tree, "base": base or shas[0],
                                               "files": list(files), "whole": [], "journeys": False, "selector": {},
                                               "env": {}}))
        return tree
    return deliver, shas, proved, stamp


def test_a_diff_without_capital_is_installed_on_its_local_record_then_proven(tmp_path, monkeypatch):
    """L1 of the lighter circuit: installed without a prior full proof, the full proof after."""
    import json
    deliver, (served, docs, _, _), proved, stamp = _chain(tmp_path, monkeypatch)
    tree = stamp(docs)
    assert deliver.main(["--sha", docs, "--served-commit", served]) == 0
    assert deliver.steps == [("install", docs), ("prove", docs)]
    record = json.loads((tmp_path / "proofs" / f"{docs}.json").read_text())
    assert (record["commit"], record["workflow"], record["tree"]) == (docs, "local", tree)
    assert json.loads((tmp_path / "deliveries" / f"{docs}.json").read_text())["path"] == "fast"


def test_a_diff_touching_the_capital_is_proven_before_it_is_installed(tmp_path, monkeypatch):
    """L2: the capital lane, unchanged — the full proof green first."""
    deliver, (served, _, orders, _), proved, stamp = _chain(tmp_path, monkeypatch)
    stamp(orders)
    assert deliver.main(["--sha", orders, "--served-commit", served]) == 0
    assert deliver.steps == [("prove", orders), ("install", orders)]
    assert not (tmp_path / "proofs" / f"{orders}.json").exists()


def test_a_red_full_proof_stops_the_capital_lane_before_anything_is_installed(tmp_path, monkeypatch):
    deliver, (served, _, orders, _), proved, stamp = _chain(tmp_path, monkeypatch)

    def red(sha, log, save):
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


@pytest.mark.parametrize("failures, back", [
    ({"fast (1)": ["FAILED tests/test_pages_policy.py::test_the_dashboard_s_list_is_the_code_s: assert x"]}, True),
    ({"browser (2)": ["FAILED test_x (tests/test_asset_page.py:218): AssertionError"]}, True),
    ({"verify": ["Process completed with exit code 1."]}, True),
    ({"fast (1)": ["FAILED tests/test_pr_says.py::test_x: assert 1", "FAILED tests/test_harness_rules.py::test_y"]},
     False),
    #: JOB BY JOB (security review of the circuit, 2026-12-15): one job naming only delivery tests, another naming none
    ({"fast (1)": ["FAILED tests/test_pr_says.py::test_x: assert 1"], "browser (1)": ["its log unread"]}, True),
    #: a delivery test beside a product one in the same job
    ({"fast (1)": ["FAILED tests/test_pr_says.py::test_x", "FAILED tests/test_web.py::test_y"]}, True),
    #: the test of a capital script is never a delivery test: deliver.py runs the Mainnet gestures
    ({"fast (1)": ["FAILED tests/test_deliver.py::test_x: assert 1"]}, True),
    #: a red that recorded no failure at all
    ({}, True),
    #: FAILING CLOSED (security review, 2026-12-15): a FAILED line whose file is not read, and a list cut
    ({"fast (1)": ["FAILED tests/test_pr_says.py::test_x", "FAILED test_y: assert 1"]}, True),
    ({"fast (1)": ["FAILED tests/test_pr_says.py::test_x", "... and 3 more"]}, True),
])
def test_a_red_product_test_after_the_fast_lane_puts_the_served_release_back(tmp_path, monkeypatch, failures, back):
    """L1: the full proof red on a product test (or on tests it cannot name) → `mainnet-swap.sh <previous served sha>`;
    red on the delivery's own tests only, the new release stays served."""
    deliver, (served, docs, _, _), proved, stamp = _chain(tmp_path, monkeypatch)
    stamp(docs)

    def red(sha, log, save):
        log["proof_failures"] = failures
        raise RuntimeError("not proven: run 1 red")
    monkeypatch.setattr(deliver, "prove", red)
    assert deliver.main(["--sha", docs, "--served-commit", served]) == 1
    assert deliver.steps == [("install", docs)] + ([("rollback", served)] if back else [])


def test_the_rollback_swaps_the_previous_release_and_moves_the_served_mark(tmp_path, monkeypatch):
    import json
    deliver = _load("deliver.py")
    monkeypatch.setattr(deliver, "LOGS", tmp_path)
    swapped = []
    monkeypatch.setattr(deliver, "swap", swapped.append)
    prev, bad = "1" * 40, "2" * 40
    (tmp_path / f"{prev}.json").write_text(json.dumps({"commit": prev, "served": "2026-12-14T00:00:00Z"}))
    log = {"served": "2026-12-15T10:00:00Z"}
    (tmp_path / f"{bad}.json").write_text(json.dumps({"commit": bad, **log}))
    deliver.rollback(prev, bad, log, lambda: (tmp_path / f"{bad}.json").write_text(json.dumps({"commit": bad, **log})))
    assert swapped == [prev] and "served" not in log and log["rolled_back"]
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


def _beside(deliver, parent, path):
    """A commit on `parent` changing `path`, origin/main moved to it."""
    import subprocess
    repo = str(deliver.ROOT)
    subprocess.run(["git", "-C", repo, "checkout", "-q", parent], check=True)
    (deliver.ROOT / path).parent.mkdir(parents=True, exist_ok=True)
    (deliver.ROOT / path).write_text("changed " + path)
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
    assert deliver.steps == [("install", docs), ("prove", docs)]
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
    assert deliver.main(["--sha", docs]) == 0 and deliver.steps == [("install", docs), ("prove", docs)]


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
    out = deliver.compose_proof(1722, "Opus relecteur, fresh context, head and base read: approve, no finding",
                                "relecteur (Opus)")
    proof = json.loads(out.read_text())
    assert (proof["head"], proof["base"], proof["pr"]) == (docs, docs, 1722) and tree in proof["local"]["receipt"]
    sys.path.insert(0, str(ROOT / "scripts"))
    import merge_guard
    assert merge_guard.load_proof(out, 1722) == (docs, docs)
    (tmp_path / "local-green" / tree).unlink()
    with pytest.raises(RuntimeError, match="no local receipt"):
        deliver.compose_proof(1722, "approve", "relecteur (Opus)")


def test_a_pr_without_the_review_s_receipt_or_a_proof_is_refused(capsys):
    deliver = _load("deliver.py")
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


def test_the_failures_are_kept_whole_and_a_cut_list_rolls_back():
    """Security review of the circuit (2026-12-15): every failing file kept (the rollback reads them all); a list marked
    truncated, or cut for a print, never leaves the new release served."""
    deliver = _load("deliver.py")
    log = "".join(f"FAILED tests/test_pr_says.py::test_{i} - assert 1\n" for i in range(30))
    log += "FAILED tests/test_web.py::test_last - assert 1\n"
    got = deliver.failures(log)
    assert len(got) == 31 and got[-1].startswith("FAILED tests/test_web.py")
    assert deliver.product_red({"proof_failures": {"fast (1)": got}})
    only = deliver.failures(log.rsplit("FAILED tests/test_web.py", 1)[0])
    assert not deliver.product_red({"proof_failures": {"fast (1)": only}})
    assert deliver.product_red({"proof_failures": {"fast (1)": deliver.failures(log, limit=20)}})
    assert deliver.product_red({"proof_failures": {"fast (1)": only}, "proof_truncated": ["fast (1)"]})
