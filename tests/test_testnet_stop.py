"""THE PUBLIC TESTNET COPY STOPPED AT MAINNET'S OPENING (beta Mainnet mandate, amendment 3.6 point 5): `deploy/testnet-stop.sh`
stops and disables every Testnet unit `deploy/` describes — timers and paths before their services —, keeps the
machine's heartbeat, the alert template, the admin and every Mainnet unit, answers « closed » on Testnet's two names, and
`restore` puts back exactly what was active and enabled. In a sandbox: a fake systemctl that keeps each unit's state, a
fake caddy. Never applied here: `deploy/` is Vincent's."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "deploy" / "testnet-stop.sh"

FAKE_SYSTEMCTL = r'''#!{py}
import json, os, sys
path = os.environ["FAKE_UNITS"]
units = json.load(open(path))
log = open(os.environ["FAKE_LOG"], "a")
log.write("systemctl " + " ".join(sys.argv[1:]) + "\n")
verb, rest = sys.argv[1], sys.argv[2:]
name = rest[-1] if rest else ""
if name == "caddy": sys.exit(0)                     # a reload of Caddy, not a unit of ours
u = units.setdefault(name, {"enabled": "disabled", "active": "inactive"}) if name else None
if verb == "is-active": print(u["active"]); sys.exit(0 if u["active"] == "active" else 3)
if verb == "is-enabled": print(u["enabled"]); sys.exit(0 if u["enabled"] == "enabled" else 1)
if verb == "stop": u["active"] = "inactive"
if verb == "start":
    if u.get("masked"): sys.exit(1)                 # a masked unit refuses any start
    u["active"] = "active"
if verb == "mask": u["masked"] = True
if verb == "unmask": u.pop("masked", None)
if verb == "disable" and not os.environ.get("DISABLE_FAILS"): u["enabled"] = "disabled"
if verb == "stop" and os.environ.get("STAYS_DEACTIVATING"): u["active"] = "deactivating"; json.dump(units, open(path, "w")); sys.exit(0)
if verb == "enable": u["enabled"] = "enabled-runtime" if "--runtime" in rest else "enabled"
json.dump(units, open(path, "w"))
'''
FAKE_CADDY = '#!/bin/sh\necho "caddy $*" >> "$FAKE_LOG"\n[ -z "$CADDY_REFUSES" ] || exit 1\n'


def _sandbox(tmp_path, *, mainnet=True, refuse=False):
    bin_ = tmp_path / "bin"
    bin_.mkdir()
    (bin_ / "systemctl").write_text(FAKE_SYSTEMCTL.replace("{py}", sys.executable))
    (bin_ / "caddy").write_text(FAKE_CADDY)
    for f in bin_.iterdir():
        f.chmod(0o755)
    etc = tmp_path / "caddy"
    (etc / "oi").mkdir(parents=True)
    (etc / "Caddyfile").write_text("import /etc/caddy/oi/*.caddy\n")
    shutil.copy(ROOT / "deploy" / "gate" / "testnet.caddy", etc / "oi" / "testnet.caddy")
    units = {p.name: {"enabled": "enabled", "active": "active" if p.suffix != ".service" or "approval" in p.name
                      or "dashboard" in p.name or "signer" in p.name else "inactive"}
             for p in (ROOT / "deploy").glob("openinterests-*.*") if p.suffix in (".service", ".timer", ".path")}
    units["openinterests-mainnet-dashboard.service"] = {"enabled": "enabled", "active": "active"}
    (tmp_path / "units.json").write_text(json.dumps(units))
    current = tmp_path / "mainnet-current"
    if mainnet:
        current.mkdir()
    env = dict(os.environ, PATH=f"{bin_}:{os.environ['PATH']}", OI_REPO=str(ROOT), OI_CADDY_ETC=str(etc),
               OI_TESTNET_STOP_STATE=str(tmp_path / "state"), OI_MAINNET_CURRENT=str(current),
               FAKE_UNITS=str(tmp_path / "units.json"), FAKE_LOG=str(tmp_path / "log"),
               CADDY_REFUSES="1" if refuse else "")
    return env, etc, tmp_path / "units.json", tmp_path / "log"


def _run(env, verb):
    return subprocess.run(["bash", str(SCRIPT), verb], env=env, capture_output=True, text=True, timeout=60)


def test_stop_stops_every_testnet_unit_timers_first_and_keeps_heartbeat_admin_and_mainnet(tmp_path):
    env, etc, units_f, log = _sandbox(tmp_path)
    before = json.loads(units_f.read_text())
    done = _run(env, "stop")
    assert done.returncode == 0, done.stdout + done.stderr
    after = json.loads(units_f.read_text())
    for name, st in after.items():
        kept = name.startswith(("openinterests-mainnet-", "openinterests-heartbeat.", "openinterests-alert@",
                                "openinterests-admin.", "openinterests-outside-watch."))
        if kept:
            assert st == before[name], name
        else:
            assert st == {"enabled": "disabled", "active": "inactive", "masked": True}, name
    calls = log.read_text().splitlines()
    stops = [c.split()[-1] for c in calls if c.startswith("systemctl stop")]
    first_service = next(i for i, u in enumerate(stops) if u.endswith(".service"))
    assert all(not u.endswith(".service") for u in stops[:first_service]) and stops[0].endswith((".timer", ".path"))
    assert (etc / "oi" / "testnet.caddy").read_text() == (ROOT / "deploy" / "gate" / "testnet-closed.caddy").read_text()
    assert "systemctl reload caddy" in calls and "Testnet stopped" in done.stdout


def test_restore_puts_back_exactly_what_was_active_and_enabled_and_the_site(tmp_path):
    env, etc, units_f, _log = _sandbox(tmp_path)
    before = json.loads(units_f.read_text())
    assert _run(env, "stop").returncode == 0
    done = _run(env, "restore")
    assert done.returncode == 0, done.stdout + done.stderr
    assert json.loads(units_f.read_text()) == before
    assert (etc / "oi" / "testnet.caddy").read_text() == (ROOT / "deploy" / "gate" / "testnet.caddy").read_text()


def test_without_mainnet_applied_nothing_is_stopped(tmp_path):
    env, etc, units_f, _log = _sandbox(tmp_path, mainnet=False)
    before = json.loads(units_f.read_text())
    done = _run(env, "stop")
    assert done.returncode != 0 and "Mainnet's environment is not applied" in done.stdout
    assert json.loads(units_f.read_text()) == before


def test_a_closed_site_caddy_refuses_is_put_back_and_nothing_stopped(tmp_path):
    env, etc, units_f, _log = _sandbox(tmp_path, refuse=True)
    before = json.loads(units_f.read_text())
    done = _run(env, "stop")
    assert done.returncode != 0 and "nothing stopped" in done.stderr
    assert json.loads(units_f.read_text()) == before
    assert (etc / "oi" / "testnet.caddy").read_text() == (ROOT / "deploy" / "gate" / "testnet.caddy").read_text()


def test_plan_reads_only_and_a_second_stop_is_refused(tmp_path):
    env, etc, units_f, log = _sandbox(tmp_path)
    before = json.loads(units_f.read_text())
    done = _run(env, "plan")
    assert done.returncode == 0 and "openinterests-approval.service" in done.stdout
    assert "openinterests-heartbeat" not in done.stdout and "openinterests-admin" not in done.stdout
    #: the watch of Mainnet from outside outlives Testnet's stop: it watches Mainnet, not Testnet
    assert "openinterests-outside-watch" not in done.stdout
    assert json.loads(units_f.read_text()) == before
    assert not log.exists() or "systemctl stop" not in log.read_text()
    assert _run(env, "stop").returncode == 0
    again = _run(env, "stop")
    assert again.returncode != 0 and "already stopped" in again.stdout


def test_the_closed_site_serves_its_two_names_and_nothing_behind_them():
    closed = (ROOT / "deploy" / "gate" / "testnet-closed.caddy").read_text()
    site = (ROOT / "deploy" / "gate" / "testnet.caddy").read_text()
    for host in ("testnet.openinterests.trade {", "sign-testnet.openinterests.trade {"):
        assert host in closed and host in site
    assert "reverse_proxy" not in closed and closed.count("respond \"Testnet is closed.\" 503") == 2


@pytest.mark.parametrize("fault, said", [("DISABLE_FAILS", "would start again"),
                                         ("STAYS_DEACTIVATING", "not confirmed stopped")])
def test_a_unit_left_enabled_or_not_confirmed_stopped_fails_the_check(tmp_path, fault, said):
    """Codex on 0dc87ee5: a `disable` that failed leaves a timer to start again at the next boot; `deactivating` is not
    stopped — the check refuses, never « Testnet stopped »."""
    env, _etc, _units_f, _log = _sandbox(tmp_path)
    env[fault] = "1"
    done = _run(env, "stop")
    assert done.returncode != 0 and said in done.stdout and "Testnet stopped" not in done.stdout


def test_each_unit_is_masked_before_any_stop_so_a_pass_still_running_starts_none(tmp_path):
    """Codex on the second pass: a pass finishing during the stops would start, by its ExecStartPost, a service already
    stopped — every unit is masked until the next boot before the first stop, unmasked by `restore`."""
    env, _etc, units_f, log = _sandbox(tmp_path)
    assert _run(env, "stop").returncode == 0
    calls = log.read_text().splitlines()
    first_stop = next(i for i, c in enumerate(calls) if c.startswith("systemctl stop"))
    masked = {c.split()[-1] for c in calls[:first_stop] if c.startswith("systemctl mask --runtime")}
    stopped = {c.split()[-1] for c in calls if c.startswith("systemctl stop")}
    assert stopped and stopped <= masked
    assert _run(env, "restore").returncode == 0
    assert not any(st.get("masked") for st in json.loads(units_f.read_text()).values())


def test_a_runtime_enablement_is_restored_as_such(tmp_path):
    env, _etc, units_f, _log = _sandbox(tmp_path)
    units = json.loads(units_f.read_text())
    units["openinterests-spot-trades.timer"]["enabled"] = "enabled-runtime"
    units_f.write_text(json.dumps(units))
    assert _run(env, "stop").returncode == 0 and _run(env, "restore").returncode == 0
    assert json.loads(units_f.read_text())["openinterests-spot-trades.timer"]["enabled"] == "enabled-runtime"
