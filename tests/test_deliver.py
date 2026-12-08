"""The one delivery chain (`scripts/deliver.py`): the Mainnet gestures it prints pass the Mainnet guard as written —
the chain never needs a wrapper that would hide them from it (the escape #1573 closed)."""
from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _load(file):
    spec = importlib.util.spec_from_file_location(Path(file).stem, ROOT / "scripts" / file)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_every_mainnet_gesture_printed_passes_the_guard_without_a_click(monkeypatch, tmp_path):
    deliver, guard = _load("deliver.py"), _load("mainnet_guard.py")
    sha = "3131a32c344beb3533700d0f80df910d428ee832"
    monkeypatch.setattr(guard, "on_main", lambda s: s == sha)
    printed = deliver.gestures(sha, Path.home() / ".cache" / "openinterests" / f"oi-{sha}.bundle")
    commands = [x for x in printed.split("\n") if x and not x.startswith(("#", "C="))]
    assert len(commands) == 3
    for c in commands:
        c = c.replace("$C", deliver.SSH)
        assert guard.reason(c) is None, c


def test_the_printed_checks_read_mainnet_s_incidents_through_inspect(monkeypatch):
    """Vincent's objection on 6f1bc041 (2026-11-30): « Le message généré par `deliver.py` renvoie encore vers le contrôle
    d'incidents qui lit Testnet par défaut. » The checks after the swap name `inspect` — its exact gesture, which the
    guard lets pass — never a bare incident check."""
    deliver, guard = _load("deliver.py"), _load("mainnet_guard.py")
    sha = "3131a32c344beb3533700d0f80df910d428ee832"
    printed = deliver.gestures(sha, Path("/tmp/x.bundle"))
    assert "incidents.py check" not in printed
    inspect = next(x for x in printed.split("\n") if "mainnet-env.sh inspect" in x)
    gesture = inspect[inspect.index("ssh "):].split("`")[0].strip()
    assert guard.reason(gesture.replace("$C", deliver.SSH)) is None, gesture


def test_a_commit_outside_main_is_never_installed_by_the_printed_gestures(monkeypatch, tmp_path):
    deliver, guard = _load("deliver.py"), _load("mainnet_guard.py")
    sha = "f" * 40
    monkeypatch.setattr(guard, "on_main", lambda s: False)
    printed = deliver.gestures(sha, Path("/tmp/x.bundle"))
    swap = next(x for x in printed.split("\n") if "mainnet-swap.sh" in x).replace("$C", deliver.SSH)
    assert guard.reason(swap)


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


# -- the proof by the risk (framing 89-livraison-continue, Vincent 2026-12-08: « je ne veux pas qu'on fasse des preuves
# complètes à chaque fois »): a diff without capital is recorded locally, one with capital dispatches the full proof ----

def _chain(tmp_path, monkeypatch):
    """A repository whose first commit Mainnet serves (it lists the paths without capital), then a change of a document,
    one of an order's module, a new file; origin/main at the last; the full proof and GitHub replaced by a record."""
    import json
    import subprocess
    deliver = _load("deliver.py")
    repo = tmp_path / "r"
    subprocess.run(["git", "init", "-q", "-b", "main", str(repo)], check=True)
    (repo / "deploy").mkdir()
    (repo / "deploy" / "local-proof-paths.txt").write_bytes((ROOT / "deploy" / "local-proof-paths.txt").read_bytes())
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
    proved = []
    monkeypatch.setattr(deliver, "prove", lambda sha, log, save: proved.append(sha))
    monkeypatch.setattr(deliver, "bundle", lambda sha: tmp_path / f"oi-{sha}.bundle")

    def stamp(sha, base=None, files=("tests/t.py",)):
        tree = subprocess.run(["git", "-C", str(repo), "rev-parse", f"{sha}^{{tree}}"], capture_output=True,
                              text=True, check=True).stdout.strip()
        (stamps / tree).write_text(json.dumps({"version": 1, "tree": tree, "base": base or shas[0],
                                               "files": list(files), "whole": [], "journeys": False, "selector": {},
                                               "env": {}}))
        return tree
    return deliver, shas, proved, stamp


