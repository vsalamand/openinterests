"""TESTNET'S PRODUCT STOPPED, NOW THAT MAINNET SERVES FROM ITS OWN MACHINE: `deploy/testnet-stop.sh` refuses unless
Mainnet's app answers 200 with its marker from where it runs, stops and disables every Testnet unit `deploy/` describes
or the machine has installed — timers and paths before their services —, keeps the machine's heartbeat, the alert
template, the admin, the watch of Mainnet from outside and every Mainnet unit, answers « closed » on Testnet's two names,
and `restore` puts back exactly what was active and enabled. In a sandbox: a fake systemctl that keeps each unit's
state, a fake caddy, a fake curl. Never applied here."""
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
    if u.get("masked") or name in os.environ.get("START_FAILS", "").split(): sys.exit(1)  # masked, or refused
    u["active"] = "active"
if verb == "reset-failed" and u["active"] == "failed": u["active"] = "inactive"
if verb == "mask": u["masked"] = True
if verb == "unmask": u.pop("masked", None)
if verb == "disable" and not os.environ.get("DISABLE_FAILS"): u["enabled"] = "disabled"
if verb == "stop" and os.environ.get("STAYS_DEACTIVATING"): u["active"] = "deactivating"; json.dump(units, open(path, "w")); sys.exit(0)
if verb == "enable": u["enabled"] = "enabled-runtime" if "--runtime" in rest else "enabled"
json.dump(units, open(path, "w"))
'''
FAKE_CADDY = '#!/bin/sh\necho "caddy $*" >> "$FAKE_LOG"\n[ -z "$CADDY_REFUSES" ] || exit 1\n'
#: MAINNET'S APP AS A VISITOR SEES IT: `curl -sSL -w '\n%{http_code}' <url>`, its body then its status
FAKE_CURL = r'''#!/bin/sh
echo "curl $*" >> "$FAKE_LOG"
case "$FAKE_MAINNET" in
  served) printf '<html><head><title>Open Interests</title></head></html>\n200' ;;
  blank) printf '<html><head><title>Welcome to nginx</title></head></html>\n200' ;;
  down) printf 'Bad Gateway\n502' ;;
  *) echo "curl: (6) Could not resolve host" >&2; exit 6 ;;
