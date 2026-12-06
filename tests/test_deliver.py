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