def test_a_diff_without_capital_is_recorded_locally_and_dispatches_no_full_proof(tmp_path, monkeypatch):
    import json
    deliver, (served, docs, _, _), proved, stamp = _chain(tmp_path, monkeypatch)
    tree = stamp(docs)
    assert deliver.main(["--sha", docs, "--served-commit", served]) == 0
    assert proved == []
    record = json.loads((tmp_path / "proofs" / f"{docs}.json").read_text())
    assert (record["commit"], record["workflow"], record["tree"]) == (docs, "local", tree)


def test_a_diff_touching_the_capital_dispatches_the_full_proof(tmp_path, monkeypatch):
    deliver, (served, _, orders, _), proved, stamp = _chain(tmp_path, monkeypatch)
    stamp(orders)
    assert deliver.main(["--sha", orders, "--served-commit", served]) == 0
    assert proved == [orders] and not (tmp_path / "proofs" / f"{orders}.json").exists()


def test_a_new_file_not_listed_without_capital_dispatches_the_full_proof(tmp_path, monkeypatch):
    """The reviews of 0951b4c4: a list of the capital missed a new folder; the list without capital never does."""
    deliver, (served, docs, orders, new), proved, stamp = _chain(tmp_path, monkeypatch)
    stamp(new)
    assert deliver.main(["--sha", new, "--served-commit", orders]) == 0 and proved == [new]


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
    assert "no usable local receipt" in capsys.readouterr().out and proved == []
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
    assert deliver.main(["--sha", docs, "--served-commit", served]) == 0 and proved == []
    assert json.loads((tmp_path / "proofs" / f"{docs}.json").read_text())["receipt"]["files"] == 0
    assert deliver.documents_only(["docs/PILOTAGE.md", "README.md", "docs/history/x.jsonl"])
    assert not deliver.documents_only(["docs/strategies/configs/1-long.json"])
    assert not deliver.documents_only(["docs/PILOTAGE.md", "tests/test_x.py"]) and not deliver.documents_only([])


def test_a_commit_not_descending_from_the_served_one_dispatches_the_full_proof(tmp_path, monkeypatch):
    deliver, (served, docs, _, new), proved, stamp = _chain(tmp_path, monkeypatch)
    stamp(docs)
    assert deliver.main(["--sha", docs, "--served-commit", new]) == 0 and proved == [docs]


def test_the_served_commit_unknown_dispatches_the_full_proof(tmp_path, monkeypatch):
    deliver, (_, docs, _, _), proved, stamp = _chain(tmp_path, monkeypatch)
    stamp(docs)
    assert deliver.main(["--sha", docs]) == 0 and proved == [docs]


def test_the_served_commit_is_the_newest_delivery_marked_served(tmp_path, monkeypatch):
    import json
    deliver, (served, docs, _, _), proved, stamp = _chain(tmp_path, monkeypatch)
    logs = tmp_path / "deliveries"
    (logs / "old.json").write_text(json.dumps({"commit": "1" * 40, "served": "2026-12-01T00:00:00Z"}))
    (logs / "new.json").write_text(json.dumps({"commit": served, "served": "2026-12-08T00:00:00Z"}))
    (logs / "unserved.json").write_text(json.dumps({"commit": "2" * 40}))
    assert deliver.served_commit() == served
    stamp(docs)
    assert deliver.main(["--sha", docs]) == 0 and proved == []


def test_without_the_local_receipt_of_the_tree_the_chain_stops_and_says_how(tmp_path, monkeypatch, capsys):
    deliver, (served, docs, _, _), proved, _ = _chain(tmp_path, monkeypatch)
    assert deliver.main(["--sha", docs, "--served-commit", served]) == 1
    out = capsys.readouterr().out
    assert proved == [] and "no usable local receipt" in out and "scripts/local_tests.py" in out
    assert not (tmp_path / "proofs" / f"{docs}.json").exists()