esac
'''


def _sandbox(tmp_path, *, mainnet="served", refuse=False):
    bin_ = tmp_path / "bin"
    bin_.mkdir()
    (bin_ / "systemctl").write_text(FAKE_SYSTEMCTL.replace("{py}", sys.executable))
    (bin_ / "caddy").write_text(FAKE_CADDY)
    (bin_ / "curl").write_text(FAKE_CURL)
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
    (tmp_path / "systemd").mkdir()
    env = dict(os.environ, PATH=f"{bin_}:{os.environ['PATH']}", OI_REPO=str(ROOT), OI_CADDY_ETC=str(etc),
               OI_TESTNET_STOP_STATE=str(tmp_path / "state"), OI_UNIT_DIR=str(tmp_path / "systemd"),
               FAKE_UNITS=str(tmp_path / "units.json"), FAKE_LOG=str(tmp_path / "log"), FAKE_MAINNET=mainnet,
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
                                "openinterests-admin.", "openinterests-outside-watch.", "openinterests-positions.",
                                "openinterests-disk-watch."))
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


@pytest.mark.parametrize("mainnet", ["unreachable", "down", "blank"])
def test_without_mainnet_served_from_its_own_machine_nothing_is_stopped(tmp_path, mainnet):
    """The precondition of the two-machine layout: Mainnet's app answers 200 with its page's marker from where the
    script runs — unreachable, a 502 or another page (a parked domain, a default site) stops nothing."""
    env, etc, units_f, log = _sandbox(tmp_path, mainnet=mainnet)
    before = json.loads(units_f.read_text())
    done = _run(env, "stop")
    assert done.returncode != 0 and "Mainnet is not served from its own machine" in done.stdout
    assert "https://app.openinterests.trade/" in done.stdout
    assert json.loads(units_f.read_text()) == before
    assert "systemctl" not in log.read_text()
    assert (etc / "oi" / "testnet.caddy").read_text() == (ROOT / "deploy" / "gate" / "testnet.caddy").read_text()
    plan = _run(env, "plan")
    assert plan.returncode != 0 and "Mainnet is not served from its own machine" in plan.stdout


def test_mainnet_served_is_read_at_its_app_address_and_lets_the_stop_go(tmp_path):
    env, _etc, _units_f, log = _sandbox(tmp_path)
    done = _run(env, "plan")
    assert done.returncode == 0 and "every precondition holds" in done.stdout
    assert "curl -sSL --max-time 20 -w" in log.read_text() and "https://app.openinterests.trade/" in log.read_text()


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
    stops, keeps = done.stdout.split("would keep:", 1)
    assert "openinterests-heartbeat" not in stops and "openinterests-admin" not in stops
    #: the units added since the script was written stop with the others
    for unit in ("openinterests-hl-flow.service", "openinterests-spotting.timer", "openinterests-spotting.service",
                 "openinterests-night.timer", "openinterests-night.service", "openinterests-markets-ws.service"):
        assert f"  {unit}\n" in stops, unit
    #: the watch of Mainnet from outside outlives Testnet's stop: it watches Mainnet, not Testnet; the plan names it kept
    assert "openinterests-outside-watch" not in stops
    for unit in ("openinterests-outside-watch.timer", "openinterests-heartbeat.timer", "openinterests-alert@.service",
                 "openinterests-disk-watch.timer"):        # this machine's own disk (incident of 2026-12-21)
        assert f"  {unit}\n" in keeps, unit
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


def test_a_unit_installed_but_gone_from_deploy_stops_too_and_a_mainnet_one_never(tmp_path):
    """The machine's own units count, not only `deploy/`'s: a unit retired from the repository but still installed
    would keep reading Hyperliquid for nobody. A Mainnet unit left installed on this machine is never named."""
    env, _etc, units_f, _log = _sandbox(tmp_path)
    for name in ("openinterests-retired.timer", "openinterests-retired.service", "openinterests-mainnet-old.service"):
        (tmp_path / "systemd" / name).write_text("[Unit]\n")
    units = json.loads(units_f.read_text())
    units["openinterests-retired.timer"] = {"enabled": "enabled", "active": "active"}
    units["openinterests-mainnet-old.service"] = {"enabled": "enabled", "active": "active"}
    units_f.write_text(json.dumps(units))
    plan = _run(env, "plan").stdout.split("would keep:", 1)[0]
    assert "  openinterests-retired.timer\n" in plan and plan.count("openinterests-retired.timer") == 1
    assert "openinterests-mainnet-old" not in plan
    assert _run(env, "stop").returncode == 0
    after = json.loads(units_f.read_text())
    assert after["openinterests-retired.timer"]["active"] == "inactive"
    assert after["openinterests-mainnet-old.service"] == {"enabled": "enabled", "active": "active"}


def test_a_failed_unit_is_reset_so_the_heartbeat_stays_green(tmp_path):
    env, _etc, _units_f, log = _sandbox(tmp_path)
    assert _run(env, "stop").returncode == 0
    calls = log.read_text().splitlines()
    stopped = {c.split()[-1] for c in calls if c.startswith("systemctl stop")}
    assert stopped == {c.split()[-1] for c in calls if c.startswith("systemctl reset-failed")}


def test_the_check_fails_when_the_watch_of_mainnet_is_not_running(tmp_path):
    env, _etc, units_f, _log = _sandbox(tmp_path)
    units = json.loads(units_f.read_text())
    units["openinterests-outside-watch.timer"]["active"] = "inactive"
    units_f.write_text(json.dumps(units))
    done = _run(env, "stop")
    assert done.returncode != 0 and "the watch of Mainnet is not running" in done.stdout


def test_a_unit_that_does_not_come_back_never_stops_restore_partway(tmp_path):
    """Adversarial review of 7155fc70, F2: one refused start went through `set -e` and left every later unit stopped.
    Every unit is tried, the site put back, the state set aside so that `stop` works again, the units named, exit 1."""
    env, etc, units_f, _log = _sandbox(tmp_path)
    before = json.loads(units_f.read_text())
    assert _run(env, "stop").returncode == 0
    env["START_FAILS"] = "openinterests-approval.service"
    done = _run(env, "restore")
    assert done.returncode != 0 and "openinterests-approval.service(start)" in done.stderr
    after = json.loads(units_f.read_text())
    assert after.pop("openinterests-approval.service")["active"] == "inactive"
    before.pop("openinterests-approval.service")
    assert after == before
    assert (etc / "oi" / "testnet.caddy").read_text() == (ROOT / "deploy" / "gate" / "testnet.caddy").read_text()
    assert not (tmp_path / "state" / "before").exists()
    env.pop("START_FAILS")
    assert _run(env, "stop").returncode == 0


def test_a_failure_before_the_stop_is_said_again_by_restore(tmp_path):
    """F3: `stop` resets a failed unit for the heartbeat; the failure it erased is said by `stop` and by `restore`,
    which exits 1 — never silent across the cycle."""
    env, _etc, units_f, _log = _sandbox(tmp_path)
    units = json.loads(units_f.read_text())
    units["openinterests-night.service"]["active"] = "failed"
    units_f.write_text(json.dumps(units))
    done = _run(env, "stop")
    assert done.returncode == 0 and "failed before the stop" in done.stdout and "openinterests-night.service" in done.stdout
    assert json.loads(units_f.read_text())["openinterests-night.service"]["active"] == "inactive"
    back = _run(env, "restore")
    assert back.returncode != 0 and "failed before the stop" in back.stderr
    assert "openinterests-night.service" in back.stderr


def test_the_check_reads_the_closed_site_as_served_not_the_repository_copy(tmp_path):
    """F4: a comment changed in `testnet-closed.caddy` after the stop never fails the check of a stop in place."""
    env, etc, _units_f, _log = _sandbox(tmp_path)
    repo = tmp_path / "repo"
    (repo / "deploy" / "gate").mkdir(parents=True)
    for f in (ROOT / "deploy").glob("openinterests-*.*"):
        shutil.copy(f, repo / "deploy" / f.name)
    closed = repo / "deploy" / "gate" / "testnet-closed.caddy"
    shutil.copy(ROOT / "deploy" / "gate" / "testnet-closed.caddy", closed)
    env["OI_REPO"] = str(repo)
    assert _run(env, "stop").returncode == 0
    closed.write_text("# a new comment\n" + closed.read_text())
    assert _run(env, "check").returncode == 0
    (etc / "oi" / "testnet.caddy").write_text("testnet.openinterests.trade {\n\treverse_proxy 127.0.0.1:8787\n}\n")
    done = _run(env, "check")
    assert done.returncode != 0 and "the site is not the closed one" in done.stdout


def test_site_serves_the_repository_s_closed_site_on_a_machine_already_stopped_and_starts_nothing(tmp_path):
    """BOTH REVIEWS OF #1808: the OI levels' public path came after the stop; `stop` refused it, `restore` would have
    started Testnet's product. `site` installs it, validated, keeps it for `check`; refused by Caddy, the served one
    stays; never on a machine not stopped."""
    env, etc, units_f, _log = _sandbox(tmp_path)
    repo = tmp_path / "repo"
    (repo / "deploy" / "gate").mkdir(parents=True)
    for f in (ROOT / "deploy").glob("openinterests-*.*"):
        shutil.copy(f, repo / "deploy" / f.name)
    closed = repo / "deploy" / "gate" / "testnet-closed.caddy"
    closed.write_text("testnet.openinterests.trade {\n\trespond \"Testnet is closed.\" 503\n}\n")
    env["OI_REPO"] = str(repo)
    done = _run(env, "site")
    assert done.returncode != 0 and "not stopped" in done.stderr
    assert _run(env, "stop").returncode == 0
    old = (etc / "oi" / "testnet.caddy").read_text()
    shutil.copy(ROOT / "deploy" / "gate" / "testnet-closed.caddy", closed)
    after_stop = json.loads(units_f.read_text())
    done = _run(dict(env, CADDY_REFUSES="1"), "site")
    assert done.returncode != 0 and "put back" in done.stderr and (etc / "oi" / "testnet.caddy").read_text() == old
    done = _run(env, "site")
    assert done.returncode == 0, done.stderr
    assert (etc / "oi" / "testnet.caddy").read_text() == closed.read_text() and "/public/oi-levels/" in closed.read_text()
    assert json.loads(units_f.read_text()) == after_stop and _run(env, "check").returncode == 0


# -- scripts/deploy_testnet.sh while Testnet is stopped -----------------------------------------------------------------

FAKE_SSH = r'''#!/bin/sh
for cmd; do :; done
printf '%s\n' "$cmd" >> "$FAKE_LOG"
case "$cmd" in
  *"rev-parse HEAD"*) echo "$FAKE_SERVED" ;;
  *openinterests-testnet-stop*) [ "$FAKE_STATE" = fail ] && exit 255; echo "$FAKE_STATE" ;;
  *"outside_watch.py --dry-run"*) exit "$FAKE_WATCH" ;;
  *systemctl*) exit 1 ;;
