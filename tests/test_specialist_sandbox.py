"""The sandbox of mandate MVP 2 T3 §6: its command, its parent-side
guarantees (capped output, JSON only, destroyed workspace, one run at a
time), and — on the VPS only — the seven-property probe, each attack stopped
with its property and succeeding without it."""
from __future__ import annotations

import importlib.util
import os
import shutil
import sys
import threading
from pathlib import Path

import pytest

from openinterests.specialists import sandbox

WS = Path("/var/lib/oi-sandbox/run-x")


def _reglages(argv):
    return [argv[i + 1] for i, a in enumerate(argv) if a == "-p"]


def test_every_property_is_carried_by_its_settings():
    argv = sandbox.command(WS, "oi-sandbox-t")
    reglages = _reglages(argv)
    for valeurs in sandbox.PROPERTIES.values():
        for v in valeurs:
            assert v in reglages
    assert argv[:2] == ["systemd-run", "--wait"]
    assert argv[-6:] == ["/usr/bin/env", "-i", sandbox.PYTHON, "-I", "-B", str(WS / "main.py")]
    assert not any(r.startswith("ReadWritePaths") for r in reglages)


@pytest.mark.parametrize("nom", sorted(sandbox.PROPERTIES))
def test_dropping_a_property_removes_exactly_its_settings(nom):
    tout = _reglages(sandbox.command(WS, "u"))
    sans = _reglages(sandbox.command(WS, "u", drop=(nom,)))
    retire = [r for r in tout if r not in sans]
    assert sorted(retire) == sorted(sandbox.PROPERTIES[nom])


def test_the_ceilings_are_the_mandates():
    r = sandbox.PROPERTIES["bounded_resources"]
    assert {"MemoryMax=256M", "MemorySwapMax=0", "LimitCPU=30", "RuntimeMaxSec=60"} <= set(r)
    assert sandbox.WALL_S == 60 and sandbox.CPU_S == 30 and sandbox.MEMORY == "256M"


def test_the_environment_is_emptied_unless_the_secret_property_is_dropped():
    assert "-i" in sandbox.command(WS, "u")
    assert "/usr/bin/env" not in sandbox.command(WS, "u", drop=("no_secret",))


def test_without_the_disposable_workspace_the_run_may_write_its_directory():
    reglages = _reglages(sandbox.command(WS, "u", drop=("disposable_workspace",)))
    assert f"ReadWritePaths={WS}" in reglages


def test_the_summary_of_systemd_run_is_parsed_apart_from_the_runs_stderr():
    bilan, reste = sandbox._bilan(
        "Traceback: boom\nRunning as unit: oi-sandbox-1.service\n"
        "Finished with result: oom-kill\nCPU time consumed: 1min 2.5s\n")
    assert bilan["Finished with result"] == "oom-kill"
    assert sandbox._secondes(bilan["CPU time consumed"]) == pytest.approx(62.5)
    assert sandbox._secondes("89ms") == pytest.approx(0.089)
    assert reste == "Traceback: boom"


@pytest.fixture
def local(monkeypatch, tmp_path):
    """The parent's logic with the unit replaced by a plain interpreter."""
    def commande(ws, unit, entry="main.py", *, drop=()):
        return [sys.executable, "-I", "-B", str(ws / entry)]
    monkeypatch.setattr(sandbox, "command", commande)
    return tmp_path / "root"


def _prog(corps):
    return {"main.py": "import json, sys, time\n" + corps}


def test_a_run_returns_the_json_it_printed_and_its_workspace_is_destroyed(local):
    r = sandbox.run(_prog("print(json.dumps({'n': 3}))\n"), root=local)
    assert r.ok and r.output == {"n": 3}
    assert not list(local.glob("run-*"))


def test_a_run_without_json_is_a_refusal(local):
    r = sandbox.run(_prog("print('hello')\n"), root=local)
    assert not r.ok and r.reason == "the run printed no JSON result"


def test_a_failing_run_is_a_refusal_with_its_stderr(local):
    r = sandbox.run(_prog("raise SystemExit('bad input')\n"), root=local)
    assert not r.ok and "bad input" in r.reason


def test_an_output_beyond_the_cap_is_refused_and_the_run_stopped(local):
    r = sandbox.run(_prog("sys.stdout.write('x' * 5000)\nsys.stdout.flush()\ntime.sleep(30)\n"),
                    root=local, output_bytes=1000)
    assert not r.ok and r.reason == "output larger than 1000 bytes"
    assert r.wall_s < 20
    assert not list(local.glob("run-*"))


def test_a_chatty_stderr_does_not_block_the_parent(local):
    r = sandbox.run(_prog("sys.stderr.write('e' * 500000)\nprint(json.dumps(1))\n"), root=local)
    assert r.ok and r.output == 1


def test_two_sessions_asked_together_queue_on_the_lock(local):
    resultats = [None, None]

    def session(i):
        resultats[i] = sandbox.run(_prog("time.sleep(1.5)\nprint(json.dumps(0))\n"), root=local)
    ths = [threading.Thread(target=session, args=(i,)) for i in range(2)]
    for t in ths:
        t.start()
    for t in ths:
        t.join()
    attentes = sorted(r.waited_s for r in resultats)
    assert attentes[0] < 0.5 and attentes[1] >= 1.3


def test_a_sandbox_busy_beyond_the_queue_refuses_the_second_session(local):
    local.mkdir()
    import fcntl
    with open(local / sandbox.LOCK.name, "a") as verrou:
        fcntl.flock(verrou, fcntl.LOCK_EX)
        r = sandbox.run(_prog("print(json.dumps(0))\n"), root=local, queue_s=0.5)
    assert not r.ok and r.reason == "the sandbox stayed busy too long"


def _sur_le_vps():
    return (hasattr(os, "geteuid") and os.geteuid() == 0 and shutil.which("systemd-run")
            and Path("/etc/openinterests").is_dir())


@pytest.mark.skipif(not _sur_le_vps(), reason="the confinement is measured on the VPS, as root")
def test_on_the_vps_each_attack_is_stopped_with_its_property_and_succeeds_without_it():
    chemin = Path(__file__).resolve().parents[1] / "scripts" / "machine" / "sandbox_probe.py"
    spec = importlib.util.spec_from_file_location("sandbox_probe", chemin)
    sonde = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sonde)
    try:
        for nom, (propriete, fichiers, arretee) in sonde.ATTAQUES.items():
            assert arretee(sonde.lance(fichiers)), nom
            assert not arretee(sonde.lance(fichiers, (propriete,))), nom
        assert sonde.persistance()[0]
        assert not sonde.persistance(("disposable_workspace",))[0]
    finally:
        shutil.rmtree(sonde.ROOT, ignore_errors=True)