esac
exit 0
'''


def _deploy(tmp_path, state, watch=0):
    """A clone whose main has two commits; the VPS (a fake ssh) serves the first, the deploy asks for the second."""
    git_env = dict(os.environ, GIT_CONFIG_GLOBAL=str(tmp_path / "gitconfig"), GIT_CONFIG_NOSYSTEM="1",
                   GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t")
    (tmp_path / "gitconfig").write_text("")
    work, origin = tmp_path / "work", tmp_path / "origin.git"
    git = lambda *a, cwd=work: subprocess.run(["git", *a], cwd=cwd, env=git_env, check=True, capture_output=True,
                                              text=True).stdout.strip()
    subprocess.run(["git", "init", "-q", "--bare", str(origin)], env=git_env, check=True)
    work.mkdir()
    git("init", "-q", "-b", "main")
    shas = []
    for n in ("a", "b"):
        (work / n).write_text(n)
        git("add", n)
        git("commit", "-q", "-m", n)
        shas.append(git("rev-parse", "HEAD"))
    git("remote", "add", "origin", str(origin))
    git("push", "-q", "origin", "main")
    bin_ = tmp_path / "bin"
    bin_.mkdir()
    (bin_ / "ssh").write_text(FAKE_SSH)
    (bin_ / "scp").write_text("#!/bin/sh\nexit 0\n")
    for f in bin_.iterdir():
        f.chmod(0o755)
    env = dict(git_env, PATH=f"{bin_}:{os.environ['PATH']}", OI_VPS="root@testnet", FAKE_LOG=str(tmp_path / "ssh.log"),
               FAKE_SERVED=shas[0], FAKE_STATE=state, FAKE_WATCH=str(watch))
    done = subprocess.run(["bash", str(ROOT / "scripts" / "deploy_testnet.sh"), shas[1]], cwd=work, env=env,
                          capture_output=True, text=True, timeout=60)
    log = (tmp_path / "ssh.log").read_text() if (tmp_path / "ssh.log").exists() else ""
    return done, log, shas


def test_a_deploy_refuses_when_the_stop_state_cannot_be_read(tmp_path):
    """F1: ssh failing on the stop state is never « running »: the deploy refuses before anything changes."""
    done, log, _ = _deploy(tmp_path, "fail")
    assert done.returncode == 1 and "could not be read" in done.stdout
    assert "merge --ff-only" not in log and "systemctl" not in log


def test_a_deploy_while_stopped_fast_forwards_runs_the_watch_and_starts_nothing(tmp_path):
    done, log, _ = _deploy(tmp_path, "stopped")
    assert done.returncode == 0, done.stdout + done.stderr
    assert "merge --ff-only" in log and "outside_watch.py --dry-run" in log
    assert "systemctl" not in log and "reset" not in log and "the outside watch ran on" in done.stdout


def test_a_deploy_while_stopped_rolls_back_when_the_watch_fails_on_the_new_code(tmp_path):
    """F4: the outside watch is the one thing Testnet runs from its checkout: failing on the new code, the checkout goes
    back to the commit it served and the deploy fails."""
    done, log, shas = _deploy(tmp_path, "stopped", watch=1)
    assert done.returncode == 1 and "the outside watch fails" in done.stdout and f"rolled back to {shas[0]}" in done.stdout
    assert f"reset -q --keep {shas[0]}" in log and "systemctl" not in log


def test_a_deploy_while_running_goes_on_to_the_units(tmp_path):
    done, log, _ = _deploy(tmp_path, "running")
    assert "merge --ff-only" in log and "systemctl" in log and "outside_watch.py" not in log
