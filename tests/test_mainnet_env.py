"""THE MAINNET ENVIRONMENT BESIDE TESTNET, WITHOUT TRADING (beta Mainnet mandate §9.2, §11.6): its units are Testnet's
rendered for Mainnet — its own user, root, settings, ports and frozen code, Testnet's paths out of reach —, its settings
pass the code's own checks with no trading, its Caddy site matches them, nothing writes the trading switch, and
`deploy/mainnet-env.sh` builds, installs, checks and removes it — in a sandbox (fake systemctl, curl, caddy, git…)."""
from __future__ import annotations

import importlib.util
import json
import os
import pwd
import re
import stat
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
DEPLOY = ROOT / "deploy"
MAINNET = DEPLOY / "mainnet"
SHA = "a" * 40
#: THE UNITS MAINNET RENDERS: 23 SINCE SPOTTING'S SERVICE AND TIMER (epic-spotting-notifications, S1), 25 WITH ITS DAY
#: COUNTERS' (S3), 22 SINCE THE BREAK / BOUNCE ENGINE LEFT (Vincent, 2026-12-18), 24 WITH THE PRE-ORDER REVIEW'S
#: NIGHT (AD-81), 25 WITH HYPERLIQUID'S OWN FLOW COLLECTOR (AD-117, on Mainnet since 2026-12-21), 27 WITH THE DISK'S
#: WATCH (incident of 2026-12-21), 29 WITH THE OI LEVELS' PULL AND ITS TIMER (study 102-oi-levels, slice 1), 31 WITH
#: THE SCAN BEHIND THE HOME'S « TRENDING » (framing 109-spotting), 32 WITH THE STOP WATCH (framing 111-raise-stop)
UNITS = 32
APP, SIGNER = "https://app.openinterests.trade", "https://sign.openinterests.trade"
#: THE LANDING (mandate, amendment 3.7): the bare domain, static; the app on `app.`, never behind a password
HOME = "https://openinterests.trade"
LANDING = ROOT / "web" / "landing"
TESTNET_TOKEN, MAINNET_TOKEN = "111:testnet-token-never-printed", "222:mainnet-token-never-printed"
PASSWORD = "Gate0pass0word0Test1"
HERE_IP = "203.0.113.7"


def _module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


U = _module(MAINNET / "units.py", "mainnet_units")
C = _module(ROOT / "scripts" / "machine" / "mainnet_settings_check.py", "mainnet_settings_check")


def _rendered():
    return U.units(DEPLOY)


# -- the units ------------------------------------------------------------------------------------------------------------

def test_every_testnet_unit_is_rendered_or_left_out_with_its_reason():
    got = U.classify(DEPLOY)
    assert set(got) == {p.name for p in DEPLOY.glob("openinterests-*.*")}
    assert all(U.LEFT_OUT[f] for f, rendered in got.items() if not rendered)
    for never in ("momentum-trader", "momentum-follow", "momentum-watch"):
        assert not any(rendered for f, rendered in got.items() if never in f)
    #: THE SPECIALISTS' ADMIN NEVER, NOR THE HYPOTHESES' SINCE 2026-12-18 (its own test below)
    assert got["openinterests-admin.service"] is False


def test_the_rendered_units_name_no_testnet_path_network_or_unit():
    for name, text in _rendered().items():
        code = "\n".join(x for x in text.splitlines() if not x.startswith(("#", "InaccessiblePaths=")))
        for testnet in U.TESTNET_PATHS:
            assert not re.search(rf"{re.escape(testnet)}(?![\w-])", code), (name, testnet)
        assert "OI_NETWORK=testnet" not in code and "OI_TRADING" not in code, name
        assert not re.search(r"openinterests-(?!mainnet)[a-z]", code.replace("/srv/openinterests-mainnet", "")
                             .replace("/var/lib/openinterests-mainnet", "").replace("/etc/openinterests-mainnet", "")), name


def test_each_service_runs_as_its_user_in_its_slice_on_mainnet_with_testnet_out_of_reach():
    for name, text in _rendered().items():
        if not name.endswith(".service") or name in ("openinterests-mainnet-alert@.service",
                                                      "openinterests-mainnet-disk-watch.service",
                                                      "openinterests-mainnet-heartbeat.service",
                                                      "openinterests-mainnet-ssh-keys.service",
                                                      "openinterests-mainnet-spotting.service",
                                                      "openinterests-mainnet-spotting-counters.service",
                                                      "openinterests-mainnet-night.service",
                                                      "openinterests-mainnet-hl-flow.service",
                                                      "openinterests-mainnet-oi-levels-pull.service",
                                                      "openinterests-mainnet-spotting-scan.service",
                                                      "openinterests-mainnet-stop-watch.service"):
            continue                    # the alert, the heartbeat, the keys, spotting, its scan and the stop watch, the
            #                             night, the flow, the OI levels' pull: own sandboxes
        service = text.split("[Service]\n", 1)[1]
        for line in ("User=oi-mainnet", "Slice=openinterests-mainnet.slice", "ProtectSystem=strict",
                     "ReadWritePaths=/var/lib/openinterests-mainnet",
                     "InaccessiblePaths=-/var/lib/openinterests -/etc/openinterests -/root/openinterests "
                     "-/run/openinterests-momentum"):
            assert line in service.splitlines(), (name, line)
        testnet = (DEPLOY / name.replace("openinterests-mainnet-", "openinterests-")).read_text()
        #: MAINNET'S ALERT SAYS ITS NETWORK, TESTNET'S READS IT FROM ITS TRADER'S UNIT (`momentum_unit_alert`)
        assert ("OI_NETWORK=" in text) == ("OI_NETWORK=" in testnet or name == "openinterests-mainnet-alert@.service")
        assert re.findall(r"^Environment=OI_NETWORK=(\S+)$", text, re.M) in ([], ["mainnet"]), name


def test_ports_plus_1000_the_signer_waits_for_trading_and_the_facts_pass_moves_to_50():
    r = _rendered()
    assert "--port 9787 --api 9789 --strategies 9790" in r["openinterests-mainnet-dashboard.service"]
    assert "Environment=OI_WEB_PORT=9789" in r["openinterests-mainnet-approval.service"]
    assert "--port 9790" in r["openinterests-mainnet-strategy-editor.service"]
    signer = r["openinterests-mainnet-signer.service"]
    assert "--port 9791" in signer and "ConditionPathExists=/etc/openinterests-mainnet/trading.env" in signer
    assert "EnvironmentFile=-/etc/openinterests-mainnet/trading.env" in signer
    assert "OnCalendar=*-*-* *:50:00 UTC" in r["openinterests-mainnet-markets-facts.timer"]
    #: NO BUILDER « SCAN NOW » ON MAINNET (framing 91, lot 4): the Builder is out of the interface
    assert not [n for n in r if "strategies-scan" in n]
    for u in ("approval", "strategy-editor", "dashboard", "signer"):
        assert "EnvironmentFile=/etc/openinterests-mainnet/mainnet.env" in r[f"openinterests-mainnet-{u}.service"]


# -- the Break / Bounce engine, off on Mainnet (Vincent, 2026-12-18: « Ok go » to stopping it, « il calcule pour
# -- personne »; the deterministic systems' ideas on standby since 2026-12-11) ------------------------------------------

ENGINE = {"pass": "openinterests-mainnet-hypotheses.service", "timer": "openinterests-mainnet-hypotheses.timer",
          "admin": "openinterests-mainnet-hypotheses-admin.service"}
MAINNET_ROOT = "/var/lib/openinterests-mainnet/momentum-breakout"


def _started():
    return (DEPLOY / "mainnet-env.sh").read_text().split("STARTED=(", 1)[1].split(")", 1)[0].split()


def _retired():
    return (DEPLOY / "mainnet-env.sh").read_text().split("RETIRED=(", 1)[1].split(")", 1)[0].split()


def _collectors():
    return (DEPLOY / "mainnet-env.sh").read_text().split("COLLECTORS=(", 1)[1].split(")", 1)[0].split()


def _local_ports():
    return re.search(r'^LOCAL_PORTS="([^"]+)"', (DEPLOY / "mainnet-env.sh").read_text(), re.M).group(1).split()


def test_the_engine_is_left_out_of_mainnet_never_started_and_its_admin_s_port_no_longer_read():
    """Its three units left out with their reason, none rendered, none started by `apply` or a switch; its Admin, the
    one long service a release older than this script carries, disabled by name (`RETIRED`); its loopback port, 9792,
    no longer among those `check` reads, since nothing listens there."""
    for f in ("openinterests-hypotheses.service", "openinterests-hypotheses.timer",
              "openinterests-hypotheses-admin.service"):
        assert f in U.LEFT_OUT and f not in U.RENDERED, f
    assert not set(ENGINE.values()) & set(_rendered())
    assert not [u for u in _started() if "hypotheses" in u]
    assert _retired() == ["hypotheses-admin.service"]
    assert "9792" not in _local_ports()


def test_spotting_runs_on_mainnet_with_mainnet_s_bot_root_and_network():
    """epic-spotting-notifications, S1: its hourly run by its timer, Mainnet's bot settings (approval.env, read by
    systemd), Mainnet's root and network; its failure alerts through Mainnet's own alert."""
    r = _rendered()
    unit, timer = r["openinterests-mainnet-spotting.service"], r["openinterests-mainnet-spotting.timer"]
    lines = unit.splitlines()
    code = "/srv/openinterests-mainnet/current"
    for line in ("EnvironmentFile=/etc/openinterests-mainnet/approval.env", "Environment=OI_NETWORK=mainnet",
                 f"ExecStart={code}/.venv/bin/python {code}/scripts/machine/spotting.py",
                 "OnFailure=openinterests-mainnet-alert@%n.service"):
        assert line in lines, line
    assert set(re.findall(r"^Environment=.*\bOI_MOMENTUM_DIR=(\S+)", unit, re.M)) == {MAINNET_ROOT}
    assert "OnCalendar=*-*-* *:04:30 UTC" in timer and "Unit=openinterests-mainnet-spotting.service" in timer
    assert "spotting.timer" in _started() and "spotting.service" not in _started()
    #: AS NARROW AS THE ENGINE'S (adversarial review, 2026-12-17): it writes the engine's folder and the spot folder
    #: only, Mainnet's settings and the accounts' registers out of its reach; a stop by systemd is no failure
    assert f"ReadWritePaths={MAINNET_ROOT} /var/lib/openinterests-mainnet/spot" in lines
    hidden = next(x for x in lines if x.startswith("InaccessiblePaths=")).split("=", 1)[1].split()
    for path in ("/etc/openinterests-mainnet", "/var/lib/openinterests-mainnet/approval",
                 "/var/lib/openinterests-mainnet/agents", "/var/lib/openinterests-mainnet/paper"):
        assert f"-{path}" in hidden, path
    assert "SuccessExitStatus=143 SIGTERM" in lines
    #: THE ACCOUNT IT FOLLOWS, TESTNET'S OPERATOR (Vincent, 2026-12-17), GIVEN TO SPOTTING ALONE: no other unit names it
    address = json.loads((ROOT / "deploy" / "session" / "operator.json").read_text())["address"].lower()
    assert f"Environment=OI_SPOTTING_OPERATOR={address}" in lines
    assert sorted(n for n, t in r.items() if "OI_SPOTTING_OPERATOR" in t) == [
        "openinterests-mainnet-spotting-counters.service", "openinterests-mainnet-spotting.service",
        "openinterests-mainnet-stop-watch.service"]


def test_the_night_runs_on_mainnet_at_00_20_writing_the_engine_s_folder_only_with_no_operator_nor_settings():
    """AD-81: once a day by its timer, started with the release; Mainnet's network and root; the engine's folder its
    only writable one, Mainnet's settings and the approval's, agents' and paper's folders out of reach; no settings
    file, no operator; its failure alerts."""
    r = _rendered()
    unit, timer = r["openinterests-mainnet-night.service"], r["openinterests-mainnet-night.timer"]
    lines = unit.splitlines()
    code = "/srv/openinterests-mainnet/current"
    for line in ("Environment=OI_NETWORK=mainnet", f"ExecStart={code}/.venv/bin/python {code}/scripts/machine/night.py",
                 "OnFailure=openinterests-mainnet-alert@%n.service", f"ReadWritePaths={MAINNET_ROOT}"):
        assert line in lines, line
    assert set(re.findall(r"^Environment=.*\bOI_MOMENTUM_DIR=(\S+)", unit, re.M)) == {MAINNET_ROOT}
    hidden = next(x for x in lines if x.startswith("InaccessiblePaths=")).split("=", 1)[1].split()
    for path in ("/etc/openinterests-mainnet", "/var/lib/openinterests-mainnet/approval",
                 "/var/lib/openinterests-mainnet/agents", "/var/lib/openinterests-mainnet/paper"):
        assert f"-{path}" in hidden, path
    assert not [x for x in lines if x.startswith("EnvironmentFile=") or "OI_SPOTTING_OPERATOR" in x]
    assert "OnCalendar=*-*-* 00:20:00 UTC" in timer and "Unit=openinterests-mainnet-night.service" in timer
    assert "night.timer" in _started() and "night.service" not in _started()


def test_the_scan_behind_trending_runs_on_mainnet_after_each_close_with_no_setting_account_nor_bot():
    """Framing 109-spotting: by its timer, started with the release; the engine's folder its only writable one, Mainnet's
    settings and the accounts' registers out of reach; no bot, no operator; bounded in time and memory, behind the rest."""
    r = _rendered()
    unit, timer = r["openinterests-mainnet-spotting-scan.service"], r["openinterests-mainnet-spotting-scan.timer"]
    lines = unit.splitlines()
    code = "/srv/openinterests-mainnet/current"
    for line in ("Environment=OI_NETWORK=mainnet", "User=oi-mainnet", f"ReadWritePaths={MAINNET_ROOT}",
                 f"ExecStart={code}/.venv/bin/python {code}/scripts/machine/spotting_scan.py", "Type=oneshot",
                 "OnFailure=openinterests-mainnet-alert@%n.service", "SuccessExitStatus=143 SIGTERM",
                 "TimeoutStartSec=1500", "MemoryMax=300M", "Nice=10"):
        assert line in lines, line
    assert set(re.findall(r"^Environment=.*\bOI_MOMENTUM_DIR=(\S+)", unit, re.M)) == {MAINNET_ROOT}
    hidden = next(x for x in lines if x.startswith("InaccessiblePaths=")).split("=", 1)[1].split()
    for path in ("/etc/openinterests-mainnet", "/var/lib/openinterests-mainnet/approval",
                 "/var/lib/openinterests-mainnet/agents", "/var/lib/openinterests-mainnet/paper", *U.TESTNET_PATHS):
        assert f"-{path}" in hidden, path
    assert not [x for x in lines if x.startswith("EnvironmentFile=") or "OI_SPOTTING_OPERATOR" in x]
    assert "OnCalendar=*-*-* *:05:00 UTC" in timer and "Unit=openinterests-mainnet-spotting-scan.service" in timer
    assert "spotting-scan.timer" in _started() and "spotting-scan.service" not in _started()


def test_hyperliquid_s_flow_collector_runs_on_mainnet_writing_the_engine_s_folder_only_never_checked():
    """AD-117 on Mainnet (Vincent, 2026-12-21: everything the product needs on Mainnet): the collector with Mainnet's
    network, code and root, the engine's folder its only writable one, Mainnet's settings and the accounts' folders out
    of reach, its failure alerted; started with the release among the COLLECTORS, never among the units `check` reads
    (STARTED), so that no state of it ever stops a switch nor ends a swap with trading closed."""
    r = _rendered()
    unit = r["openinterests-mainnet-hl-flow.service"]
    lines = unit.splitlines()
    code = "/srv/openinterests-mainnet/current"
    for line in ("Environment=OI_NETWORK=mainnet", f"ExecStart={code}/.venv/bin/python {code}/scripts/machine/hl_flow.py "
                 "collect", "OnFailure=openinterests-mainnet-alert@%n.service", f"ReadWritePaths={MAINNET_ROOT}",
                 "User=oi-mainnet", "Restart=always"):
        assert line in lines, line
    assert set(re.findall(r"^Environment=.*\bOI_MOMENTUM_DIR=(\S+)", unit, re.M)) == {MAINNET_ROOT}
    hidden = next(x for x in lines if x.startswith("InaccessiblePaths=")).split("=", 1)[1].split()
    for path in ("/etc/openinterests-mainnet", "/var/lib/openinterests-mainnet/approval",
                 "/var/lib/openinterests-mainnet/agents", "/var/lib/openinterests-mainnet/paper", *U.TESTNET_PATHS):
        assert f"-{path}" in hidden, path
    assert not [x for x in lines if x.startswith("EnvironmentFile=")]
    assert "openinterests-hl-flow.service" in U.RENDERED and "openinterests-hl-flow.service" not in U.LEFT_OUT
    assert _collectors() == ["hl-flow.service", "stop-watch.service"] and not set(_collectors()) & set(_started())


def test_the_stop_watch_runs_on_mainnet_in_spotting_s_sandbox_a_long_service_never_checked():
    """Framing 111-raise-stop: Mainnet's bot, network, code and root, the account followed, spotting's narrow sandbox, its
    failure alerted; among the COLLECTORS, never the units `check` requires: its failure never blocks a swap."""
    unit = _rendered()["openinterests-mainnet-stop-watch.service"]
    lines = unit.splitlines()
    code = "/srv/openinterests-mainnet/current"
    for line in ("EnvironmentFile=/etc/openinterests-mainnet/approval.env", "Environment=OI_NETWORK=mainnet",
                 f"ExecStart={code}/.venv/bin/python {code}/scripts/machine/stop_watch.py", "User=oi-mainnet",
                 "OnFailure=openinterests-mainnet-alert@%n.service", "Restart=always", "MemoryMax=120M",
                 f"ReadWritePaths={MAINNET_ROOT} /var/lib/openinterests-mainnet/spot"):
        assert line in lines, line
    hidden = next(x for x in lines if x.startswith("InaccessiblePaths=")).split("=", 1)[1].split()
    for path in ("/etc/openinterests-mainnet", "/var/lib/openinterests-mainnet/approval",
                 "/var/lib/openinterests-mainnet/agents", "/var/lib/openinterests-mainnet/paper"):
        assert f"-{path}" in hidden, path
    assert "stop-watch.service" in _collectors() and "stop-watch.service" not in _started()


def test_spotting_s_day_counters_run_on_mainnet_as_narrow_as_spotting():
    """S3 (« Quiet at the limits »): every five minutes by its timer, started with the release; the same bot, root,
    network, account followed and sandbox as spotting's hourly run; its failure alerts."""
    r = _rendered()
    unit, timer = r["openinterests-mainnet-spotting-counters.service"], r["openinterests-mainnet-spotting-counters.timer"]
    lines = unit.splitlines()
    code = "/srv/openinterests-mainnet/current"
    for line in ("EnvironmentFile=/etc/openinterests-mainnet/approval.env", "Environment=OI_NETWORK=mainnet",
                 f"ExecStart={code}/.venv/bin/python {code}/scripts/machine/spotting_counters.py",
                 "OnFailure=openinterests-mainnet-alert@%n.service", "SuccessExitStatus=143 SIGTERM",
                 f"ReadWritePaths={MAINNET_ROOT} /var/lib/openinterests-mainnet/spot"):
        assert line in lines, line
    assert set(re.findall(r"^Environment=.*\bOI_MOMENTUM_DIR=(\S+)", unit, re.M)) == {MAINNET_ROOT}
    hidden = next(x for x in lines if x.startswith("InaccessiblePaths=")).split("=", 1)[1].split()
    for path in ("/etc/openinterests-mainnet", "/var/lib/openinterests-mainnet/approval",
                 "/var/lib/openinterests-mainnet/agents", "/var/lib/openinterests-mainnet/paper"):
        assert f"-{path}" in hidden, path
    assert "OnCalendar=*-*-* *:01/5:15 UTC" in timer
    assert "Unit=openinterests-mainnet-spotting-counters.service" in timer
    assert "spotting-counters.timer" in _started() and "spotting-counters.service" not in _started()


SPOTTING_UNITS = [f"openinterests-mainnet-{u}" for u in ("spotting.service", "spotting.timer")]


def _served_without_spotting(box, units=SPOTTING_UNITS) -> dict:
    """Release A served as 534cb6b5 was: rendering no spotting unit, none installed; its units' bytes returned."""
    assert box.run("prepare", SHA).returncode == 0 and box.run("apply", SHA).returncode == 0
    kept = {}
    for n in units:
        kept[n] = (box.path / "srv" / "current" / ".mainnet-units" / n).read_bytes()
        (box.path / "srv" / "current" / ".mainnet-units" / n).unlink()
        (box.path / "systemd" / n).unlink()
        (box.path / "state" / n).write_text("inactive")
    return kept


def test_a_served_release_older_than_spotting_still_reads_as_served(box):
    """Mainnet served 534cb6b5, which renders no spotting unit: the swap to d5039054 was refused at its first step,
    « the served release does not read as served », its check requiring spotting.timer active (2026-12-17). The release
    that brings spotting must be able to replace one without it."""
    kept = _served_without_spotting(box)
    done = box.run("check")
    assert done.returncode == 0, done.stdout + done.stderr
    assert "spotting.timer not carried by the served release" in done.stdout
    #: CARRIED AND INSTALLED AS RENDERED, ITS TIMER IS REQUIRED ACTIVE: stopped or failed, a defect
    for n, b in kept.items():
        (box.path / "srv" / "current" / ".mainnet-units" / n).write_bytes(b)
        (box.path / "systemd" / n).write_bytes(b)
    for st in ("inactive", "failed"):
        (box.path / "state" / SPOTTING_UNITS[1]).write_text(st)
        assert box.run("check").returncode == 1, st
    (box.path / "state" / SPOTTING_UNITS[1]).write_text("active")
    assert box.run("check").returncode == 0


def test_replace_brings_spotting_to_a_release_without_it_and_its_way_back_takes_it_away(box):
    """The swap that was refused, played whole: A without spotting served, `replace` B installs and starts its timer,
    read served; replacing B by A again disables and removes both units, A read served again without them."""
    _served_without_spotting(box)
    assert box.run("check").returncode == 0
    box.log.unlink()
    _record(box.path / "metc", SHA2)
    done = box.run("replace", SHA2)
    assert done.returncode == 0, done.stdout + done.stderr
    assert f"systemctl enable --now {SPOTTING_UNITS[1]}" in box.calls()
    assert set(SPOTTING_UNITS) <= set(box.mainnet_units())
    box.log.unlink()
    _record(box.path / "metc", SHA)
    back = box.run("replace", SHA)
    assert back.returncode == 0, back.stdout + back.stderr
    assert [c for c in box.calls() if c.startswith("systemctl disable") and SPOTTING_UNITS[1] in c], box.calls()
    assert not set(SPOTTING_UNITS) & set(box.mainnet_units())
    assert box.run("check").returncode == 0


DISK_WATCH_UNITS = [f"openinterests-mainnet-{u}" for u in ("disk-watch.service", "disk-watch.timer")]


@pytest.mark.parametrize("name", ["disk-watch", "spotting-scan"])
def test_a_served_release_older_than_the_disk_watch_or_the_scan_is_replaced_and_comes_back_without_it(box, name):
    """Delta review of #1805 (N1): Mainnet serves a release that renders no disk watch. Its check must read it served
    (or the swap that brings the watch is refused at its first step, trading closed and reopened for nothing), and the
    way back to it — a rollback, or `replace`'s own — must never start a unit it does not carry. The scan behind the
    Home's « Trending » the same (framing 109-spotting)."""
    units = [f"openinterests-mainnet-{name}.{x}" for x in ("service", "timer")]
    _served_without_spotting(box, units)
    done = box.run("check")
    assert done.returncode == 0, done.stdout + done.stderr
    assert f"{name}.timer not carried by the served release" in done.stdout
    box.log.unlink()
    _record(box.path / "metc", SHA2)
    done = box.run("replace", SHA2)
    assert done.returncode == 0, done.stdout + done.stderr
    assert f"systemctl enable --now {units[1]}" in box.calls()
    #: THE WAY BACK, A ROLLBACK TO A: the unit disabled and removed, A read served again without it
    box.log.unlink()
    _record(box.path / "metc", SHA)
    back = box.run("replace", SHA)
    assert back.returncode == 0, back.stdout + back.stderr
    assert [c for c in box.calls() if c.startswith("systemctl disable") and units[1] in c], box.calls()
    assert not [c for c in box.calls() if c.startswith("systemctl enable") and name in c], box.calls()
    assert not set(units) & set(box.mainnet_units())
    assert box.run("check").returncode == 0


def test_a_replace_refused_past_its_first_gesture_comes_back_to_a_release_without_the_disk_watch(box):
    """Delta review of #1805 (N1): B fails after the switch began; `replace` switches back to A, which renders no disk
    watch — served again, never an exit 3 with trading closed for a unit A never had."""
    _served_without_spotting(box, DISK_WATCH_UNITS)
    _record(box.path / "metc", SHA2)
    done = box.run("replace", SHA2, FAKE_BROKEN_SHA=SHA2)
    assert done.returncode == 1, done.stdout + done.stderr
    assert "served again" in done.stdout + done.stderr
    assert _current(box) == _rel(box, SHA) and box.run("check").returncode == 0


def test_a_served_release_without_the_engine_reads_as_served_and_is_applied_back_without_it(box):
    """A release that renders no engine (e16b722c, before it; every release since 2026-12-18): read served, its check
    requiring nothing of the engine, any other unit it carries still required; applied again, nothing of the engine
    named."""
    assert box.run("prepare", SHA).returncode == 0
    done = box.run("apply", SHA)
    assert done.returncode == 0, done.stdout + done.stderr
    assert not [c for c in box.calls() if "hypotheses" in c]
    assert not set(ENGINE.values()) & set(os.listdir(box.path / "srv" / "current" / ".mainnet-units"))
    assert box.run("check").returncode == 0
    #: ANY OTHER UNIT IT CARRIES STILL REQUIRED
    (box.path / "state" / "openinterests-mainnet-heartbeat.timer").write_text("inactive")
    assert box.run("check").returncode == 1
    (box.path / "state" / "openinterests-mainnet-heartbeat.timer").write_text("active")
    assert box.run("rollback").returncode == 0
    box.log.unlink()
    done = box.run("apply", SHA)
    assert done.returncode == 0, done.stdout + done.stderr
    assert not [c for c in box.calls() if "hypotheses" in c]


def _served_a_with_the_engine(box, state="active"):
    """Release A served as Mainnet is before 2026-12-18: A renders the engine's three units, installed; its timer and
    its Admin `state` (active as A's own `STARTED` left them, inactive as Vincent's hand stopped them)."""
    _served_a(box)
    for n in ENGINE.values():
        for d in (box.path / "systemd", Path(_rel(box, SHA)) / ".mainnet-units"):
            (d / n).write_text("[Unit]\n# a former release's\n")
    for n in (ENGINE["timer"], ENGINE["admin"]):
        (box.path / "state" / n).write_text(state)
    (box.path / "state" / ENGINE["pass"]).write_text("inactive")


def _engine_started(calls):
    return [c for c in calls if c.startswith(("systemctl enable", "systemctl start", "systemctl restart"))
            and "hypotheses" in c]


@pytest.mark.parametrize("state", ["active", "inactive"])
def test_a_served_release_that_still_carries_the_engine_reads_as_served_its_units_running_or_stopped(box, state):
    """The release Mainnet serves on 2026-12-18 carries the engine, its units stopped by hand: the swap's first step,
    `check` on it, never requires them — or the release that takes them away could never replace it."""
    _served_a_with_the_engine(box, state)
    done = box.run("check")
    assert done.returncode == 0, done.stdout + done.stderr
    assert not _engine_started(box.calls())


def test_the_next_switch_disables_stops_and_removes_the_engine_a_former_release_installed(box):
    """The switch to a release without the engine disables and stops each of its three units, clears its failed state
    and removes its file; nothing starts them again, and the release reads as served."""
    _served_a_with_the_engine(box)
    _record(box.path / "metc", SHA2)
    done = box.run("replace", SHA2)
    assert done.returncode == 0, done.stdout + done.stderr
    calls = box.calls()
    for n in ENGINE.values():
        assert f"systemctl disable --now {n}" in calls, n
        assert f"systemctl reset-failed {n}" in calls, n
        assert not (box.path / "systemd" / n).exists(), n
    assert not _engine_started(calls), calls
    assert len(box.mainnet_units()) == UNITS and box.run("check").returncode == 0


def test_the_way_back_to_a_release_that_carries_the_engine_installs_it_never_started_its_timer_and_admin_disabled(box):
    """Forward to B, then `replace` back to A: A's engine units installed as A rendered them (A reads as served),
    never started — its timer disabled as every trigger `STARTED` does not name, its Admin by name (`RETIRED`), so
    that no boot starts them; its pass started by its timer only."""
    _served_a_with_the_engine(box)
    _record(box.path / "metc", SHA2)
    assert box.run("replace", SHA2).returncode == 0
    box.log.unlink()
    _record(box.path / "metc", SHA)
    back = box.run("replace", SHA)
    assert back.returncode == 0, back.stdout + back.stderr
    calls = box.calls()
    for n in (ENGINE["timer"], ENGINE["admin"]):
        assert f"systemctl disable --now {n}" in calls, n
    assert not _engine_started(calls), calls
    for n in ENGINE.values():
        assert (box.path / "systemd" / n).exists(), n                                      # A's, installed
    assert box.run("check").returncode == 0


def test_a_way_back_after_a_switch_that_stopped_before_installing_leaves_the_engine_disabled(box):
    """A forward switch that ends before installing B (a permanent service that does not stop) stopped A's engine
    timer and Admin as jobs; the way back to A installs them, never started, and disabled."""
    _served_a_with_the_engine(box)
    _record(box.path / "metc", SHA2)
    box.run("prepare", SHA2)
    box.log.unlink()
    stuck = box.run("switch", SHA2, FAKE_STUCK="openinterests-mainnet-approval.service")
    assert stuck.returncode not in (0, 1), stuck.stdout + stuck.stderr
    calls = box.calls()
    assert f"systemctl stop {ENGINE['timer']}" in calls and f"systemctl stop {ENGINE['admin']}" in calls
    box.log.unlink()
    back = box.run("switch", SHA, "back")
    assert back.returncode == 0, back.stdout + back.stderr
    calls = box.calls()
    for n in (ENGINE["timer"], ENGINE["admin"]):
        assert f"systemctl disable --now {n}" in calls, n
    assert not _engine_started(calls), calls


def test_rollback_of_a_release_that_carries_the_engine_stops_and_removes_it(box):
    _served_a_with_the_engine(box)
    done = box.run("rollback")
    assert done.returncode == 0, done.stdout + done.stderr
    calls = box.calls()
    assert f"systemctl disable --now {ENGINE['timer']}" in calls and f"systemctl stop {ENGINE['admin']}" in calls
    assert box.mainnet_units() == []


def test_a_mainnet_unit_s_failure_alerts_through_mainnet_s_own_bot_and_release():
    """THE NEW HOST (2026-11-25): nine Mainnet services (ten with the heartbeat, 2026-11-26, eleven with the SSH keys check, 2026-11-27) named Testnet's alert template in their OnFailure=, which sends
    with Testnet's bot and venv — neither on a Mainnet-only machine: a failure alerted nobody. Each names Mainnet's own
    alert, rendered from Testnet's: Mainnet's bot settings (read by systemd, never printed), the release's Python, its
    network said so that it sends.
    RUN BY ROOT IN ITS OWN SANDBOX (security review of a9fe8972): given to `oi-mainnet` with the systemd-journal group,
    the app's user would read the whole journal, Testnet's included — never a non-root user with that group. Root reads
    the failed unit's journal; the token lives in a process only root can read; no capability, Testnet's paths and
    Mainnet's data out of reach, its only writable folder its own state, root's."""
    r = _rendered()
    lines = r["openinterests-mainnet-alert@.service"].splitlines()
    for line in ("EnvironmentFile=/etc/openinterests-mainnet/approval.env",
                 "ExecStart=/srv/openinterests-mainnet/current/.venv/bin/python "
                 "/srv/openinterests-mainnet/current/scripts/machine/momentum_unit_alert.py %i",
                 "Environment=OI_ALERT_STATE=/var/lib/openinterests-mainnet-alerts", "Environment=OI_NETWORK=mainnet",
                 "ProtectSystem=strict", "NoNewPrivileges=yes", "CapabilityBoundingSet=",
                 "StateDirectory=openinterests-mainnet-alerts", "StateDirectoryMode=0700",
                 "InaccessiblePaths=-/var/lib/openinterests -/etc/openinterests -/root/openinterests "
                 "-/run/openinterests-momentum -/var/lib/openinterests-mainnet"):
        assert line in lines, line
    assert not [x for x in lines if x.startswith(("User=", "Group=", "DynamicUser=", "SupplementaryGroups=",
                                                  "ReadWritePaths="))], lines
    assert not [x for x in lines if x.startswith("OnFailure=")]               # never an alert about itself
    failing = {n: re.findall(r"^OnFailure=.*$", t, re.M) for n, t in r.items() if re.search(r"^OnFailure=", t, re.M)}
    #: THIRTEEN SINCE THE BREAK / BOUNCE ENGINE'S PASS AND ITS ADMIN (2026-12-01), TWELVE SINCE THE BUILDER'S SCAN LEFT
    #: (framing 91, lot 4), THIRTEEN AGAIN WITH SPOTTING (epic-spotting-notifications, S1), FOURTEEN WITH ITS DAY
    #: COUNTERS (S3), TWELVE SINCE THE ENGINE'S PASS AND ADMIN LEFT (2026-12-18), THIRTEEN WITH THE NIGHT (AD-81),
    #: FOURTEEN WITH HYPERLIQUID'S FLOW COLLECTOR (AD-117), FIFTEEN WITH THE DISK'S WATCH (incident of 2026-12-21),
    #: SIXTEEN WITH THE OI LEVELS' PULL (study 102-oi-levels), SEVENTEEN WITH « TRENDING »'S SCAN (framing 109-spotting),
    #: EIGHTEEN WITH THE STOP WATCH (framing 111-raise-stop)
    assert len(failing) == 18 and set(map(tuple, failing.values())) == {("OnFailure=openinterests-mainnet-alert@%n.service",)}


def test_a_testnet_path_left_in_a_unit_refuses_the_rendering():
    text = (DEPLOY / "openinterests-approval.service").read_text() + "EnvironmentFile=/run/openinterests-momentum/x\n"
    with pytest.raises(ValueError):
        U.render("openinterests-approval.service", text)


# -- the settings, no trading -----------------------------------------------------------------------------------------

def _settings():
    from openinterests.execution import l4  # noqa: F401 — the src path, as the suite has it
    sys.path.insert(0, str(ROOT / "scripts" / "machine"))
    import switch_preflight as P
    return P.read_settings(MAINNET / "mainnet.env")


def test_the_settings_pass_the_code_s_own_checks_without_trading():
    assert set(_settings()) == {"OI_ACCOUNT_MODE", "OI_NO_TRADER", "OI_PUBLIC_ORIGIN", "OI_SESSION_STORE",
                                "OI_SIGNER_ORIGIN"}
    said = C.check(ROOT, MAINNET / "mainnet.env", "mainnet")
    assert f"app {APP}, signer {SIGNER}" in said and "no trading" in said


@pytest.mark.parametrize("extra", ["OI_TRADING=mainnet", "OI_TRADING=testnet", "OI_NETWORK=mainnet",
                                   f"OI_SIGNER_ORIGIN={APP}", "OI_SIGNER_ORIGIN=http://sign.openinterests.trade",
                                   "OI_NO_TRADER=0"])
def test_trading_or_a_signer_not_apart_is_refused(tmp_path, extra):
    f = tmp_path / "mainnet.env"
    f.write_text((MAINNET / "mainnet.env").read_text() + extra + "\n")
    sys.path.insert(0, str(ROOT / "scripts" / "machine"))
    import switch_preflight as P
    with pytest.raises(P.Refused):
        C.check(ROOT, f, "mainnet")


def test_mainnet_and_testnet_share_no_origin():
    gate = (DEPLOY / "gate" / "public.env").read_text()
    for origin in _settings()["OI_PUBLIC_ORIGIN"], _settings()["OI_SIGNER_ORIGIN"]:
        assert origin not in gate


def test_nothing_writes_the_trading_switch():
    """No script, unit or installer writes /etc/openinterests-mainnet/trading.env — but the swap, which puts it back from
    the copy it took under a GO in force (Vincent, 2026-11-29; tests/test_mainnet_swap.py pins how)."""
    for f in [*DEPLOY.rglob("*"), *(ROOT / "scripts").rglob("*.sh")]:
        if f == DEPLOY / "mainnet-swap.sh":
            continue
        if f.is_file() and f.suffix in ("", ".sh", ".py", ".conf", ".service", ".env"):
            for line in f.read_text(errors="replace").splitlines():
                if "trading.env" in line and not line.lstrip().startswith("#"):
                    assert not re.search(r"(>|install |cp |mv |tee |touch |ln )[^#]*trading\.env", line), (f, line)


def test_the_caddy_site_is_the_settings_names_on_the_rendered_ports():
    text = (MAINNET / "mainnet.caddy").read_text()
    sites = dict(re.findall(r"^([a-z0-9.-]+) \{\n\timport (oi_\w+ \d+)\n\}", text, re.M))
    assert sites == {APP.split("://")[1]: "oi_app_open 9787", SIGNER.split("://")[1]: "oi_signer 9791"}
    assert (f"{HOME.split('://')[1]} {{\n\timport oi_landing /srv/openinterests-mainnet/landing {APP}\n}}") in text
    assert f"www.openinterests.trade {{\n\timport oi_common\n\tredir {HOME}{{uri}} 301" in text


def _snippet(text, name):
    return text.split(f"({name}) {{\n", 1)[1].split("\n}\n", 1)[0]


def test_no_password_in_front_of_the_mainnet_app_at_any_moment():
    """Amendment 3.7 (Vincent, 2026-11-24): « il ne doit jamais y avoir de mot de passe pour accéder à l'app mainnet ».
    No gate, no gate cookie, no basic_auth on any Mainnet host; Testnet's `oi_app` keeps its password."""
    text = (MAINNET / "mainnet.caddy").read_text()
    code = "\n".join(x for x in text.splitlines() if not x.lstrip().startswith("#"))
    for door in ("basic_auth", "oi-gate", "oi_gate", "import oi_app ", "oi_app\n"):
        assert door not in code, door
    assert "basic_auth" in _snippet((DEPLOY / "gate" / "Caddyfile").read_text(), "oi_app")
    assert "import oi_app 8787" in (DEPLOY / "gate" / "testnet.caddy").read_text()


def test_the_app_is_proxied_whole_but_its_profiler_and_stays_out_of_search_engines():
    app = _snippet((MAINNET / "mainnet.caddy").read_text(), "oi_app_open")
    assert app.splitlines()[0] == "\timport oi_common"                 # HSTS, X-Robots-Tag noindex, body bound, log
    assert "@profiler query profile=*" in app and "handle @profiler {\n\t\trespond 404" in app
    assert "reverse_proxy 127.0.0.1:{args[0]}" in app
    assert 'X-Robots-Tag "noindex, nofollow"' in _snippet((DEPLOY / "gate" / "Caddyfile").read_text(), "oi_common")


def test_the_landing_serves_its_own_paths_only_and_sends_every_other_one_to_the_app():
    landing = _snippet((MAINNET / "mainnet.caddy").read_text(), "oi_landing")
    assert "@landing path / /beta /beta/ /assets/*" in landing
    assert "root * {args[0]}\n\t\tfile_server" in landing and "redir {args[1]}{uri} 301" in landing
    assert "reverse_proxy" not in landing and "X-Robots-Tag" not in landing     # its noindex is in its files
    for header in ("Strict-Transport-Security", "frame-ancestors 'none'", "-Server", "max_size 1MB"):
        assert header in landing


def _landing_files():
    return {p.relative_to(LANDING).as_posix() for p in LANDING.rglob("*") if p.is_file()}


def test_the_landing_is_its_two_pages_and_their_assets_each_reachable_by_its_caddy_paths():
    files = _landing_files()
    assert {"index.html", "beta/index.html", "assets/favicon.svg", "assets/mark.svg", "assets/share.png"} == files
    for page in ("index.html", "beta/index.html"):
        html = (LANDING / page).read_text()
        for ref in re.findall(r'(?:href|src|content)="(/[^"]*)"', html):
            path = ref.split("#")[0]
            assert path in ("/", "/beta/") or path.lstrip("/") in files, (page, ref)
        for url in re.findall(r'(?:href|src|content)="(https://[^"]*)"', html):
            assert url.startswith((f"{HOME}/", f"{APP}/", "https://fonts.googleapis.com/")), (page, url)
        assert "<script src" not in html and "oi.js" not in html                    # no script of the app


def test_before_the_opening_both_pages_say_noindex_and_the_beta_as_live():
    """The landing is public before the opening (« La page peut être publique avant le GO d'ouverture »): noindex in
    each file — the one place the opening's commit lifts it —; its text the opening's, the beta taken as live (Vincent,
    2026-11-24: « supprime Trading opens soon, on assume que la beta est déjà live ») and no « Example » tag on the
    desk (« supprime le tag example »), nor a sentence saying it is one (« ne mets pas ce genre de petite phrase
    explicative ») — its reasons the market's own (« une raison plus réaliste »)."""
    home, beta = (LANDING / "index.html").read_text(), (LANDING / "beta" / "index.html").read_text()
    for html in (home, beta):
        assert '<meta name="robots" content="noindex">' in html
        assert "Mainnet" not in html                                              # the rule of 2026-10-19
    assert "opens soon" not in home + beta and '<p class="status"><b>Public beta</b></p>' in home
    assert "<small>Explore" not in home                     # « ne jamais utiliser ce genre de petite phrase »
    assert "<i>Example</i>" not in home and "Example desk" not in home and "illustrative" not in home
    #: ONLY WHAT THE APP SERVES (framing 91-reprise-en-main, lot 2; Vincent, 2026-12-11: « S'il faut supprimer des
    #: choses dans la landing, par exemple, tu peux le faire »): trade ideas are on standby and Library, Follow and the
    #: Builder are gone from the app, so neither page promises a strategy, a signal, a scan or an order filled for you;
    #: the desk is the trade ticket (a watchlist, then Entry, Stop and Target sized to the risk, « Review order »), no
    #: reason a machine found, no relative time a static page would falsify
    for gone in ("library", "follow", "builder", "strateg", "signal", "scans", "trade idea", "pre-fill", "one click",
                 "it watches", 'class="why"', 'id="p-read"', "≥ $", "≤ $"):
        assert gone not in (home + beta).lower(), gone
    assert '<div class="cap"><span>Watchlist</span></div>' in home and " ago" not in home
    assert "sized to your risk" in home and "tap" not in home
    #: THE FIRST SCREEN VINCENT CHOSE (2026-11-25: « ok applique cette version sur la page »): the promise in the title,
    #: the review and the confirmation the trader's; the title said alike in the tab, the description and the share card
    #: THE TITLE OF 2026-12-01 (Vincent: « Le titre Setups ready to trade -> Trade like a machine »), the line under the
    #: title his of 2026-11-27; his description of that day promised scans and signals, on standby since 2026-12-11
    assert "<h1><span>Trade like</span> <span>a machine.</span></h1>" in home and "Every market." not in home
    assert "Setups ready" not in home
    assert "Across crypto, stocks and commodities on Hyperliquid." in home
    #: the lede, the description and og:description alike: what the ticket does
    assert home.count("Plan every trade the same way: entry, stop and target, sized to your risk.") == 3
    #: the Trade journal's net is after fees, funding not counted in it (`app/history_figures.py`): never promised
    assert "<h3>Every result, net of fees.</h3>" in home and "fees and funding, and its R" not in home
    assert "<title>Open Interests: Trade like a machine</title>" in home and 'content="Trade like a machine."' in home
    #: NO EM DASH, ANYWHERE IN THE LANDING (Vincent, 2026-12-01: « enleve le -- dans tous les messages, ca fait trop
    #: IA », then « le tiret cadratin (—) c'est ça qui doit dégager de partout et ne jamais apparaitre »): no file of
    #: web/landing/ holds one, written or as an entity; no double hyphen in what a visitor reads either (CSS custom
    #: properties, `var(--x)`, are not text)
    for path in LANDING.rglob("*"):
        if path.is_file() and path.suffix in (".html", ".svg", ".css", ".js", ".txt", ".xml", ".json"):
            content = path.read_text()
            assert "—" not in content and "&mdash;" not in content and "&#8212;" not in content and "&#x2014;" not in content.lower(), path
    for html in (home, beta):
        text = re.sub(r"<style>.*?</style>|<script>.*?</script>|style=\"[^\"]*\"", "", html, flags=re.S)
        assert "--" not in text
    #: one action on the first screen (Vincent, 2026-11-25, on the Library link: « supprime ça n'apporte rien ici »)
    assert "watchlist/library/" not in home
    #: the wall's names as Markets writes them; the wallets said as verified
    assert "/asset/" not in home
    #: THE PRODUCT AND MARKETING REVIEWS OF 2026-11-25 (two fresh-context agents, for Vincent: « maximiser la note »):
    #: the closing band keeps the title's promise; the desk's action is the ticket's own, shown and not a link: « Open
    #: app » is the one call to action (framing 91, product and marketing reviews of PR #1700); the desk is the three
    #: markets it opens, never a row that does nothing
    assert '<span class="act s" id="p-act">Review order</span>' in home and 'class="q"' not in home
    assert home.count('href="https://app.openinterests.trade/home/">Open app</a>') == 4
    assert "Try it in the app" not in home
    assert "No setup, no noise" not in home and "with this page closed" not in home
    #: neither « swing » nor Telegram in the texts (Vincent, 2026-11-25: « pas de swing, pas de telegram dans les messages »)
    assert "swing" not in (home + beta).lower() and "telegram" not in (home + beta).lower()
    #: nothing about browsing without a wallet (Vincent, 2026-11-25: « je ne veux rien qui parle de browse sans wallet »)
    assert "without a wallet" not in home + beta and "without one" not in home + beta
    assert "<h2>Plan your next trade.</h2>" in home and "Open Interests is in beta, with real funds." in beta
    assert " OIL " not in home and "BRENTOIL" in home
    assert "Rabby" not in beta and "Phantom" not in beta


# -- deploy/mainnet-env.sh, in a sandbox ----------------------------------------------------------------------------------

#: THE DOUBLES OF systemctl AND curl ARE WRITTEN IN BASH (2026-12-06): a switch calls them about 190 times, and each
#: start of a Python took 11 ms against 2 for bash — half of a `replace`. No process started but where a test asks for
#: a rare case (a link read, a rename)

#: A FAILURE INJECTED AT ONE GESTURE OF A SWITCH (dossier 80, §6): `FAKE_FAIL=<sha>:<n>[,<sha>:<n>]` — while
#: before.txt says `switching=<sha>`, the n-th gesture (systemctl but its reads, install, a rename) fails; every one is
#: counted in $FAKE_STATE/fail-<sha>, so `<sha>:0` counts them all and fails none
INJECT = r"""
injected() {
  [ -n "$FAKE_FAIL" ] || return 1
  [ -r "$OI_MAINNET_BACKUP/before.txt" ] || return 1
  local line on="" has="" part sha n c k old
  while IFS= read -r line || [ -n "$line" ]; do
    case "$line" in switching=*) if [ -z "$has" ]; then on="${line#switching=}"; has=1; fi ;; esac
  done < "$OI_MAINNET_BACKUP/before.txt"
  [ -n "$has" ] || return 1
  old=$IFS; IFS=,; set -- $FAKE_FAIL; IFS=$old
  for part in "$@"; do
    sha="${part%%:*}"; n="${part#*:}"
    if [ "$on" = "$sha" ]; then
      c="$FAKE_STATE/fail-$sha"; k=1
      if [ -e "$c" ]; then read -r k < "$c"; k=$((k + 1)); fi
      printf '%s' "$k" > "$c"
      [ "$k" -eq "$n" ]; return
    fi
  done
  return 1
}
"""

#: WHICH SITE CADDY WOULD READ AT EACH CALL OF systemctl AND caddy (dossier 80, §6: never removed, A's or B's): the
#: site's own bytes, or `absent`, each ended by the byte 0x1e — `_sites` reads them by their SHA-256
SITE_END = b"\x1e"
SITE = r"""
if [ -e "$OI_CADDY_ETC/oi/mainnet.caddy" ]; then
  IFS= read -r -d '' seen < "$OI_CADDY_ETC/oi/mainnet.caddy"
  printf '%s\036' "$seen" >> "$FAKE_SITES"
else printf 'absent\036' >> "$FAKE_SITES"; fi
"""
SITE_PY = r"""
def site_seen():
    import os
    f = os.path.join(os.environ["OI_CADDY_ETC"], "oi", "mainnet.caddy")
    seen = open(f, "rb").read() if os.path.exists(f) else b"absent"
    open(os.environ["FAKE_SITES"], "ab").write(seen + b"\x1e")
"""

FAKE_SYSTEMCTL = r"""#!/bin/bash
{inject}
{site}
d="$FAKE_STATE"
args=()
now=""
for a in "$@"; do
  [ "$a" = "--quiet" ] && continue
  args+=("$a")
  [ "$a" = "--now" ] && now=1
done
echo "systemctl ${args[*]}" >> "$FAKE_LOG"
verb="${args[0]}"
#: A SWITCH RUNNING WHILE A READER READS (`inspect`): `current` renamed to FAKE_RENAME_CURRENT at the first is-active
if [ -n "$FAKE_RENAME_CURRENT" ] && [ "$verb" = is-active ] && [ ! -e "$d/renamed" ]; then
  printf 1 > "$d/renamed"
  "{py}" -c 'import os, sys
os.symlink(sys.argv[1], sys.argv[2] + ".fake")
os.replace(sys.argv[2] + ".fake", sys.argv[2])' "$FAKE_RENAME_CURRENT" "$OI_MAINNET_SRV/current"
fi
case "$verb" in is-active|show) ;; *) if injected; then exit 1; fi ;; esac
names=()
for a in "${args[@]:1}"; do case "$a" in -*) ;; *) names+=("$a") ;; esac; done
state() {  # state <unit>: ST, its state
  if [ -e "$d/$1" ]; then IFS= read -r -d '' ST < "$d/$1"
  else case "$1" in *openinterests-mainnet*) ST=inactive ;; *) ST=active ;; esac; fi
}
if [ "$verb" = is-active ]; then
  state "${names[0]}"
  printf '%s\n' "$ST"
  if [ "$ST" = active ]; then exit 0; else exit 3; fi
fi
if [ "$verb" = show ]; then
  prop=""
  i=0
  while [ "$i" -lt "${#args[@]}" ]; do
    if [ "${args[$i]}" = "-p" ]; then prop="${args[$((i + 1))]}"; break; fi
    i=$((i + 1))
  done
  u="${names[$((${#names[@]} - 1))]}"
  #: A JOB'S LAST RUN (`inspect`): `<unit>.props` beside its state, one `Property=value` a line; never run otherwise
  val=""
  known=""
  case "$prop" in
    Result) val=success; known=1 ;;
    ExecMainStartTimestampMonotonic|ExecMainExitTimestampMonotonic) val=0; known=1 ;;
    ExecMainStartTimestamp) known=1 ;;
  esac
  if [ -e "$d/$u.props" ]; then
    while IFS= read -r line || [ -n "$line" ]; do
      case "$line" in "$prop="*) val="${line#*=}"; known=1 ;; esac
    done < "$d/$u.props"
  fi
  if [ -n "$known" ]; then printf '%s\n' "$val"
  elif [ "$prop" = User ]; then
    case "$u" in *openinterests-mainnet*) printf '%s\n' "$OI_MAINNET_USER" ;; *) echo ;; esac
  elif [ "$prop" = MainPID ]; then
    #: A SERVICE THAT FALLS AND IS RESTARTED (dossier 80, constat 6): a new process at each read, on that release
    state "$u"
    restarting=""
    if [ -n "$FAKE_RESTARTING_SHA" ] && [ "$ST" = active ] && [ -L "$OI_MAINNET_SRV/current" ]; then
      case "$(readlink "$OI_MAINNET_SRV/current")" in *"$FAKE_RESTARTING_SHA") restarting=1 ;; esac
    fi
    if [ -n "$restarting" ]; then
      k=1
      if [ -e "$d/pid-counter" ]; then read -r k < "$d/pid-counter"; k=$((k + 1)); fi
      printf '%s' "$k" > "$d/pid-counter"
      echo $((5000 + k))
    elif [ "$ST" = active ]; then printf '%s\n' "${FAKE_PID-0}"
    else echo 0; fi
  elif [ "$prop" = Environment ]; then
    out=""
    sep=""
    if [ -e "$OI_SYSTEMD/$u" ]; then
      while IFS= read -r line || [ -n "$line" ]; do
        case "$line" in Environment=*) out="$out$sep${line#Environment=}"; sep=" " ;; esac
      done < "$OI_SYSTEMD/$u"
    fi
    printf '%s\n' "$out"
  else echo 104857600; fi
  exit 0
fi
old=$IFS; IFS=,; set -- $FAKE_TRIGGER_JOB; IFS=$old
for u in "${names[@]}"; do
  if [ "$verb" = restart ] || [ "$verb" = start ] || { [ "$verb" = enable ] && [ -n "$now" ]; }; then
    #: A UNIT WHOSE START FAILS (`FAKE_START_FAILS=<unit>`): failed, and systemctl says it
    if [ -n "$FAKE_START_FAILS" ] && [ "$u" = "$FAKE_START_FAILS" ]; then printf failed > "$d/$u"; exit 1; fi
    printf active > "$d/$u"
    #: A TRIGGER STARTED LAUNCHES ITS JOB (dossier 80, §10.5): `FAKE_TRIGGER_JOB=markets-facts` — its service
    #: `activating`, as a facts pass of up to 54 min on the machine, until it is stopped
    for job in "$@"; do
      if [ -n "$job" ] && [ "$u" = "openinterests-mainnet-$job.timer" ]; then
        printf activating > "$d/openinterests-mainnet-$job.service"
      fi
    done
  fi
  if [ "$verb" = reload ] && [ "$u" = caddy ] && [ -n "$FAKE_RELOAD_FAILS" ]; then exit 1; fi
  if [ "$verb" = stop ] || { [ "$verb" = disable ] && [ -n "$now" ]; }; then
    [ "$u" = "$FAKE_STUCK" ] && continue
    printf inactive > "$d/$u"
  fi
done
exit 0
"""

FAKE_CURL = r"""#!/bin/bash
url=""
fmt=""
asked=""
prev=""
for a in "$@"; do
  if [ "$prev" = "-w" ] && [ -z "$asked" ]; then fmt="$a"; asked=1; fi
  prev="$a"
  url="$a"
done
served=""
if [ -e "$OI_CADDY_ETC/oi/mainnet.caddy" ] && [ -e "$OI_SYSTEMD/openinterests-mainnet-dashboard.service" ]; then served=1; fi
rest="${url#*://}"
host="${rest%%/*}"
case "$rest" in */*) path="/${rest#*/}" ;; *) path="/" ;; esac
case "$host" in
  *openinterests.trade) if [ -z "$served" ]; then [ -n "$asked" ] && printf 000; exit 7; fi ;;
esac
status=404
body=""
where=""
landing="${OI_MAINNET_LANDING:-$OI_MAINNET_SRV/landing}"
p="${path%%\?*}"
case "$host" in
  openinterests.trade)
    if [ -n "$FAKE_LANDING_DOWN" ]; then status=503
    else
      case "$p" in
        /|/beta/|/assets/share.png)
          f="$landing/${p#/}"
          [ "$p" = / ] && f="$landing/index.html"
          [ -d "$f" ] && f="$f/index.html"
          if [ -f "$f" ]; then status=200; else status=404; fi ;;
        *) status=301; where="https://app.openinterests.trade$path" ;;
      esac
    fi ;;
  www.openinterests.trade) status=301; where="https://openinterests.trade$path" ;;
  app.openinterests.trade)
    case "$path" in *profile=*) status=404 ;; /markets/) status=200 ;; *) status=404 ;; esac
    if [ -n "$FAKE_BROKEN_SHA" ] && [ -L "$OI_MAINNET_SRV/current" ]; then
      case "$(readlink "$OI_MAINNET_SRV/current")" in *"$FAKE_BROKEN_SHA") status=502 ;; esac
    fi ;;
  sign.openinterests.trade) status=502 ;;
  127.0.0.1:9787) status=200; body='{"address": null, "chainId": null}' ;;
esac
if [ -z "$asked" ]; then printf '%s' "$body"; exit 0; fi
#: the two formats the script asks for
case "$fmt" in
  '%{http_code}') printf '%s' "$status" ;;
  '%{http_code} %{redirect_url}') printf '%s %s' "$status" "$where" ;;
  *) echo "the double of curl does not know the format $fmt" >&2; exit 2 ;;
esac
"""

FAKE_CADDY = r'''#!{py}
import os, sys
{site_py}
site_seen()
a = sys.argv[1:]
open(os.environ["FAKE_LOG"], "a").write("caddy " + a[0] + "\n")
if a[0] == "validate":
    #: AS CADDY READS IT (Codex adversarial review of fbd81596): every file the configuration imports by its absolute
    #: path, a glob of site files included, must exist — a missing import is a configuration that does not load
    import glob, re
    config = a[a.index("--config") + 1]
    seen, todo = set(), [config]
    while todo:
        f = todo.pop()
        if f in seen:
            continue
        seen.add(f)
        for path in re.findall(r"^\s*import\s+(/\S+)", open(f).read(), re.M):
            #: the machine's /etc/caddy/ is the test's caddy folder, as the script reads it (`OI_CADDY_ETC`)
            if path.startswith("/etc/caddy/") and os.environ.get("OI_CADDY_ETC"):
                path = os.environ["OI_CADDY_ETC"] + path[len("/etc/caddy"):]
            found = glob.glob(path)
            if not found:
                sys.stderr.write("import missing: " + path + "\n")
                sys.exit(1)
            todo += found
    #: AS CADDY DOES, RUN AS ROOT: each log a file names is opened — created if absent (the new host, 2026-11-25: a
    #: validation created /var/log/caddy/openinterests.log root's, and Caddy's reload could not open it)
    for f in seen:
        for path in re.findall(r"^\s*output file\s+(/\S+)", open(f).read(), re.M):
            if path.startswith("/var/log/caddy/") and os.environ.get("OI_CADDY_LOG"):
                path = os.environ["OI_CADDY_LOG"] + path[len("/var/log/caddy"):]
            if os.path.isdir(os.path.dirname(path)):
                open(path, "a").close()
    if os.environ.get("FAKE_INVALID_IN_PLACE") and config.endswith(".oi-validate.Caddyfile"):
        sys.exit(1)
    #: FROM THE N-TH VALIDATION ON (`replace`'s own reads first, then the switch's)
    if os.environ.get("FAKE_INVALID_FROM"):
        c = os.path.join(os.environ["FAKE_STATE"], "validations")
        k = int(open(c).read()) + 1 if os.path.exists(c) else 1
        open(c, "w").write(str(k))
        if k >= int(os.environ["FAKE_INVALID_FROM"]):
            sys.exit(1)
    sys.exit(int(os.environ.get("FAKE_INVALID", "0")))
'''

FAKE_GETENT = r'''#!/bin/sh
case "$1" in
  ahostsv4) [ -n "$FAKE_DNS4" ] && printf '%s STREAM %s\n' "$FAKE_DNS4" "$2" ;;
  ahostsv6) [ -n "$FAKE_DNS4" ] && printf '::ffff:%s STREAM %s\n' "$FAKE_DNS4" "$2" ;;
  passwd) [ -f "$FAKE_STATE/user-created" ] || exit 2 ;;
esac
exit 0
'''

FAKE_GIT = r'''#!/bin/sh
echo "git $*" >> "$FAKE_LOG"
case "$*" in
  *cat-file*) exit "${FAKE_NO_COMMIT:-0}" ;;
  *archive*) out=""; prev=""; for a in "$@"; do [ "$prev" = -o ] && out="$a"; prev="$a"; done
             cd "$FAKE_TREE" && tar -c -f "$out" . ;;
  *rev-parse*) [ -n "$FAKE_TREE_OF" ] && echo "$FAKE_TREE_OF" ;;
  *merge-base*) exit "${FAKE_NOT_DESCENDANT:-0}" ;;
  *" show "*) [ -z "$FAKE_NO_LIST" ] && cat "$FAKE_TREE/deploy/capital-paths.txt" ;;
  *"--diff-filter=A"*) printf '%b' "${FAKE_ADDED:-}" ;;
  *" diff "*) printf '%b' "${FAKE_DIFF:-}" ;;
esac
'''

FAKE_PYTHON3 = r'''#!/bin/sh
echo "python3 bytecode=${PYTHONDONTWRITEBYTECODE:-written}" >> "$FAKE_LOG"
#: A RENAME (os.replace), LOGGED WITH ITS TWO PATHS: what `current` names, and when
case "$2" in *os.replace*) echo "rename $3 $4" >> "$FAKE_LOG"; [ -n "$FAKE_REPLACE_FAILS" ] && exit 1
                           [ -n "$FAKE_FAIL" ] && "$(dirname "$0")/inject" && exit 1 ;; esac
if [ "$1" = -m ] && [ "$2" = venv ]; then
  mkdir -p "$3/bin" "$3/lib/python3.12/site-packages/pip/__pycache__"
  : > "$3/lib/python3.12/site-packages/pip/__pycache__/__init__.cpython-312.pyc"   # as `venv` installs pip: compiled
  printf '#!/bin/sh\nexec %s "$@"\n' "{py}" > "$3/bin/python"
  printf '#!/bin/sh\necho "pip $*" >> "$FAKE_LOG"\n' > "$3/bin/pip"
  chmod +x "$3/bin/python" "$3/bin/pip"
  exit 0
fi
exec "{py}" "$@"
'''

FAKE_SS = r'''#!/bin/sh
printf 'LISTEN 0 5 127.0.0.1:8787 0.0.0.0:*\nLISTEN 0 4096 *:443 *:*\n'
[ -f "$OI_SYSTEMD/openinterests-mainnet-dashboard.service" ] && \
  printf 'LISTEN 0 5 127.0.0.1:9787 0.0.0.0:*\nLISTEN 0 5 127.0.0.1:9789 0.0.0.0:*\nLISTEN 0 5 127.0.0.1:9790 0.0.0.0:*\n'
[ -n "$FAKE_BUSY" ] && printf 'LISTEN 0 5 0.0.0.0:%s 0.0.0.0:*\n' "$FAKE_BUSY"
exit 0
'''

FAKE_LOGGED = '#!/bin/sh\necho "{name} $*" >> "$FAKE_LOG"\n{extra}exit 0\n'


def _record(metc, sha, *, commit=None, jobs=None, workflow="browser-nightly.yml"):
    """THE PROOF'S RECORD, AS `scripts/full_suite_green.py <sha> --record` WRITES IT and the operator puts it on the
    machine (CADRAGE-r3 §2.1): the commit, its run, its jobs."""
    (metc / "proofs").mkdir(exist_ok=True)
    rec = {"commit": commit or sha, "run": 45872506011, "workflow": workflow, "read_at": "2026-11-26T20:00:00Z",
           "jobs": jobs if jobs is not None else {"fast": "success", "browser": "success", "heavy": "success"}}
    (metc / "proofs" / f"{sha}.json").write_text(json.dumps(rec))


@pytest.fixture(scope="session")
def frozen_code(tmp_path_factory):
    """THE COMMIT'S `src/` AND `scripts/` AS `git archive` GIVES THEM — no bytecode cache —, copied once: no other test
    writes there (CI run 46380646221: linked to this checkout, a cache another test's import wrote meanwhile entered a
    release between its manifest and its check)."""
    import shutil
    out = tmp_path_factory.mktemp("code")
    for d in ("src", "scripts"):
        shutil.copytree(ROOT / d, out / d, symlinks=True, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyo"))
    return out


@pytest.fixture
def box(tmp_path, frozen_code, request):
    made = _box_at(tmp_path, frozen_code)
    #: asked only at one of the first verbs: what the script did of them, once a session (`first_verbs`)
    made.first_verbs = lambda: request.getfixturevalue("first_verbs")
    return made


def _box_at(tmp_path, frozen_code):
    #: THE COMMIT'S TREE, as `git archive` gives it: deploy/ as it is, the code and the account's plan
    tree = tmp_path / "tree"
    (tree / "data" / "canary" / "mainnet" / "2026-09-22").mkdir(parents=True)
    plan = "data/canary/mainnet/2026-09-22/CANARY-PLAN-mn2.json"
    (tree / plan).write_bytes((ROOT / plan).read_bytes())
    subprocess.run(["cp", "-R", str(DEPLOY), str(tree / "deploy")], check=True)
    (tree / "web").mkdir()
    subprocess.run(["cp", "-R", str(LANDING), str(tree / "web" / "landing")], check=True)
    for d in ("src", "scripts"):
        (tree / d).symlink_to(frozen_code / d)
    home = tmp_path / "home"
    (home / "deploy").mkdir(parents=True)
    (home / "deploy" / "mainnet-env.sh").write_bytes((DEPLOY / "mainnet-env.sh").read_bytes())
    (home / ".env").write_text(f"OI_WEB_PASSWORD={PASSWORD}\n")
    bins = tmp_path / "bin"
    bins.mkdir()
    fakes = {"systemctl": FAKE_SYSTEMCTL, "curl": FAKE_CURL, "caddy": FAKE_CADDY, "getent": FAKE_GETENT,
             "git": FAKE_GIT, "python3": FAKE_PYTHON3, "ss": FAKE_SS,
             "ip": f"#!/bin/sh\nprintf '2: eth0 inet {HERE_IP}/24 scope global eth0\\n'\n",
             "useradd": FAKE_LOGGED.format(name="useradd", extra=': > "$FAKE_STATE/user-created"\n'),
             "chown": FAKE_LOGGED.format(name="chown", extra="")}
    #: `install` IS CALLED BY ITS NAME: a shim first in PATH, that fails where a failure is injected
    import shutil
    fakes["inject"] = "#!/bin/bash\n" + INJECT + "\ninjected\n"
    fakes["install"] = ('#!/bin/sh\n[ -n "$FAKE_FAIL" ] && "$(dirname "$0")/inject" && exit 1\n'
                        f'exec {shutil.which("install")} "$@"\n')
    for name, text in fakes.items():
        (bins / name).write_text(text.replace("{inject}", INJECT).replace("{site_py}", SITE_PY).replace("{site}", SITE)
                                 .replace("{py}", sys.executable))
        (bins / name).chmod(0o755)
    #: THE MACHINE TODAY: the gate applied, Testnet's units, its bot; Mainnet's bot put by Vincent
    tetc, metc, caddy, units, state = (tmp_path / n for n in ("etc", "metc", "caddy", "systemd", "state"))
    for d in (tetc, metc, caddy / "oi", units, state):
        d.mkdir(parents=True)
    (tetc / "public.env").write_bytes((DEPLOY / "gate" / "public.env").read_bytes())
    (tetc / "approval.env").write_text(f"OI_TG_TOKEN_AGENT={TESTNET_TOKEN}\nOI_TG_CHAT_AGENT=1\n")
    (metc / "approval.env").write_text(f"OI_TG_TOKEN_AGENT={MAINNET_TOKEN}\nOI_TG_CHAT_AGENT=1\n")
    (metc / "approval.env").chmod(0o600)
    _record(metc, SHA)
    (caddy / "Caddyfile").write_bytes((DEPLOY / "gate" / "Caddyfile").read_bytes())
    (caddy / "oi" / "testnet.caddy").write_bytes((DEPLOY / "gate" / "testnet.caddy").read_bytes())
    (caddy / "oi-gate.users").write_text("vincent $2a$14$x\n")
    #: THE GATE'S COOKIE, ITS TOKEN APART (#1460): imported by the gate's Caddyfile
    (caddy / "oi-gate.caddy").write_text("(oi_gate_passed) {\n}\n(oi_gate_set) {\n}\n")
    (caddy / "oi-gate.caddy").chmod(0o600)
    for u in ("openinterests-approval.service", "openinterests-admin.service", "openinterests-alert@.service"):
        (units / u).write_bytes((DEPLOY / u).read_bytes())
    (state / "openinterests-admin.service").write_text("inactive")
    (tmp_path / "meminfo").write_text("MemTotal: 984678 kB\nMemAvailable: 409600 kB\n")
    #: CADDY'S LOG FOLDER, AS ON THE MACHINE: Caddy's (here this user's), its log not written yet
    (tmp_path / "caddylog").mkdir()
    #: EACH RUNNING PROCESS'S ENVIRONMENT, AS /proc/<pid>/environ HOLDS IT (systemd's EnvironmentFile= included)
    (tmp_path / "proc" / "4242").mkdir(parents=True)
    (tmp_path / "proc" / "4242" / "environ").write_bytes(b"HOME=/var/lib/x\0OI_NETWORK=mainnet\0")
    #: THE SSH FILES THE MACHINE ACCEPTS KEYS BY (scripts/machine/ssh_keys.py reads them under OI_SSH_ROOT)
    (tmp_path / "sshroot" / "root" / ".ssh").mkdir(parents=True)
    (tmp_path / "sshroot" / "root" / ".ssh" / "authorized_keys").write_text("ssh-ed25519 AAAAroot vincent\n")
    me = pwd.getpwuid(os.getuid()).pw_name
    env = {**os.environ, "OI_HOME": str(home), "OI_MAINNET_SRV": str(tmp_path / "srv"),
           "OI_MAINNET_DATA": str(tmp_path / "data"), "OI_MAINNET_ETC": str(metc), "OI_ETC": str(tetc),
           "OI_SYSTEMD": str(units), "OI_CADDY_ETC": str(caddy), "OI_MAINNET_BACKUP": str(tmp_path / "backups"),
           "SYSTEMCTL": str(bins / "systemctl"), "CURL": str(bins / "curl"), "CADDY": str(bins / "caddy"),
           "GETENT": str(bins / "getent"), "IP_CMD": str(bins / "ip"), "SS": str(bins / "ss"),
           "GIT": str(bins / "git"), "PYTHON3": str(bins / "python3"), "USERADD": str(bins / "useradd"),
           "CHOWN": str(bins / "chown"), "OI_MEMINFO": str(tmp_path / "meminfo"), "OI_MAINNET_USER": me,
           "OI_MAINNET_SETTLE_S": "0", "FAKE_STATE": str(state), "FAKE_LOG": str(tmp_path / "calls.log"),
           "FAKE_TREE": str(tree), "FAKE_DNS4": HERE_IP, "OI_PROC": str(tmp_path / "proc"), "FAKE_PID": "4242",
           "OI_CADDY_LOG": str(tmp_path / "caddylog"), "OI_CADDY_USER": me, "OI_SSH_ROOT": str(tmp_path / "sshroot"),
           "FAKE_SITES": str(tmp_path / "sites.log"), "OI_MAINNET_UP_S": "0", "OI_MAINNET_STEADY_S": "0",
           "OI_MAINNET_ALERTS": str(tmp_path / "alerts"),
           "PATH": f"{bins}{os.pathsep}{os.environ.get('PATH', '')}"}

    class Box:
        path, log = tmp_path, tmp_path / "calls.log"

        #: what the script did of the first verbs, once a session — None: this box runs them itself
        first_verbs = None

        def run(self, *verb, **more):
            done = None if more or verb not in FIRST_VERBS or self.first_verbs is None else _done_once(self, verb)
            if done is not None:
                return done
            return subprocess.run(["bash", str(home / "deploy" / "mainnet-env.sh"), *verb], env={**env, **more},
                                  capture_output=True, text=True)

        def popen(self, *verb, **more):
            """Its output read by the test, which may close it: SIGPIPE left ignored, a write then fails (EPIPE) as on
            a full disk, instead of killing the writer."""
            return subprocess.Popen(["bash", str(home / "deploy" / "mainnet-env.sh"), *verb], env={**env, **more},
                                    stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, restore_signals=False)

        def calls(self):
            return self.log.read_text().splitlines() if self.log.exists() else []

        def changes(self):
            return [c for c in self.calls()
                    if not re.match(r"(systemctl (is-active|show)|caddy validate|git |pip |python3 bytecode=)", c)]

        def mainnet_units(self):
            return sorted(p.name for p in units.iterdir() if p.name.startswith("openinterests-mainnet"))
    return Box()


def test_prepare_builds_the_frozen_release_and_changes_nothing_that_runs(box):
    done = box.run("prepare", SHA)
    assert done.returncode == 0, done.stdout + done.stderr
    rel = box.path / "srv" / "releases" / SHA
    assert (rel / ".venv" / "bin" / "python").exists() and len(list((rel / ".mainnet-units").iterdir())) == UNITS
    assert f"ok       settings: session, no trader; app {APP}, signer {SIGNER}; network mainnet, no trading" in done.stdout
    assert "ok       trading: off" in done.stdout and "ok       memory: 400 MiB" in done.stdout
    assert box.changes() == [] and box.mainnet_units() == []
    assert not (box.path / "caddy" / "oi" / "mainnet.caddy").exists() and not (box.path / "data").exists()
    assert not (box.path / "srv" / "current").exists()


@pytest.mark.parametrize("setup, more, why", [
    (lambda p: (p / "metc" / "approval.env").unlink(), {}, "bot: no"),
    (lambda p: (p / "metc" / "approval.env").write_text(f"OI_TG_TOKEN_AGENT={TESTNET_TOKEN}\nOI_TG_CHAT_AGENT=1\n"),
     {}, "Testnet's"),
    (lambda p: (p / "metc" / "approval.env").chmod(0o644), {}, "not 600"),
    (lambda p: (p / "metc" / "trading.env").write_text(""), {}, "trading:"),
    (lambda p: (p / "etc" / "public.env").unlink(), {}, "gate: not applied"),
    #: TESTNET HERE (its units installed): Mainnet's site still joins the gate, its refusals kept
    (lambda p: (p / "caddy" / "oi-gate.users").unlink(), {}, "caddy: no gate to add to"),
    #: CADDY'S LOG ANOTHER USER'S (a validation run as root created it): Caddy's reload could not open it
    (lambda p: (p / "caddylog" / "openinterests.log").write_text(""), {"OI_CADDY_USER": "caddy"}, "caddy log:"),
    (None, {"FAKE_DNS4": "104.21.3.4"}, "not this machine"),
    (None, {"OI_MEMINFO": "/dev/null"}, "memory:"),
    (None, {"FAKE_BUSY": "9789"}, "ports: 9789"),
    (None, {"FAKE_INVALID": "1"}, "caddy:"),
])
def test_apply_refused_by_a_precondition_changes_nothing(box, setup, more, why):
    assert box.run("prepare", SHA).returncode == 0
    box.log.unlink()
    if setup:
        setup(box.path)
    done = box.run("apply", SHA, **more)
    assert done.returncode == 1 and "nothing changed" in done.stderr, done.stdout + done.stderr
    assert why in done.stdout
    assert box.changes() == [] and box.mainnet_units() == [] and not (box.path / "data").exists()


def test_prepare_reads_the_proof_before_it_builds_anything(box):
    """Vincent's objection on 6f1bc041 (2026-11-30): « `prepare` construit encore la version avant de vérifier sa preuve
    […] La preuve doit toujours précéder l'exécution du candidat sur Mainnet. » Without its record, nothing is built;
    with it, the gesture runs as before."""
    (box.path / "metc" / "proofs" / f"{SHA}.json").unlink()
    done = box.run("prepare", SHA)
    assert done.returncode == 1 and "no proof" in done.stderr and "nothing built" in done.stderr, done.stdout + done.stderr
    assert not (box.path / "srv" / "releases" / SHA).exists()
    assert not any((box.path / "srv" / "releases").glob(f".{SHA}.partial*")) if (box.path / "srv" / "releases").exists() else True


def test_a_release_whose_settings_would_trade_is_refused(box):
    env = box.path / "tree" / "deploy" / "mainnet" / "mainnet.env"
    env.write_text(env.read_text() + "OI_TRADING=mainnet\n")
    done = box.run("prepare", SHA)
    assert done.returncode == 1 and "REFUSED  settings:" in done.stdout


def test_a_sha_not_full_or_not_in_the_testnet_clone_is_refused(box):
    assert box.run("prepare", "main").returncode == 1
    done = box.run("prepare", SHA, FAKE_NO_COMMIT="1")
    assert done.returncode == 1 and "is not in" in done.stderr


def test_apply_starts_mainnet_without_trading_and_keeps_testnet_out_of_its_reach(box):
    assert box.run("prepare", SHA).returncode == 0
    done = box.run("apply", SHA)
    assert done.returncode == 0, done.stdout + done.stderr
    assert len(box.mainnet_units()) == UNITS
    calls = box.changes()
    assert [c for c in calls if c.startswith("useradd --system --user-group")]
    for u in ("approval.service", "dashboard.service", "paper.timer", "markets-facts.timer", "spot-trades.timer"):
        assert f"systemctl enable --now openinterests-mainnet-{u}" in calls
    assert "systemctl enable openinterests-mainnet-signer.service" in calls
    assert not [c for c in calls if "--now openinterests-mainnet-signer" in c or "start openinterests-mainnet-signer" in c]
    assert "systemctl restart openinterests-approval.service" in calls
    assert "systemctl restart openinterests-admin.service" not in calls          # it was not running
    assert calls.index("systemctl daemon-reload") < calls.index("systemctl enable --now openinterests-mainnet-approval"
                                                                ".service")
    for u in ("openinterests-approval.service", "openinterests-admin.service", "openinterests-alert@.service"):
        assert (box.path / "systemd" / f"{u}.d" / "zz-oi-not-mainnet.conf").exists()
    data = box.path / "data"
    assert stat.S_IMODE(data.stat().st_mode) == 0o700 and (data / "paper" / "site").is_dir()
    paper = (box.path / "metc" / "paper.env").read_text()
    assert re.search(r"^OI_PAPER_ACCOUNT=0x[0-9a-fA-F]{40}$", paper, re.M) and stat.S_IMODE(
        (box.path / "metc" / "paper.env").stat().st_mode) == 0o600
    assert os.readlink(box.path / "srv" / "current") == str(box.path / "srv" / "releases" / SHA)
    assert not (box.path / "metc" / "trading.env").exists()
    #: THE SETTINGS FOLDER TRAVERSABLE BY THE SERVICE, NOT LISTABLE (Mainnet's opening, 2026-11-25: at 0700 its user
    #: could not even stat go.json — a PermissionError the relay does not read as « not open »)
    assert stat.S_IMODE((box.path / "metc").stat().st_mode) == 0o711
    for out in (done.stdout, done.stderr, box.log.read_text()):
        assert MAINNET_TOKEN not in out and TESTNET_TOKEN not in out and PASSWORD not in out
    assert "(no trading)" in done.stdout and f"www 301 {HOME}/x" in done.stdout
    assert f"{APP}/markets/ 200, no password" in done.stdout and "?profile=1 404" in done.stdout
    assert f"{HOME}/markets/?x=1 301 {APP}/markets/?x=1" in done.stdout
    landing = box.path / "srv" / "landing"
    assert landing.is_symlink() and os.readlink(landing) == str(box.path / "srv" / "landings" / SHA)
    assert (landing / "index.html").read_bytes() == (LANDING / "index.html").read_bytes()
    assert stat.S_IMODE((box.path / "srv" / "landings" / SHA).stat().st_mode) == 0o755
    assert not (box.path / "srv" / "landing.next").exists()
    again = box.run("apply", SHA)
    assert again.returncode == 1 and "already applied" in again.stderr


@pytest.mark.parametrize("trading", ["signer started", "switch put", "switch in a running process"])
def test_check_fails_once_trading_is_on(box, trading):
    assert box.run("prepare", SHA).returncode == 0 and box.run("apply", SHA).returncode == 0
    if trading == "signer started":
        (box.path / "state" / "openinterests-mainnet-signer.service").write_text("active")
    elif trading == "switch put":
        (box.path / "metc" / "trading.env").write_text("")
    else:
        #: READ WHERE IT RUNS (Mainnet's opening, 2026-11-25: `systemctl show -p Environment` lists no EnvironmentFile=,
        #: so the check said « no OI_TRADING » over four processes holding OI_TRADING=mainnet)
        (box.path / "proc" / "4242" / "environ").write_bytes(b"OI_NETWORK=mainnet\0OI_TRADING=mainnet\0")
    done = box.run("check")
    assert done.returncode == 1
    if trading == "switch in a running process":
        assert "OI_TRADING in its running environment" in done.stdout


def _trading_open(box, *, commit=None, env=b"OI_NETWORK=mainnet\0OI_TRADING=mainnet\0", go=True, signer="active"):
    """Trading opened by Vincent's gestures (docs/machine/MAINNET-GO.md, « Turning it on and off »): the GO file for the
    served commit, the switch, the signer started, every running process holding OI_TRADING=mainnet."""
    if go:
        (box.path / "metc" / "go.json").write_text(json.dumps({"scope": "opening", "network": "mainnet",
                                                               "commit": commit or SHA}))
    (box.path / "metc" / "trading.env").write_text("OI_TRADING=mainnet\n")
    (box.path / "state" / "openinterests-mainnet-signer.service").write_text(signer)
    (box.path / "proc" / "4242" / "environ").write_bytes(env)


def test_check_reads_trading_open_under_its_go_as_served(box):
    """Mainnet's check, 2026-11-27: since the opening (2026-11-25) it read OI_TRADING in every running process as a
    defect — written for the environment before trading — so the release served was never marked « served here ».
    Trading open by Vincent's gestures, consistent everywhere and under a GO for the served commit: served."""
    assert box.run("prepare", SHA).returncode == 0 and box.run("apply", SHA).returncode == 0
    _trading_open(box)
    done = box.run("check")
    assert done.returncode == 0, done.stdout + done.stderr
    assert "trading open, a GO for the commit served" in done.stdout
    assert sorted(p.name for p in (box.path / "backups" / "served").iterdir()) == [SHA]


@pytest.mark.parametrize("case", ["no GO file", "a GO for another commit", "the signer stopped",
                                  "a process without the switch", "a process on another network's switch"])
def test_check_with_trading_open_reads_every_inconsistency_as_a_defect(box, case):
    assert box.run("prepare", SHA).returncode == 0 and box.run("apply", SHA).returncode == 0
    _trading_open(box, go=case != "no GO file", commit=SHA2 if case == "a GO for another commit" else None,
                  signer="inactive" if case == "the signer stopped" else "active",
                  env={"a process without the switch": b"OI_NETWORK=mainnet\0",
                       "a process on another network's switch": b"OI_NETWORK=mainnet\0OI_TRADING=testnet\0"}.get(
                      case, b"OI_NETWORK=mainnet\0OI_TRADING=mainnet\0"))
    done = box.run("check")
    assert done.returncode == 1, done.stdout
    assert not (box.path / "backups" / "served").exists()
    if case == "a process without the switch":
        #: the signer's own process read as the others are, trading open (Codex code review of e119d4e9)
        assert "signer: no OI_TRADING in its running environment" in done.stdout, done.stdout


def test_check_fails_when_a_running_process_s_environment_is_unread(box):
    assert box.run("prepare", SHA).returncode == 0 and box.run("apply", SHA).returncode == 0
    (box.path / "proc" / "4242" / "environ").unlink()
    done = box.run("check")
    assert done.returncode == 1 and "running environment unread" in done.stdout


def test_rollback_removes_every_unit_and_site_and_keeps_mainnet_s_data(box):
    assert box.run("prepare", SHA).returncode == 0 and box.run("apply", SHA).returncode == 0
    (box.path / "data" / "momentum-breakout" / "kept.json").write_text("{}")
    done = box.run("rollback")
    assert done.returncode == 0, done.stdout + done.stderr
    assert box.mainnet_units() == [] and not (box.path / "caddy" / "oi" / "mainnet.caddy").exists()
    assert not (box.path / "srv" / "landing").exists() and not (box.path / "srv" / "landings").exists()
    assert not list((box.path / "systemd").rglob("zz-oi-not-mainnet.conf"))
    assert not (box.path / "srv" / "current").exists() and (box.path / "srv" / "releases" / SHA).is_dir()
    assert (box.path / "data" / "momentum-breakout" / "kept.json").exists()
    assert (box.path / "metc" / "approval.env").exists() and "000" in done.stdout
    #: A FAILED STATE CLEARED WITH ITS UNIT: a failed keys check never comes back with the next release
    assert "systemctl reset-failed openinterests-mainnet-ssh-keys.service" in box.calls()
    assert "systemctl disable --now openinterests-mainnet-approval.service" in box.calls()
    assert box.run("rollback").returncode == 1


def test_the_scripts_are_executable():
    for f in (DEPLOY / "mainnet-env.sh", MAINNET / "units.py", ROOT / "scripts" / "machine" / "mainnet_settings_check.py"):
        assert f.stat().st_mode & stat.S_IXUSR
    assert subprocess.run(["bash", "-n", str(DEPLOY / "mainnet-env.sh")]).returncode == 0


def test_rollback_stops_the_jobs_their_triggers_started_before_removing_anything(box):
    """Codex review of 40bbec66: stopping a timer or a path unit does not stop the run it started — a render, a scan, a
    facts pass (54 min) would keep writing once the units and `current` are gone. Each rendered service is stopped and
    read stopped first; one that does not stop refuses the rollback with everything still in place."""
    assert box.run("prepare", SHA).returncode == 0 and box.run("apply", SHA).returncode == 0
    (box.path / "state" / "openinterests-mainnet-markets-facts.service").write_text("active")
    stuck = box.run("rollback", FAKE_STUCK="openinterests-mainnet-markets-facts.service")
    assert stuck.returncode == 1 and "markets-facts.service did not stop" in stuck.stderr
    assert len(box.mainnet_units()) == UNITS and (box.path / "srv" / "current").exists()
    done = box.run("rollback")
    assert done.returncode == 0, done.stdout + done.stderr
    assert "systemctl stop openinterests-mainnet-markets-facts.service" in box.calls()


@pytest.mark.parametrize("where", ["", "/approval", "/paper/site"])
def test_a_link_in_place_of_a_data_folder_is_refused_and_its_target_never_touched(box, where):
    """Security review of 43ee711f: the data folders are kept across a rollback and are their user's; a link put in place
    of one would have root `install -d -m 700` what it points to. Refused, the target left as it was."""
    assert box.run("prepare", SHA).returncode == 0
    victim = box.path / "victim"
    victim.mkdir()
    victim.chmod(0o755)
    data = box.path / "data"
    if where:
        (data / where.strip("/")).parent.mkdir(parents=True, exist_ok=True)
        (data / where.strip("/")).symlink_to(victim)
    else:
        data.symlink_to(victim)
    done = box.run("apply", SHA)
    assert done.returncode == 1 and "is a link or not a folder" in done.stderr, done.stdout + done.stderr
    assert stat.S_IMODE(victim.stat().st_mode) == 0o755


def test_the_release_carries_its_manifest_every_file_of_src_and_scripts_by_its_blob(box):
    """The Mainnet GO's ground (`orders/mainnet_go.installed`): root writes, at the build, the commit and every file of
    `src/` and `scripts/` by its git blob id — what the code checks before any Mainnet trading."""
    import json
    from openinterests.orders import mainnet_go as G
    assert box.run("prepare", SHA).returncode == 0
    rel = box.path / "srv" / "releases" / SHA
    manifest = json.loads((rel / G.MANIFEST).read_text())
    assert manifest == G.manifest_of(rel, SHA)
    assert manifest["commit"] == SHA and "src/openinterests/orders/mainnet_go.py" in manifest["files"]
    #: Codex adversarial review of d7fffeb4: `venv` installs pip compiled — no cache left in the release, none listed
    #: (src/ and scripts/ are links to the commit's frozen code in the fixture: only the venv is built here)
    assert not list((rel / ".venv").rglob("__pycache__"))
    #: NO BYTECODE CACHE ANYWHERE, AS ON THE MACHINE (`mainnet_go.installed` refuses one): CI run 46380646221 listed
    #: this checkout's caches, and one written by another test meanwhile changed the release under its manifest
    assert not [f for f in manifest["files"] if "__pycache__" in f or f.endswith((".pyc", ".pyo"))], manifest["files"]


def test_no_python_run_by_the_script_writes_bytecode_into_the_release(box):
    """Codex adversarial review of 1bb6f63e: the settings' check, run as root after the build's cleanup, wrote caches the
    Mainnet GO's check refuses. Every Python the script runs, prepare and apply, writes none."""
    assert box.run("prepare", SHA).returncode == 0 and box.run("apply", SHA).returncode == 0
    runs = [c for c in box.calls() if c.startswith("python3 bytecode=")]
    assert runs and set(runs) == {"python3 bytecode=1"}, runs


def test_a_release_without_its_landing_is_refused(box):
    subprocess.run(["rm", "-rf", str(box.path / "tree" / "web")], check=True)
    done = box.run("prepare", SHA)
    assert done.returncode == 1 and "REFUSED  landing:" in done.stdout


SHA2, SHA3 = "b" * 40, "c" * 40


def _served(box):
    return (box.path / "srv" / "landing" / "index.html").read_text()


def _applied_with_a_new_text(box, text):
    assert box.run("prepare", SHA).returncode == 0 and box.run("apply", SHA).returncode == 0
    page = box.path / "tree" / "web" / "landing" / "index.html"
    page.write_text(page.read_text().replace("Public beta", text))
    box.log.unlink()


def test_the_landing_verb_puts_a_commit_s_landing_in_place_and_nothing_else(box):
    """The opening changes the landing's text and lifts its noindex without a new release: the qualified files stay."""
    assert box.run("landing", SHA2).returncode == 1                              # not applied: refused
    _applied_with_a_new_text(box, "Opening text")
    done = box.run("landing", SHA2)
    assert done.returncode == 0, done.stdout + done.stderr
    assert "Opening text" in _served(box)
    assert os.readlink(box.path / "srv" / "landing") == str(box.path / "srv" / "landings" / SHA2)
    assert (box.path / "srv" / "landings" / SHA).is_dir()                         # the one before, kept
    assert not [c for c in box.changes() if c.startswith(("systemctl", "caddy", "useradd"))], box.changes()
    assert os.readlink(box.path / "srv" / "current") == str(box.path / "srv" / "releases" / SHA)
    assert box.run("landing", "main").returncode == 1
    assert box.run("landing", SHA3).returncode == 0                               # a third: the first pruned
    assert sorted(p.name for p in (box.path / "srv" / "landings").iterdir()) == [SHA2, SHA3]


def test_an_interrupted_landing_install_leaves_the_previous_one_served(box):
    """Codex adversarial review of ce46a324: the swap must never leave Caddy's root absent. The link is replaced by one
    rename; when that step fails the previous version is still served, and the next try succeeds."""
    _applied_with_a_new_text(box, "Opening text")
    before = _served(box)
    done = box.run("landing", SHA2, FAKE_REPLACE_FAILS="1")
    assert done.returncode == 1 and "still served" in done.stderr, done.stdout + done.stderr
    assert _served(box) == before and not (box.path / "srv" / "landing.next").exists()
    assert box.run("landing", SHA2).returncode == 0 and "Opening text" in _served(box)


def test_a_landing_not_served_after_its_swap_puts_the_previous_one_back(box):
    _applied_with_a_new_text(box, "Opening text")
    before = _served(box)
    done = box.run("landing", SHA2, FAKE_LANDING_DOWN="1")
    assert done.returncode == 1 and "served again" in done.stderr, done.stdout + done.stderr
    assert _served(box) == before
    assert os.readlink(box.path / "srv" / "landing") == str(box.path / "srv" / "landings" / SHA)


def test_one_landing_install_at_a_time_and_a_killed_holder_never_blocks_the_next(box):
    """Codex adversarial review of f9a661c8: a holder killed abruptly (SIGKILL, out of memory, a reboot) must not leave a
    lock that refuses every later install — the kernel releases it."""
    import signal, time
    _applied_with_a_new_text(box, "Opening text")
    lock = box.path / "srv" / ".landing.lock"
    holder = subprocess.Popen([sys.executable, "-c", "import fcntl, sys, time; f = open(sys.argv[1], 'a'); "
                               "fcntl.flock(f, fcntl.LOCK_EX); print('held', flush=True); time.sleep(60)", str(lock)],
                              stdout=subprocess.PIPE, text=True)
    try:
        assert holder.stdout.readline().strip() == "held"
        done = box.run("landing", SHA2)
        assert done.returncode == 1 and "another landing install" in done.stderr
        assert os.readlink(box.path / "srv" / "landing") == str(box.path / "srv" / "landings" / SHA)
    finally:
        holder.send_signal(signal.SIGKILL)
        holder.wait()
    assert lock.exists()                                                          # what a crash leaves behind
    done = box.run("landing", SHA2)
    assert done.returncode == 0, done.stdout + done.stderr
    assert "Opening text" in _served(box)


def test_a_folder_in_place_of_the_landing_s_link_is_refused_never_replaced(box):
    _applied_with_a_new_text(box, "Opening text")
    link = box.path / "srv" / "landing"
    link.unlink()
    link.mkdir()
    (link / "kept").write_text("x")
    done = box.run("landing", SHA2)
    assert done.returncode == 1 and "is not a link" in done.stderr and (link / "kept").exists()


# -- Mainnet alone on its machine (the new host, 2026-11-25) --------------------------------------------------------------

#: A MAINNET-ONLY MACHINE'S CADDYFILE: the snippets Mainnet's site imports and its sites, no gate (no password, no cookie)
ALONE_CADDYFILE = """(oi_common) {
\tlog {
\t\toutput file /var/log/caddy/openinterests.log
\t}
}
(oi_signer) {
\timport oi_common
}
import /etc/caddy/oi/*.caddy
"""
#: WHAT WAS FAKED ON THE NEW HOST TO PASS THE GATE'S CHECKS
GATE_FILES = ("etc/public.env", "caddy/oi/testnet.caddy", "caddy/oi-gate.users", "caddy/oi-gate.caddy")


def _mainnet_alone(box, caddyfile=ALONE_CADDYFILE):
    for u in (box.path / "systemd").iterdir():
        u.unlink()
    for f in GATE_FILES + ("etc/approval.env",):
        (box.path / f).unlink()
    (box.path / "caddy" / "Caddyfile").write_text(caddyfile)


def test_mainnet_alone_is_prepared_and_applied_without_testnet_s_gate(box):
    """No Testnet unit installed: no gate to require — the machine's own Caddyfile validated with mainnet.caddy."""
    _mainnet_alone(box)
    done = box.run("prepare", SHA)
    assert done.returncode == 0, done.stdout + done.stderr
    assert "ok       host: Mainnet alone" in done.stdout and "gate:" not in done.stdout
    assert "ok       caddy: the machine's configuration with mainnet.caddy validates (staged)" in done.stdout
    applied = box.run("apply", SHA)
    assert applied.returncode == 0, applied.stdout + applied.stderr
    assert not [f for f in GATE_FILES if (box.path / f).exists()]           # nothing faked
    assert box.mainnet_units() == sorted(p.name for p in (box.path / "systemd").iterdir())


def test_mainnet_alone_with_a_caddyfile_reading_other_files_of_its_folder_validates(box):
    """Codex review of a6fa00e1: a file under /etc/caddy/ the stage does not put (a certificate, a snippet) is read in
    place — a valid configuration is never refused for it."""
    _mainnet_alone(box, ALONE_CADDYFILE.replace("import /etc/caddy/oi/*.caddy",
                                                "import /etc/caddy/extra.caddy\nimport /etc/caddy/oi/*.caddy"))
    (box.path / "caddy" / "extra.caddy").write_text("(oi_extra) {\n}\n")
    done = box.run("prepare", SHA)
    assert done.returncode == 0, done.stdout + done.stderr


def test_mainnet_alone_with_a_caddyfile_that_does_not_load_is_refused(box):
    """The gate's Caddyfile left on a machine without the gate's files: it imports the cookie absent — refused."""
    _mainnet_alone(box, (DEPLOY / "gate" / "Caddyfile").read_text())
    done = box.run("prepare", SHA)
    assert done.returncode == 1 and "REFUSED  caddy: the machine's configuration with mainnet.caddy does not validate" \
        in done.stdout, done.stdout


def test_mainnet_alone_with_a_caddyfile_that_never_loads_its_site_is_refused_nothing_changed(box):
    """Codex review of a9fe8972: a stock Caddyfile, without `import /etc/caddy/oi/*.caddy`, validates without reading
    mainnet.caddy — `apply` would start services no host serves, and leave its record behind."""
    _mainnet_alone(box, ALONE_CADDYFILE.replace("import /etc/caddy/oi/*.caddy\n", ""))
    assert box.run("prepare", SHA).returncode == 1
    box.log.unlink()
    done = box.run("apply", SHA)
    assert done.returncode == 1 and "does not import /etc/caddy/oi/*.caddy" in done.stdout, done.stdout + done.stderr
    assert box.changes() == [] and box.mainnet_units() == [] and not (box.path / "backups" / "before.txt").exists()


def test_a_host_running_testnet_says_it_and_keeps_the_gate(box):
    done = box.run("prepare", SHA)
    assert done.returncode == 0 and "ok       host: Testnet runs here (" in done.stdout
    assert "ok       gate: applied" in done.stdout


def test_no_caddy_validation_opens_the_machine_s_log(box):
    """The new host, 2026-11-25: `apply`'s validation, run as root, read mainnet.caddy in place and opened its log —
    /var/log/caddy/openinterests.log created root's, 0600; Caddy's reload, as its user, could not open it. Every log a
    validated file names goes to a scratch folder: the machine's log is left for Caddy to create."""
    assert box.run("prepare", SHA).returncode == 0
    assert box.run("apply", SHA).returncode == 0
    assert not (box.path / "caddylog" / "openinterests.log").exists()
    assert "caddy validate" in box.calls()


def test_check_fails_when_a_mainnet_unit_alerts_through_another_template(box):
    assert box.run("prepare", SHA).returncode == 0 and box.run("apply", SHA).returncode == 0
    assert box.run("check").returncode == 0
    f = box.path / "systemd" / "openinterests-mainnet-paper.service"
    f.write_text(f.read_text().replace("openinterests-mainnet-alert@", "openinterests-alert@"))
    done = box.run("check")
    assert done.returncode == 1 and "openinterests-mainnet-paper.service alerts through OnFailure=openinterests-alert@" \
        in done.stdout
    (box.path / "systemd" / "openinterests-mainnet-alert@.service").unlink()
    assert "openinterests-mainnet-alert@.service not installed" in box.run("check").stdout


def test_mainnet_s_machine_sends_its_own_external_signal():
    """STABILISATION (2026-11-26): Mainnet alone on its machine, and no alert sent from it can say it is off — its own
    heartbeat, rendered from Testnet's, reading Mainnet's own settings, started with the others."""
    got = U.units(ROOT / "deploy")
    unit = got["openinterests-mainnet-heartbeat.service"]
    assert "EnvironmentFile=-/etc/openinterests-mainnet/heartbeat.env" in unit
    #: ITS OWN IDENTITY, NO DATA (Codex adversarial review of af80ec15): never the app's user, nothing writable
    lines = unit.splitlines()
    assert "DynamicUser=yes" in lines and "CapabilityBoundingSet=" in lines and "NoNewPrivileges=yes" in lines
    assert not [x for x in lines if x.startswith(("User=", "Group=", "ReadWritePaths=", "Environment=HOME"))], lines
    assert any(x.startswith("InaccessiblePaths=") and "-/var/lib/openinterests-mainnet" in x.split() for x in lines)
    assert "OnFailure=openinterests-mainnet-alert@%n.service" in unit
    assert "openinterests-mainnet-heartbeat.timer" in got
    assert "heartbeat.timer" in (ROOT / "deploy" / "mainnet-env.sh").read_text().split("STARTED=(", 1)[1].split(")", 1)[0]


# -- the SSH keys Mainnet accepts (the 2026-11-26 incident: root's authorized_keys changed underneath us) --------------

def test_mainnet_checks_the_ssh_keys_it_accepts_as_root_reading_only_without_network():
    """A ROOT UNIT OF ITS OWN, NOT THE HEARTBEAT: the heartbeat's transient user (DynamicUser, ProtectHome=yes) can read
    neither /root nor oi-rescue's 0600 file — opening its sandbox would undo its review. Root here, reading only: every
    path read-only, homes included, one capability (to read oi-rescue's file), no network. Failed, it alerts through
    Mainnet's own alert and the heartbeat, which pings /fail for any failed openinterests unit, says it outside."""
    got = U.units(ROOT / "deploy")
    unit = got["openinterests-mainnet-ssh-keys.service"]
    lines = unit.splitlines()
    for line in ("Type=oneshot", "ExecStart=/srv/openinterests-mainnet/current/.venv/bin/python "
                 "/srv/openinterests-mainnet/current/scripts/machine/ssh_keys.py check "
                 "/etc/openinterests-mainnet/ssh-keys.pin",
                 "OnFailure=openinterests-mainnet-alert@%n.service", "Slice=openinterests-mainnet.slice",
                 "ProtectSystem=strict", "ProtectHome=read-only", "PrivateNetwork=yes", "NoNewPrivileges=yes",
                 "CapabilityBoundingSet=CAP_DAC_READ_SEARCH", "AmbientCapabilities=",
                 "InaccessiblePaths=-/var/lib/openinterests -/etc/openinterests -/root/openinterests "
                 "-/run/openinterests-momentum -/var/lib/openinterests-mainnet"):
        assert line in lines, line
    assert not [x for x in lines if x.startswith(("User=", "DynamicUser=", "ReadWritePaths=", "StateDirectory=",
                                                  "EnvironmentFile="))], lines
    timer = got["openinterests-mainnet-ssh-keys.timer"]
    #: BEFORE THE HEARTBEAT OF THE SAME FIVE MINUTES (:04/5): a change is pinged /fail within two minutes
    assert "OnCalendar=*-*-* *:02/5:00 UTC" in timer and "WantedBy=timers.target" in timer
    assert "ssh-keys.timer" in (ROOT / "deploy" / "mainnet-env.sh").read_text().split("STARTED=(", 1)[1].split(")", 1)[0]
    #: THE HEARTBEAT ITSELF UNCHANGED: its sandbox stays the reviewed one
    assert "ProtectHome=yes" in got["openinterests-mainnet-heartbeat.service"].splitlines()


def test_apply_pins_the_ssh_keys_once_and_a_pin_already_there_is_kept(box):
    assert box.run("prepare", SHA).returncode == 0
    done = box.run("apply", SHA)
    assert done.returncode == 0, done.stdout + done.stderr
    pin = box.path / "metc" / "ssh-keys.pin"
    assert stat.S_IMODE(pin.stat().st_mode) == 0o600
    assert json.loads(pin.read_text())["/root/.ssh/authorized_keys"].startswith("sha256:")
    assert "AAAAroot" not in done.stdout + done.stderr + pin.read_text()
    assert "systemctl enable --now openinterests-mainnet-ssh-keys.timer" in box.changes()
    #: A CHANGE SINCE IS NEVER PINNED BY AN INSTALLATION: replace's apply keeps the pin it finds
    assert box.run("rollback").returncode == 0
    (box.path / "sshroot" / "root" / ".ssh" / "authorized_keys").write_text("ssh-ed25519 AAAAother x\n")
    before = pin.read_text()
    assert box.run("apply", SHA).returncode == 0
    assert pin.read_text() == before


def test_apply_with_the_ssh_keys_unread_is_refused_and_changes_nothing(box):
    assert box.run("prepare", SHA).returncode == 0
    box.log.unlink()
    (box.path / "sshroot-unread" / "etc" / "ssh" / "sshd_config").mkdir(parents=True)   # a folder for a file: unread
    done = box.run("apply", SHA, OI_SSH_ROOT=str(box.path / "sshroot-unread"))
    assert done.returncode == 1 and "SSH keys" in done.stderr and "nothing changed" in done.stderr, done.stderr
    assert box.mainnet_units() == [] and not (box.path / "metc" / "ssh-keys.pin").exists()


def test_check_fails_when_the_ssh_keys_check_failed(box):
    assert box.run("prepare", SHA).returncode == 0 and box.run("apply", SHA).returncode == 0
    assert box.run("check").returncode == 0
    (box.path / "state" / "openinterests-mainnet-ssh-keys.service").write_text("failed")
    done = box.run("check")
    assert done.returncode == 1 and "SSH keys changed" in done.stdout, done.stdout
    (box.path / "state" / "openinterests-mainnet-ssh-keys.service").write_text("inactive")
    (box.path / "metc" / "ssh-keys.pin").unlink()
    done = box.run("check")
    assert done.returncode == 1 and "no SSH keys pinned" in done.stdout, done.stdout


def test_a_served_release_older_than_the_keys_check_still_reads_as_served(box):
    """Mainnet serves 041e683f, which renders no SSH keys check: `replace` reads it served first — the script's new
    check must not refuse it, or the release that brings the check could never replace it."""
    assert box.run("prepare", SHA).returncode == 0 and box.run("apply", SHA).returncode == 0
    for suffix in ("service", "timer"):
        (box.path / "srv" / "current" / ".mainnet-units" / f"openinterests-mainnet-ssh-keys.{suffix}").unlink()
        (box.path / "systemd" / f"openinterests-mainnet-ssh-keys.{suffix}").unlink()
        (box.path / "state" / f"openinterests-mainnet-ssh-keys.{suffix}").write_text("inactive")
    (box.path / "metc" / "ssh-keys.pin").unlink()
    done = box.run("check")
    assert done.returncode == 0, done.stdout + done.stderr
    assert "ssh-keys.timer not carried by the served release" in done.stdout
    assert "SSH keys: no check in the served release" in done.stdout
    #: ANY OTHER UNIT IT CARRIES STILL REQUIRED
    (box.path / "state" / "openinterests-mainnet-heartbeat.timer").write_text("inactive")
    assert box.run("check").returncode == 1


def test_a_release_older_than_the_keys_check_is_applied_without_it_and_keys_refuses_it(box):
    """`replace`'s way back (relecteur's review of this change): B refused, `apply OLD` must serve 041e683f again — a
    release without the check, whose tree has no ssh_keys.py. Nothing pinned, no keys timer enabled, served."""
    assert box.run("prepare", SHA).returncode == 0
    for suffix in ("service", "timer"):
        (box.path / "srv" / "releases" / SHA / ".mainnet-units" / f"openinterests-mainnet-ssh-keys.{suffix}").unlink()
    box.log.unlink()
    done = box.run("apply", SHA, OI_SSH_ROOT=str(box.path / "sshroot-unread"))
    assert done.returncode == 0, done.stdout + done.stderr
    assert not (box.path / "metc" / "ssh-keys.pin").exists()
    assert not [c for c in box.calls() if "ssh-keys" in c or "ssh_keys" in c]
    assert "SSH keys: no check in the served release" in done.stdout
    #: `keys` UNDER IT pins with this script's own tree (a deliberate change made while it serves), runs nothing
    (box.path / "home" / "scripts").symlink_to(ROOT / "scripts")
    box.log.unlink()
    done = box.run("keys")
    assert done.returncode == 0 and "the served release runs no check" in done.stdout, done.stdout + done.stderr
    assert json.loads((box.path / "metc" / "ssh-keys.pin").read_text())["/root/.ssh/authorized_keys"].startswith("sha256:")
    assert not [c for c in box.calls() if c.startswith("systemctl") and "ssh-keys" in c]
    #: ONLY THE KEYS' CHECK MAY BE ABSENT FROM A RELEASE: any other unit missing is a defect
    (box.path / "srv" / "current" / ".mainnet-units" / "openinterests-mainnet-heartbeat.timer").unlink()
    (box.path / "state" / "openinterests-mainnet-heartbeat.timer").write_text("inactive")
    assert box.run("check").returncode == 1


def test_the_keys_verb_pins_a_deliberate_change_and_runs_the_check_again(box):
    assert box.run("keys").returncode == 1                                   # not applied: nothing to pin for
    assert box.run("prepare", SHA).returncode == 0 and box.run("apply", SHA).returncode == 0
    (box.path / "state" / "openinterests-mainnet-ssh-keys.service").write_text("failed")
    (box.path / "sshroot" / "root" / ".ssh" / "authorized_keys").write_text("ssh-ed25519 AAAAnew vincent\n")
    done = box.run("keys")
    assert done.returncode == 0, done.stdout + done.stderr
    assert "AAAAnew" not in done.stdout + done.stderr
    assert "systemctl reset-failed openinterests-mainnet-ssh-keys.service" in box.changes()
    assert "systemctl start openinterests-mainnet-ssh-keys.service" in box.changes()
    assert box.run("check").returncode == 0


# -- the proof of a commit before Mainnet serves it (CI budget, CADRAGE-r3 §2.1) ----------------------------------------

def _units_state(box):
    """Every Mainnet unit's state as the fake systemctl keeps it, and the release `current` names."""
    state = {p.name: p.read_text() for p in (box.path / "state").iterdir() if p.name.startswith("openinterests-mainnet")}
    current = box.path / "srv" / "current"
    return state, (os.readlink(current) if current.is_symlink() else None)


def _served_a(box):
    """Release A served, read served by `check` (its mark written), the record of A then gone."""
    assert box.run("prepare", SHA).returncode == 0 and box.run("apply", SHA).returncode == 0
    assert box.run("check").returncode == 0
    (box.path / "metc" / "proofs" / f"{SHA}.json").unlink()
    box.log.unlink()


# -- the first verbs, run once a session ------------------------------------------------------------------------------
# 2026-12-06: `prepare A`, `apply A` and `check` open most of this file's tests, 3.4 s each time — about 400 processes of
# the script and its doubles, the same ones. The script runs them once, in a machine of its own; a box in the very state
# that machine was in before a verb is given what the verb left and said, its own path in place of the other's. What
# the script reads beyond the box's files — a lock held by another process, a variable given with the call — runs it.

#: THE FIRST VERBS, in the order a machine meets them
FIRST_VERBS = (("prepare", SHA), ("apply", SHA), ("check",))
#: stands for a box's own path in what is kept of a machine
THE_BOX = "\0THE-BOX\0"
#: the instant `check` marks a release served: the one thing two runs of the first verbs do not share
_INSTANT = re.compile(rb"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ")


def _whole(root, as_root=THE_BOX):
    """Every folder, file and link under a box, by its relative path: its kind, its mode, its content or target — the
    box's own path written `as_root`. Not its dates, nor the code a link leads to outside the box (`frozen_code`,
    written by no test): `test_the_script_never_reads_a_file_s_date`."""
    root = Path(root)
    here, there = str(root).encode(), str(as_root).encode()
    out = {}
    for folder, dirs, files in os.walk(root):
        for name in dirs + files:
            f = Path(folder) / name
            rel = str(f.relative_to(root))
            if f.is_symlink():
                out[rel] = ("link", 0, os.readlink(f).encode().replace(here, there))
            elif f.is_dir():
                out[rel] = ("folder", stat.S_IMODE(f.stat().st_mode), b"")
            else:
                out[rel] = ("file", stat.S_IMODE(f.stat().st_mode), f.read_bytes().replace(here, there))
    return out


def _put_whole(whole, root):
    """What `_whole` read of a machine, written under `root` in place of what is there."""
    import shutil
    root = Path(root)
    here = str(root).encode()
    for child in root.iterdir():
        shutil.rmtree(child) if child.is_dir() and not child.is_symlink() else child.unlink()
    for rel, (kind, mode, content) in whole.items():                             # os.walk: a folder before its content
        f, content = root / rel, content.replace(THE_BOX.encode(), here)
        if kind == "link":
            os.symlink(content.decode(), f)
        elif kind == "folder":
            f.mkdir(mode=0o700)
        else:
            f.write_bytes(content)
            f.chmod(mode)
    for rel, (kind, mode, _) in whole.items():                                   # a folder's mode last: it may forbid writing
        if kind == "folder":
            (root / rel).chmod(mode)


def _lock_held(box):
    """Another process holds the deployment's lock or the landing's: what no file of the box says."""
    import fcntl
    for name in (".deploy.lock", ".landing.lock"):
        lock = box.path / "srv" / name
        if lock.is_file():
            with open(lock, "a") as f:
                try:
                    fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except OSError:
                    return True
    return False


@pytest.fixture(scope="session")
def first_verbs(tmp_path_factory, frozen_code):
    """THE FIRST VERBS, RUN BY THE SCRIPT ONCE A SESSION, in a machine of its own: for each, the machine before it, the
    machine after it, what it returned and said."""
    made = _box_at(tmp_path_factory.mktemp("first-verbs"), frozen_code)
    out = {}
    for verb in FIRST_VERBS:
        before = _whole(made.path)
        done = made.run(*verb)
        assert done.returncode == 0, done.stdout + done.stderr
        out[verb] = (before, _whole(made.path), done.returncode,
                     done.stdout.replace(str(made.path), THE_BOX), done.stderr.replace(str(made.path), THE_BOX))
    return out


def _done_once(box, verb):
    """What the script did of this verb once, given to a box in the same state, no lock held — else None: it runs."""
    before, after, code, said, erred = box.first_verbs()[verb]
    if _lock_held(box) or _whole(box.path) != before:
        return None
    _put_whole(after, box.path)
    here = str(box.path)
    return subprocess.CompletedProcess(verb, code, said.replace(THE_BOX, here), erred.replace(THE_BOX, here))


def _same(whole):
    return {rel: (kind, mode, _INSTANT.sub(b"<instant>", content)) for rel, (kind, mode, content) in whole.items()}


def test_the_first_verbs_given_are_what_the_script_does_in_the_box(box, tmp_path_factory, frozen_code):
    """After each first verb, a box given what the script did once holds, file for file and mode for mode, what the
    script leaves when run in a box — but the instant of the mark « served here » — and says the same."""
    run = _box_at(tmp_path_factory.mktemp("run"), frozen_code)                   # no `first_verbs`: the script, each time
    for verb in FIRST_VERBS:
        ran, given = run.run(*verb), box.run(*verb)
        assert isinstance(ran.args, list) and given.args == verb                 # one ran, the other was given
        assert (given.returncode, given.stdout.replace(str(box.path), "/box"), given.stderr.replace(str(box.path), "/box")) \
            == (ran.returncode, ran.stdout.replace(str(run.path), "/box"), ran.stderr.replace(str(run.path), "/box")), verb
        there, here = _same(_whole(run.path)), _same(_whole(box.path))
        assert sorted(here) == sorted(there), verb
        assert [rel for rel in there if here[rel] != there[rel]] == [], verb
    assert len(there) > 100 and box.run("replace", SHA).returncode == 1          # the script, on the machine given


def test_a_box_not_in_the_state_the_script_met_runs_the_script(box, tmp_path):
    """A file changed, a variable given with the call, a lock held by another process: the verb runs, never given."""
    (box.path / "meminfo").write_text("MemTotal: 984678 kB\nMemAvailable: 409601 kB\n")
    done = box.run("prepare", SHA)
    assert isinstance(done.args, list) and "memory: 400 MiB" in done.stdout
    assert isinstance(box.run("apply", SHA, FAKE_PID="4242").args, list)
    import signal
    held = _box_at(tmp_path / "held", frozen_code=(box.path / "tree" / "src").resolve().parent)
    held.first_verbs = box.first_verbs
    assert held.run("prepare", SHA).args == ("prepare", SHA)
    holder = subprocess.Popen([sys.executable, "-c", "import fcntl, sys, time; f = open(sys.argv[1], 'a'); "
                               "fcntl.flock(f, fcntl.LOCK_EX); print('held', flush=True); time.sleep(60)",
                               str(held.path / "srv" / ".deploy.lock")], stdout=subprocess.PIPE, text=True)
    try:
        assert holder.stdout.readline().strip() == "held"
        done = held.run("apply", SHA)
        assert done.returncode == 1 and "another deployment" in done.stderr, done.stdout + done.stderr
    finally:
        holder.send_signal(signal.SIGKILL)
        holder.wait()


@pytest.mark.parametrize("record", ["absent", "another commit", "a job not green", "no job", "unreadable"])
def test_apply_refuses_a_commit_without_its_proof_record(box, record):
    f = box.path / "metc" / "proofs" / f"{SHA}.json"
    if record == "absent":
        f.unlink()
    elif record == "another commit":
        _record(box.path / "metc", SHA, commit=SHA2)
    elif record == "a job not green":
        _record(box.path / "metc", SHA, jobs={"fast": "success", "browser": "cancelled", "heavy": "success"})
    elif record == "no job":
        _record(box.path / "metc", SHA, jobs={})
    else:
        f.write_text("{not json")
    prepared = box.run("prepare", SHA)
    #: REFUSED BEFORE ANY BUILD (Vincent's objection on 6f1bc041): the record's defect said, no release built
    assert prepared.returncode == 1 and "no proof" in prepared.stderr and "nothing built" in prepared.stderr, (
        prepared.stdout + prepared.stderr)
    assert not (box.path / "srv" / "releases" / SHA).exists()
    box.log.unlink(missing_ok=True)
    done = box.run("apply", SHA)
    assert done.returncode == 1 and "nothing changed" in done.stderr and "REFUSED  proof:" in done.stdout
    assert box.changes() == [] and box.mainnet_units() == [] and not (box.path / "data").exists()


def test_apply_with_its_record_says_the_proof(box):
    done = box.run("prepare", SHA)
    assert done.returncode == 0 and f"ok       proof: record of {SHA[:8]}, run 45872506011" in done.stdout, done.stdout


def test_a_release_read_as_served_is_applied_again_without_a_record(box):
    """Going back to a release really served is never blocked: `check` marked it, its record no longer needed."""
    _served_a(box)
    assert (box.path / "backups" / "served" / SHA).is_file()
    assert box.run("rollback").returncode == 0
    done = box.run("apply", SHA)
    assert done.returncode == 0, done.stdout + done.stderr
    assert "ok       proof: served here" in done.stdout


def test_an_aborted_installation_never_earns_the_served_mark(box):
    """Codex framing review r3-2: the history of attempts (`before.txt*`, written before the installation, kept after a
    failure) proves nothing — the mark is written by `check` alone, on the environment read served."""
    assert box.run("prepare", SHA).returncode == 0
    aborted = box.run("apply", SHA, FAKE_INVALID_IN_PLACE="1")
    assert aborted.returncode == 1 and list((box.path / "backups").glob("before.txt.aborted-*"))
    assert box.run("check").returncode == 0 and "not applied" in box.run("check").stdout
    (box.path / "metc" / "proofs" / f"{SHA}.json").unlink()
    assert not (box.path / "backups" / "served").exists()
    refused = box.run("apply", SHA)
    assert refused.returncode == 1 and "REFUSED  proof:" in refused.stdout
    #: applied and served, but never read by `check`: no mark either
    _record(box.path / "metc", SHA)
    assert box.run("apply", SHA).returncode == 0 and box.run("rollback").returncode == 0
    (box.path / "metc" / "proofs" / f"{SHA}.json").unlink()
    assert not (box.path / "backups" / "served").exists() and box.run("apply", SHA).returncode == 1


def test_check_marks_only_the_release_it_reads_served(box):
    assert box.run("prepare", SHA).returncode == 0 and box.run("apply", SHA).returncode == 0
    (box.path / "state" / "openinterests-mainnet-signer.service").write_text("active")     # a defect read
    assert box.run("check").returncode == 1 and not (box.path / "backups" / "served").exists()
    (box.path / "state" / "openinterests-mainnet-signer.service").write_text("inactive")
    assert box.run("check").returncode == 0
    assert sorted(p.name for p in (box.path / "backups" / "served").iterdir()) == [SHA]


def test_replace_without_a_proof_record_is_refused_and_the_served_release_stays(box):
    _served_a(box)
    before = _units_state(box)
    done = box.run("replace", SHA2)
    assert done.returncode == 1 and "no proof" in done.stderr and f"{SHA[:8]}" in done.stderr, done.stdout + done.stderr
    assert not [c for c in box.changes() if c.startswith(("systemctl", "useradd"))], box.changes()
    assert _units_state(box) == before and len(box.mainnet_units()) == UNITS
    assert box.run("check").returncode == 0


def test_replace_with_trading_open_is_refused_before_anything_stops(box):
    """Codex framing review r3-2: with trading open, `rollback` then `apply` would stop A, refuse B, then refuse A —
    refused before anything is read or stopped; the switch and the GO are Vincent's and stay as they are."""
    _served_a(box)
    _record(box.path / "metc", SHA2)
    (box.path / "metc" / "trading.env").write_text("OI_TRADING=mainnet\n")
    (box.path / "metc" / "go.json").write_text('{"go": "kept"}')
    before = _units_state(box)
    done = box.run("replace", SHA2)
    assert done.returncode == 1 and "trading is open" in done.stderr, done.stdout + done.stderr
    assert box.changes() == [] and _units_state(box) == before
    assert (box.path / "metc" / "trading.env").read_text() == "OI_TRADING=mainnet\n"
    assert (box.path / "metc" / "go.json").read_text() == '{"go": "kept"}'
    assert not (box.path / "srv" / "releases" / SHA2).exists()


def test_replace_with_its_record_serves_the_new_release(box):
    _served_a(box)
    _record(box.path / "metc", SHA2)
    done = box.run("replace", SHA2)
    assert done.returncode == 0, done.stdout + done.stderr
    assert f"replaced: {SHA[:8]} → {SHA2[:8]}" in done.stdout
    assert os.readlink(box.path / "srv" / "current") == str(box.path / "srv" / "releases" / SHA2)
    assert len(box.mainnet_units()) == UNITS and box.run("check").returncode == 0
    calls = box.changes()
    #: IN PLACE (dossier 80): stopped, then started on the new release — never disabled nor its site removed
    assert calls.index("systemctl stop openinterests-mainnet-approval.service") \
        < calls.index("systemctl enable --now openinterests-mainnet-approval.service")
    assert not [c for c in calls if c.startswith("systemctl disable")], calls


# -- the releases kept (incident of 2026-12-21: 90 releases, 23 GB, filled Mainnet's 29 GB disk; Vincent, « Ne garde que
# le minimum ») --------------------------------------------------------------------------------------------------------

OLD1, OLD2 = "d" * 40, "f" * 40


def _older_releases(box):
    rels = box.path / "srv" / "releases"
    for sha in (OLD1, OLD2):
        (rels / sha / ".venv").mkdir(parents=True)
    (rels / f".{OLD1}.partial").mkdir()                  # a build stopped half-way
    (rels / f".{OLD1}.partial.tar").write_text("")
    (rels / "notes").mkdir()                             # not a release's name: never touched
    return rels


def _keeping(box, sha, keep):
    record = box.path / "metc" / "proofs" / f"{sha}.json"
    record.write_text(json.dumps({**json.loads(record.read_text()), "keep": keep}))


def test_a_switch_forward_keeps_the_release_served_the_one_before_and_those_its_record_names(box):
    _served_a(box)
    rels = _older_releases(box)
    _record(box.path / "metc", SHA2)
    OLD3 = "e" * 40
    _keeping(box, SHA2, [OLD2, OLD3, "not-a-sha"])           # OLD3: named, never built here
    done = box.run("replace", SHA2)
    assert done.returncode == 0, done.stdout + done.stderr
    assert sorted(p.name for p in rels.iterdir()) == sorted([SHA, SHA2, OLD2, "notes"])
    assert (f"releases kept: {SHA2[:8]} served, {SHA[:8]} before it, kept for a rollback: {OLD2[:8]}, "
            f"{OLD3[:8]} (absent)") in done.stdout, done.stdout
    #: THE NEXT ONE, NAMING NONE (a full proof's record): the served one and the one before it
    _record(box.path / "metc", SHA3)
    assert box.run("replace", SHA3).returncode == 0
    assert sorted(p.name for p in rels.iterdir()) == sorted([SHA2, SHA3, "notes"])


def test_a_release_is_renamed_before_it_is_removed_so_an_interrupted_removal_never_reads_as_built(box):
    """Adversarial review of #1805, C5: `rm -rf` stopped half-way left a release whose venv and units could still be
    there, read « already built » by `build_release`. Renamed first (one rename), it is never under its name again."""
    _served_a(box)
    rels = box.path / "srv" / "releases"
    (rels / OLD1 / ".venv" / "bin").mkdir(parents=True)
    (rels / OLD1 / ".venv" / "bin" / "python").write_text("")
    (rels / OLD1 / ".mainnet-units").mkdir()
    _record(box.path / "metc", SHA2)
    rm = box.path / "bin" / "rm"
    rm.write_text(f'#!/bin/sh\nfor a in "$@"; do case "$a" in *".{OLD1}.partial"*) exit 1 ;; esac; done\n'
                  f'exec /bin/rm "$@"\n')
    rm.chmod(0o755)
    done = box.run("replace", SHA2)
    assert done.returncode == 0, done.stdout + done.stderr
    names = {p.name for p in rels.iterdir()}
    assert OLD1 not in names and f".{OLD1}.partial" in names, names
    rm.unlink()


def test_build_puts_a_release_in_place_while_another_serves_and_changes_nothing_that_runs(box):
    """Adversarial review of #1805, C4: the swap builds the release it installs before anything is done, a rollback's
    target removed by the prune included."""
    _served_a(box)
    assert box.run("build", SHA2).returncode == 1                                # no proof: refused, nothing built
    assert not (box.path / "srv" / "releases" / SHA2).exists()
    _record(box.path / "metc", SHA2)
    (box.path / "metc" / "trading.env").write_text("OI_TRADING=mainnet\n")       # trading open: built all the same
    done = box.run("build", SHA2)
    assert done.returncode == 0, done.stdout + done.stderr
    assert (box.path / "srv" / "releases" / SHA2 / ".release.json").exists()
    assert _current(box) == _rel(box, SHA) and not [c for c in box.changes() if c.startswith("systemctl")]


def test_a_switch_that_comes_back_or_a_replace_refused_removes_no_release(box):
    _served_a(box)
    rels = _older_releases(box)
    _record(box.path / "metc", SHA2)
    done = box.run("replace", SHA2, FAKE_BROKEN_SHA=SHA2)
    assert done.returncode == 1 and f"{SHA[:8]} served again" in done.stderr, done.stdout + done.stderr
    assert {SHA, SHA2, OLD1, OLD2, f".{OLD1}.partial"} <= {p.name for p in rels.iterdir()}


def test_replace_refused_by_a_precondition_of_the_new_release_stops_nothing(box):
    _served_a(box)
    _record(box.path / "metc", SHA2)
    before = _units_state(box)
    done = box.run("replace", SHA2, FAKE_DNS4="104.21.3.4")
    assert done.returncode == 1 and "still served" in done.stderr and "not this machine" in done.stdout
    assert not [c for c in box.changes() if c.startswith(("systemctl", "useradd"))] and _units_state(box) == before


def test_replace_whose_new_release_fails_once_applied_serves_the_old_one_again(box):
    _served_a(box)
    _record(box.path / "metc", SHA2)
    done = box.run("replace", SHA2, FAKE_BROKEN_SHA=SHA2)
    assert done.returncode == 1 and f"{SHA[:8]} served again" in done.stderr, done.stdout + done.stderr
    assert os.readlink(box.path / "srv" / "current") == str(box.path / "srv" / "releases" / SHA)
    assert len(box.mainnet_units()) == UNITS and box.run("check").returncode == 0


def test_replace_says_mainnet_is_no_longer_served_when_the_old_release_does_not_come_back(box):
    """The state the manual path (`rollback` then `apply`) produces today without saying it: said, an error."""
    _served_a(box)
    _record(box.path / "metc", SHA2)
    #: A GESTURE THAT FAILS IN THE SWITCH TO THE NEW RELEASE, AND ANOTHER IN THE WAY BACK
    done = box.run("replace", SHA2, FAKE_FAIL=f"{SHA2}:3,{SHA}:3")
    assert done.returncode == 3 and "NO LONGER SERVED" in done.stderr, done.stdout + done.stderr


def test_replace_needs_a_release_served_and_another_commit(box):
    _record(box.path / "metc", SHA2)
    done = box.run("replace", SHA2)
    assert done.returncode == 1 and "not applied" in done.stderr
    _served_a(box)
    _record(box.path / "metc", SHA)
    assert "already the served release" in box.run("replace", SHA).stderr
    assert box.run("replace", "main").returncode == 1


# -- a local record, for a diff that touches no capital path (the fast lane of the lighter circuit, Vincent 2026-12-15:
# « Tu peux tout mettre en place maintenant. ») -------------------------------------------------------------------------

TREE2 = "e" * 40


def _local_record(metc, sha, tree=TREE2):
    """THE LOCAL RECORD, AS `scripts/deliver.py` WRITES IT: the merge commit and its tree, no run."""
    (metc / "proofs").mkdir(exist_ok=True)
    (metc / "proofs" / f"{sha}.json").write_text(json.dumps({"commit": sha, "workflow": "local", "tree": tree}))


def test_replace_accepts_a_local_record_whose_tree_matches_and_whose_diff_spares_the_capital(box):
    _served_a(box)
    _local_record(box.path / "metc", SHA2)
    done = box.run("replace", SHA2, FAKE_TREE_OF=TREE2,
                   FAKE_DIFF="src/openinterests/app/home_page.py\\nsrc/openinterests/app/web.py\\n"
                             "scripts/daily_digest.py\\ndocs/PILOTAGE.md\\ntests/test_x.py\\n")
    assert done.returncode == 0, done.stdout + done.stderr
    assert f"ok       proof: local record of {SHA2[:8]}, tree {TREE2[:12]}" in done.stdout
    assert os.readlink(box.path / "srv" / "current") == str(box.path / "srv" / "releases" / SHA2)


@pytest.mark.parametrize("more, why", [
    ({"FAKE_TREE_OF": "f" * 40, "FAKE_DIFF": "docs/x.md\\n"}, "a full proof (browser-nightly.yml) is required"),
    ({"FAKE_TREE_OF": TREE2, "FAKE_DIFF": "docs/x.md\\nsrc/openinterests/orders/place.py\\n"},
     "changes capital paths listed in deploy/capital-paths.txt (src/openinterests/orders/place.py"),
    ({"FAKE_TREE_OF": TREE2, "FAKE_DIFF": "deploy/mainnet-env.sh\\n"}, "(deploy/mainnet-env.sh"),
    ({"FAKE_TREE_OF": TREE2, "FAKE_DIFF": "deploy/capital-paths.txt\\n"}, "(deploy/capital-paths.txt"),
    #: THE SECURITY REVIEW OF THE CIRCUIT (2026-12-15): what the machines' services run and read, and a new module
    ({"FAKE_TREE_OF": TREE2, "FAKE_DIFF": "scripts/machine/x.py\\n"}, "(scripts/machine/x.py"),
    ({"FAKE_TREE_OF": TREE2, "FAKE_DIFF": "pyproject.toml\\n"}, "(pyproject.toml"),
    ({"FAKE_TREE_OF": TREE2, "FAKE_DIFF": "deploy/openinterests-paper.service\\n"}, "(deploy/openinterests-paper"),
    ({"FAKE_TREE_OF": TREE2, "FAKE_DIFF": "docs/strategies/configs/1.json\\n"}, "(docs/strategies/configs/1.json"),
    ({"FAKE_TREE_OF": TREE2, "FAKE_DIFF": "src/openinterests/new/x.py\\n", "FAKE_ADDED": "src/openinterests/new/x.py\\n"},
     "adds files under src/ (src/openinterests/new/x.py"),
    ({"FAKE_TREE_OF": TREE2, "FAKE_DIFF": "src/openinterests/app/web_decide.py\\nsrc/openinterests/new/x.py\\n"},
     "(src/openinterests/app/web_decide.py"),
    ({"FAKE_TREE_OF": TREE2, "FAKE_DIFF": "docs/x.md\\n", "FAKE_NO_LIST": "1"}, "lists no capital path"),
    ({"FAKE_TREE_OF": TREE2, "FAKE_DIFF": "docs/x.md\\n", "FAKE_NOT_DESCENDANT": "1"}, "does not descend from the served"),
])
def test_replace_refuses_a_local_record_whose_tree_differs_or_whose_diff_touches_the_capital(box, more, why):
    _served_a(box)
    _local_record(box.path / "metc", SHA2)
    before = _units_state(box)
    done = box.run("replace", SHA2, **more)
    assert done.returncode == 1 and "no proof" in done.stderr and why in done.stderr, done.stdout + done.stderr
    assert "full proof" in done.stderr
    assert not [c for c in box.changes() if c.startswith(("systemctl", "useradd"))] and _units_state(box) == before


def test_after_a_rollback_no_local_record_holds_until_a_full_proof_is_green_on_the_release_served(box):
    """Review 1 of the lighter circuit (2026-12-15): the rollback's swap (`mainnet-swap.sh <sha> --rollback`) writes
    `rolled-back <the release undone>` first; `local_holds` refuses while the mark exists; `check` removes it only when
    the release served has its full proof recorded — never on a local record."""
    _served_a(box)
    done = box.run("rolled-back", SHA2)
    assert done.returncode == 0, done.stdout + done.stderr
    mark = box.path / "backups" / "rolled-back"
    assert mark.read_text().startswith(f"sha={SHA2}\nat=")
    _local_record(box.path / "metc", SHA2)
    done = box.run("replace", SHA2, FAKE_TREE_OF=TREE2, FAKE_DIFF="docs/x.md\n")
    assert done.returncode == 1 and "a fast delivery was rolled back here" in done.stderr, done.stdout + done.stderr
    #: CHECK ON A RELEASE SERVED WITHOUT ITS FULL PROOF (A's record removed): THE MARK STAYS
    assert box.run("check").returncode == 0 and mark.exists()
    #: A FULL PROOF RECORDED WITH THE QUARANTINE APPLIED (review 2 of the circuit): THE MARK STAYS
    _record(box.path / "metc", SHA)
    assert box.run("check").returncode == 0 and mark.exists()
    #: A FULL PROOF THAT PLAYED EVERY TEST, FOR THE RELEASE SERVED: THE NEXT CHECK REMOVES IT
    rec = box.path / "metc" / "proofs" / f"{SHA}.json"
    rec.write_text(json.dumps({**json.loads(rec.read_text()), "quarantine": "played"}))
    assert box.run("check").returncode == 0 and not mark.exists()
    assert box.run("rolled-back", "abc").returncode == 1


def test_a_local_record_without_a_release_served_is_refused(box):
    _local_record(box.path / "metc", SHA)
    done = box.run("prepare", SHA, FAKE_TREE_OF=TREE2)
    assert done.returncode == 1 and "no release served here" in done.stderr, done.stdout + done.stderr
    assert not (box.path / "srv" / "releases" / SHA).exists()


@pytest.mark.parametrize("verb", [("replace", SHA2), ("apply", SHA2), ("rollback",), ("check",), ("landing", SHA2),
                                  ("prepare", SHA2), ("site", SHA2)])
def test_one_deployment_at_a_time_every_verb_refused_while_another_holds_it(box, verb):
    """Codex adversarial review of b1f2abc4 (high): two replacements both read A; the first serves B, the second rolls B
    back and, its candidate refused, restores A — undoing B in silence. One lock for every verb, taken before anything is
    read, held to the end (the kernel releases it however a holder ends); a replacement's own steps inherit it."""
    import signal
    _served_a(box)
    _record(box.path / "metc", SHA2)
    before = _units_state(box)
    lock = box.path / "srv" / ".deploy.lock"
    holder = subprocess.Popen([sys.executable, "-c", "import fcntl, sys, time; f = open(sys.argv[1], 'a'); "
                               "fcntl.flock(f, fcntl.LOCK_EX); print('held', flush=True); time.sleep(60)", str(lock)],
                              stdout=subprocess.PIPE, text=True)
    try:
        assert holder.stdout.readline().strip() == "held"
        done = box.run(*verb)
        assert done.returncode == 1 and "another deployment" in done.stderr, done.stdout + done.stderr
        assert not [c for c in box.changes() if c.startswith(("systemctl", "useradd"))], box.changes()
        assert _units_state(box) == before and not (box.path / "srv" / "releases" / SHA2).exists()
    finally:
        holder.send_signal(signal.SIGKILL)
        holder.wait()
    done = box.run("replace", SHA2)
    assert done.returncode == 0, done.stdout + done.stderr                  # its own rollback and apply inherit it


# -- replacing in place, without taking the site away (dossier 80, « une mise en production Mainnet sans couper le
# site »): `replace` keeps its reads; then a child `switch <sha>` stops the permanent services, installs the new release's
# units, renames `current`, reloads systemd, starts them and checks — never `rollback` then `apply` ----------------------

PERM = ("approval", "strategy-editor", "dashboard")
JOB = "openinterests-mainnet-markets-facts.service"
#: THE LAST CALL OF `check_env` (its memory line): the check ran to its end
CHECKED = "systemctl show -p MemoryCurrent --value openinterests-mainnet.slice"


def _rel(box, sha):
    return str(box.path / "srv" / "releases" / sha)


def _current(box):
    return os.readlink(box.path / "srv" / "current")


def _before(box):
    return (box.path / "backups" / "before.txt").read_text().splitlines()


def _with_a_site_of_its_own(box):
    """The next release's site differs from A's by a line: which one Caddy would read is told at every call."""
    f = box.path / "tree" / "deploy" / "mainnet" / "mainnet.caddy"
    f.write_text(f.read_text() + "# the next release's site\n")


def _sites(box):
    """The site read at each call of systemctl and caddy: its SHA-256, or `absent`."""
    f = box.path / "sites.log"
    seen = f.read_bytes().split(SITE_END)[:-1] if f.exists() else []
    return ["absent" if site == b"absent" else _hash_of(site) for site in seen]


def _hash_of(content):
    import hashlib
    return hashlib.sha256(content).hexdigest()


def _hash(path):
    return _hash_of(Path(path).read_bytes())


def _served_as_checked(box, sha):
    """What `check_env` passed leaves, read without running anything: `current` and before.txt name the release, no
    switch pending, its units and its site installed, its three services active."""
    assert _current(box) == _rel(box, sha)
    lines = _before(box)
    assert f"sha={sha}" in lines and not [x for x in lines if x.startswith("switching=")], lines
    rendered = Path(_rel(box, sha)) / ".mainnet-units"
    for f in rendered.iterdir():
        assert (box.path / "systemd" / f.name).read_bytes() == f.read_bytes(), f.name
    assert box.mainnet_units() == sorted(f.name for f in rendered.iterdir())
    assert _hash(box.path / "caddy" / "oi" / "mainnet.caddy") == _hash(Path(_rel(box, sha)) / "deploy" / "mainnet" / "mainnet.caddy")
    for u in PERM:
        assert (box.path / "state" / f"openinterests-mainnet-{u}.service").read_text() == "active", u


def test_replace_never_takes_the_site_away_whatever_happens_its_content_the_old_release_s_or_the_new_one_s(box):
    """Dossier 80, §6, the first criterion: 3 min 45 without the site on 2026-11-30 (`rollback` removed it, then waited
    twice 75 s). At every call of systemctl and caddy, the site is there, A's or B's — a refusal by validation, a
    new release failing its check, a replacement and the way back."""
    _served_a(box)
    _record(box.path / "metc", SHA2)
    _with_a_site_of_its_own(box)
    (box.path / "sites.log").unlink(missing_ok=True)
    refused = box.run("replace", SHA2, FAKE_INVALID="1")                         # refused by `replace`'s own reads
    assert refused.returncode == 1 and "still served" in refused.stderr, refused.stdout + refused.stderr
    refused = box.run("replace", SHA2, FAKE_INVALID_FROM="2")                    # by the switch's own validation
    assert refused.returncode == 1, refused.stdout + refused.stderr
    assert f"rename {_rel(box, SHA2)}" not in "\n".join(box.calls())
    _served_as_checked(box, SHA)
    back = box.run("replace", SHA2, FAKE_BROKEN_SHA=SHA2)                        # B installed, its check fails
    assert back.returncode == 1 and f"{SHA[:8]} served again" in back.stderr, back.stdout + back.stderr
    _served_as_checked(box, SHA)
    done = box.run("replace", SHA2)
    assert done.returncode == 0, done.stdout + done.stderr
    _served_as_checked(box, SHA2)
    again = box.run("replace", SHA)                                              # A, read served before: its way back
    assert again.returncode == 0, again.stdout + again.stderr
    _served_as_checked(box, SHA)
    a = _hash(Path(_rel(box, SHA)) / "deploy" / "mainnet" / "mainnet.caddy")
    b = _hash(Path(_rel(box, SHA2)) / "deploy" / "mainnet" / "mainnet.caddy")
    seen = _sites(box)
    assert a != b and seen and set(seen) <= {a, b}, sorted(set(seen) - {a, b})
    assert a in seen and b in seen


def _order_of_a_switch(segment, box, sha):
    """The permanent services stopped, then `current` renamed to <sha>, then systemd reloaded, then the services
    started, then the check: no process of the release left runs when `current` names the other one, none starts on
    the definitions of the other one (dossier 80, constats 2 and 4)."""
    rename = segment.index(f"rename {_rel(box, sha)} {box.path / 'srv' / 'current'}")
    reload = segment.index("systemctl daemon-reload", rename)
    for u in PERM:
        unit = f"openinterests-mainnet-{u}.service"
        stop = segment.index(f"systemctl stop {unit}")
        assert stop < rename, (u, segment)
        starts = [i for i, c in enumerate(segment) if unit in c and c.split()[1] in ("start", "restart", "enable")
                  and ("--now" in c or c.split()[1] != "enable")]
        assert starts and min(i for i in starts if i > stop) > reload, (u, segment)
        assert not [i for i in starts if stop < i < reload], (u, segment)
    started = max(segment.index(f"systemctl enable --now openinterests-mainnet-{u}.service", reload) for u in PERM)
    assert segment.index(CHECKED, started) > started


def test_a_switch_stops_renames_reloads_starts_then_checks_to_the_new_release_and_on_the_way_back(box):
    _served_a(box)
    _record(box.path / "metc", SHA2)
    done = box.run("replace", SHA2, FAKE_BROKEN_SHA=SHA2)
    assert done.returncode == 1 and f"{SHA[:8]} served again" in done.stderr, done.stdout + done.stderr
    calls = box.calls()
    current = str(box.path / "srv" / "current")
    first_check = calls.index(CHECKED)                                           # replace's read of A, served
    to_b = calls.index(f"rename {_rel(box, SHA2)} {current}")
    b_checked = calls.index(CHECKED, to_b)
    to_a = calls.index(f"rename {_rel(box, SHA)} {current}", b_checked)
    _order_of_a_switch(calls[first_check + 1:b_checked + 1], box, SHA2)
    _order_of_a_switch(calls[b_checked + 1:], box, SHA)
    assert to_a > b_checked
    _served_as_checked(box, SHA)


def test_a_switch_sets_each_permanent_service_s_start_count_back_before_starting_it_forward_and_back(box):
    """Incident of 2026-12-17, 13:17 UTC: the swap's restarts and the switch's starts counted against the approval
    service's start limit (3 in 600 s), and the way back to the release kept was refused for the count. Each start a
    switch makes is its own gesture: `reset-failed` before it (systemctl(1): « use this command to make it startable
    again »), forward and on the way back."""
    _served_a(box)
    _record(box.path / "metc", SHA2)
    done = box.run("replace", SHA2, FAKE_BROKEN_SHA=SHA2)
    assert done.returncode == 1, done.stdout + done.stderr
    calls = box.calls()
    for u in PERM:
        unit = f"openinterests-mainnet-{u}.service"
        starts = [i for i, c in enumerate(calls) if c == f"systemctl enable --now {unit}"]
        assert len(starts) == 2, (u, calls)                                    # forward, then back
        for at in starts:
            stop = max(i for i, c in enumerate(calls[:at]) if c == f"systemctl stop {unit}")
            assert f"systemctl reset-failed {unit}" in calls[stop + 1:at], (u, calls[stop:at + 1])
    #: EVERY UNIT A SWITCH STARTS (adversarial review: the hypotheses admin, 5 in 600 s, would have refused next; its
    #: triggers since the engine left Mainnet, 2026-12-18)
    enables = [(i, c.split()[-1]) for i, c in enumerate(calls) if c.startswith("systemctl enable --now ")]
    assert any(u.endswith("spotting.timer") for _, u in enables), enables
    for at, unit in enables:
        assert calls[at - 1] == f"systemctl reset-failed {unit}", calls[at - 2:at + 1]


HL_FLOW = "openinterests-mainnet-hl-flow.service"


@pytest.mark.parametrize("unit", [HL_FLOW, "openinterests-mainnet-stop-watch.service"])
@pytest.mark.parametrize("state", ["activating", "failed"])
def test_the_flow_collector_never_refuses_a_switch_nor_its_check_and_is_started_again_best_effort(box, state, unit):
    """The risk the adversarial review of 3f0fea0a named (« caught in its daily restart, could end a swap with trading
    closed »): the collector in its daily restart (`activating`) or failed, then its start refused — `check` reads A
    served, the switch to B ends 0 and checked, the collector stopped before `current` names B (its hour resumed by its
    next start, `market.hl_flow`), started after B's permanent services, its start count set back first, its refusal
    said; the swap names no collector; a rollback disables it with the rest."""
    _served_a(box)
    (box.path / "state" / unit).write_text(state)
    assert box.run("check").returncode == 0
    _record(box.path / "metc", SHA2)
    done = box.run("replace", SHA2, FAKE_START_FAILS=unit)
    assert done.returncode == 0, done.stdout + done.stderr
    _served_as_checked(box, SHA2)
    assert f"{unit} not started" in done.stdout, done.stdout
    calls = box.calls()
    rename = calls.index(f"rename {_rel(box, SHA2)} {box.path / 'srv' / 'current'}")
    if state == "activating":
        assert calls.index(f"systemctl stop {unit}") < rename
    start = calls.index(f"systemctl enable --now {unit}", rename)
    assert calls[start - 1] == f"systemctl reset-failed {unit}"
    assert start > calls.index("systemctl enable --now openinterests-mainnet-approval.service", rename)
    assert (box.path / "state" / unit).read_text() == "failed"
    #: SAID BY `check`, NEVER A FAILURE (adversarial review of b4bb2335)
    checked = box.run("check")
    assert checked.returncode == 0 and f"warning: {unit} failed" in checked.stdout, checked.stdout
    assert unit.removeprefix("openinterests-mainnet-").split(".")[0] not in (DEPLOY / "mainnet-swap.sh").read_text()
    assert box.run("rollback").returncode == 0 and f"systemctl disable --now {unit}" in box.calls()


@pytest.mark.parametrize("refused", ["", HL_FLOW])
def test_a_switch_refused_after_stopping_the_jobs_starts_the_collector_again_its_exit_unchanged(box, refused):
    """Adversarial review of b4bb2335: the refusal « a job of the served release did not stop » started its triggers
    again, never the collector it had stopped with the jobs — left inactive, unsaid. Started again, best effort: its
    start refused changes nothing of the exit (1, A intact)."""
    _served_a(box)
    _record(box.path / "metc", SHA2)
    (box.path / "state" / JOB).write_text("activating")
    done = box.run("replace", SHA2, FAKE_STUCK=JOB, FAKE_START_FAILS=refused)
    assert done.returncode == 1 and "did not stop" in done.stderr and "still served" in done.stderr, done.stderr
    calls = box.calls()
    stop = calls.index(f"systemctl stop {HL_FLOW}")
    assert calls.index(f"systemctl start {HL_FLOW}", stop) > stop
    assert (box.path / "state" / HL_FLOW).read_text() == ("failed" if refused else "active")


def test_a_way_back_that_fails_after_stopping_the_jobs_starts_the_collector_again(box):
    """The same for every exit of a switch past its jobs stopped: B failing its check, the way back refused by B's job
    that does not stop (exit 4, `replace` 3) — the collector `current` has installed started again, best effort."""
    _served_a(box)
    _record(box.path / "metc", SHA2)
    done = box.run("replace", SHA2, FAKE_BROKEN_SHA=SHA2, FAKE_TRIGGER_JOB="markets-facts", FAKE_STUCK=JOB)
    assert done.returncode == 3 and "NO LONGER SERVED" in done.stderr, done.stdout + done.stderr
    calls = box.calls()
    last_stop = max(i for i, c in enumerate(calls) if c == f"systemctl stop {HL_FLOW}")
    assert f"systemctl start {HL_FLOW}" in calls[last_stop:], calls[last_stop:]
    assert (box.path / "state" / HL_FLOW).read_text() == "active"


@pytest.mark.parametrize("busy", ["activating", "deactivating", "active"])
def test_a_job_of_the_served_release_still_running_is_stopped_before_any_gesture_of_the_new_one(box, busy):
    """Dossier 80, constat 4, and the machine read on 2026-11-30 (a facts pass from :50 to :43 the next hour, a capture
    of 71 s every 5 min, a paper run each minute): a job running refused ~90 % of the hour. As `rollback` always did,
    A's triggers stopped, then every job of A stopped — before any gesture of B: no process of A runs when `current`
    names B, held by the stop, not by a refusal."""
    _served_a(box)
    _record(box.path / "metc", SHA2)
    (box.path / "state" / JOB).write_text(busy)
    done = box.run("replace", SHA2)
    assert done.returncode == 0, done.stdout + done.stderr
    calls = box.calls()
    stop = calls.index(f"systemctl stop {JOB}")
    assert calls.index("systemctl stop openinterests-mainnet-markets-facts.timer") < stop
    first_of_b = min(i for i, c in enumerate(calls) if c.startswith(("rename", "systemctl daemon-reload"))
                     or c == "systemctl stop openinterests-mainnet-approval.service")
    assert stop < first_of_b, calls
    _served_as_checked(box, SHA2)


def test_a_job_of_the_served_release_that_does_not_stop_refuses_with_nothing_of_the_new_one_done(box):
    """Stopped and still running: A's triggers started again, the switch refused before any gesture of B (exit 1, A
    intact), the marker erased."""
    _served_a(box)
    _record(box.path / "metc", SHA2)
    units_before = {p.name: p.read_bytes() for p in (box.path / "systemd").iterdir() if p.is_file()}
    (box.path / "state" / JOB).write_text("activating")
    done = box.run("replace", SHA2, FAKE_STUCK=JOB)
    assert done.returncode == 1 and "did not stop" in done.stdout + done.stderr, done.stdout + done.stderr
    assert "still served" in done.stderr
    calls = box.calls()
    assert f"systemctl stop {JOB}" in calls
    assert not [c for c in calls if c.startswith(("rename", "systemctl daemon-reload", "systemctl enable"))], calls
    for u in PERM:
        assert f"systemctl stop openinterests-mainnet-{u}.service" not in calls
    assert calls.index("systemctl start openinterests-mainnet-paper.timer") \
        > calls.index("systemctl stop openinterests-mainnet-paper.timer")
    assert (box.path / "state" / "openinterests-mainnet-paper.timer").read_text() == "active"
    assert {p.name: p.read_bytes() for p in (box.path / "systemd").iterdir() if p.is_file()} == units_before
    assert _current(box) == _rel(box, SHA) and not [x for x in _before(box) if x.startswith("switching=")]


def test_check_refuses_a_unit_that_is_not_the_served_release_s(box):
    """Dossier 80, constat 3: the units installed compared, byte for byte, to those of the release `current` names, and
    any openinterests-mainnet unit it does not carry refused — a unit of B left installed with `current` on A."""
    assert box.run("prepare", SHA).returncode == 0 and box.run("apply", SHA).returncode == 0
    assert box.run("check").returncode == 0
    foreign = box.path / "systemd" / "openinterests-mainnet-newjob.timer"
    foreign.write_text("[Timer]\nOnCalendar=hourly\n")
    done = box.run("check")
    assert done.returncode == 1 and "openinterests-mainnet-newjob.timer" in done.stdout, done.stdout
    foreign.unlink()
    assert box.run("check").returncode == 0
    f = box.path / "systemd" / "openinterests-mainnet-approval.service"
    f.write_text(f.read_text() + "# the next release's\n")
    done = box.run("check")
    assert done.returncode == 1 and "openinterests-mainnet-approval.service" in done.stdout, done.stdout


def test_the_next_switch_disables_stops_and_removes_the_builder_scan_a_former_release_installed(box):
    """Framing 91, lot 4: the Builder's « Scan now » leaves Mainnet's units. A release served before it installed
    `openinterests-mainnet-strategies-scan.path` and `.service`, the path active: the switch to a release that does
    not carry them disables and stops each, clears its failed state and removes its file; nothing starts them again."""
    _served_a(box)
    units, state = box.path / "systemd", box.path / "state"
    for u in ("strategies-scan.path", "strategies-scan.service"):
        #: A'S OWN, AS A RELEASE BEFORE THIS CHANGE RENDERED AND INSTALLED THEM
        for d in (units, Path(_rel(box, SHA)) / ".mainnet-units"):
            (d / f"openinterests-mainnet-{u}").write_text("[Unit]\n# a former release's\n")
    (state / "openinterests-mainnet-strategies-scan.path").write_text("active")
    _record(box.path / "metc", SHA2)
    done = box.run("replace", SHA2)
    assert done.returncode == 0, done.stdout + done.stderr
    calls = box.calls()
    for u in ("strategies-scan.path", "strategies-scan.service"):
        assert f"systemctl disable --now openinterests-mainnet-{u}" in calls, u
        assert not (units / f"openinterests-mainnet-{u}").exists(), u
        assert not [c for c in calls if c.startswith(("systemctl enable", "systemctl start")) and "strategies-scan" in c]
    assert len(box.mainnet_units()) == UNITS and box.run("check").returncode == 0


def _served_a_with_the_builder_scan(box):
    """Release A served, as Mainnet is before framing 91's lot 4: A renders the Builder's scan units, installed, the
    path active (enabled by A's own `STARTED`)."""
    _served_a(box)
    for u in ("strategies-scan.path", "strategies-scan.service"):
        for d in (box.path / "systemd", Path(_rel(box, SHA)) / ".mainnet-units"):
            (d / f"openinterests-mainnet-{u}").write_text("[Unit]\n# a former release's\n")
    (box.path / "state" / "openinterests-mainnet-strategies-scan.path").write_text("active")
    assert box.run("check").returncode == 0
    box.log.unlink()


def test_rollback_disables_and_stops_every_trigger_of_a_release_older_than_the_script(box):
    """Adversarial review of bcdd23cb, 1: `rollback` of a release that carries the scan path `STARTED` no longer names
    — Mainnet before the switch, or after a swap that ended with the clone already forward — disables and stops it
    with every trigger the release carries, then removes everything; never « did not stop » on every try."""
    _served_a_with_the_builder_scan(box)
    done = box.run("rollback")
    assert done.returncode == 0, done.stdout + done.stderr
    assert "systemctl disable --now openinterests-mainnet-strategies-scan.path" in box.calls()
    assert box.mainnet_units() == []


def test_a_way_back_to_a_release_older_than_the_script_leaves_its_scan_path_disabled(box):
    """Adversarial review of bcdd23cb, 2: a forward switch that ends before installing B (a permanent service that does
    not stop) only stopped A's scan path; the way back to A installs it, never started — and disabled, so that no
    boot starts it again."""
    _served_a_with_the_builder_scan(box)
    _record(box.path / "metc", SHA2)
    box.run("prepare", SHA2)                                         # B built (its ports, A's, refuse the rest)
    box.log.unlink()
    stuck = box.run("switch", SHA2, FAKE_STUCK="openinterests-mainnet-approval.service")
    assert stuck.returncode not in (0, 1), stuck.stdout + stuck.stderr
    calls = box.calls()
    assert "systemctl stop openinterests-mainnet-strategies-scan.path" in calls
    assert not [c for c in calls if c.startswith("rename") and str(Path(_rel(box, SHA2))) in c]   # B never installed
    box.log.unlink()
    back = box.run("switch", SHA, "back")
    assert back.returncode == 0, back.stdout + back.stderr
    calls = box.calls()
    assert "systemctl disable --now openinterests-mainnet-strategies-scan.path" in calls
    assert not [c for c in calls if c.startswith(("systemctl enable", "systemctl start")) and "strategies-scan" in c]
    assert (box.path / "systemd" / "openinterests-mainnet-strategies-scan.path").exists()      # A's, installed


def test_an_interrupted_switch_is_never_marked_served_and_the_next_replace_takes_it_back_to_the_kept_release(box):
    """Dossier 80, constat 3: before.txt says `switching=<sha>` before any gesture of the switch, and loses it only once
    the check passed. A switch interrupted (killed, the machine rebooted) is never read served by `check`; the next
    `replace` first takes the machine back to the release kept and marked, then goes on."""
    _served_a(box)
    mark = box.path / "backups" / "served" / SHA
    mark.write_text("the mark of the first check\n")
    before = box.path / "backups" / "before.txt"
    before.write_text(before.read_text() + f"switching={SHA2}\n")
    done = box.run("check")
    assert done.returncode == 1 and "switching" in done.stdout + done.stderr, done.stdout + done.stderr
    assert mark.read_text() == "the mark of the first check\n"
    _record(box.path / "metc", SHA2)
    done = box.run("replace", SHA2)
    assert done.returncode == 0, done.stdout + done.stderr
    calls = box.calls()
    assert calls.index(f"rename {_rel(box, SHA)} {box.path / 'srv' / 'current'}") \
        < calls.index(f"rename {_rel(box, SHA2)} {box.path / 'srv' / 'current'}")
    _served_as_checked(box, SHA2)


def test_a_permanent_service_that_falls_after_the_switch_is_never_read_served(box):
    """Dossier 80, constat 6: active at one read, restarted the next — each permanent service read active, then the same
    process (MainPID, NRestarts) read again: a new process refuses the new release, the old one served again."""
    _served_a(box)
    _record(box.path / "metc", SHA2)
    done = box.run("replace", SHA2, FAKE_RESTARTING_SHA=SHA2)
    assert done.returncode == 1 and f"{SHA[:8]} served again" in done.stderr, done.stdout + done.stderr
    assert "restarted" in done.stdout + done.stderr
    _served_as_checked(box, SHA)


#: THE GESTURES OF THE SWITCH TO B, counted by a run that fails none (`test_the_switch_has_the_gestures_the_per_gesture_test_covers`):
#: one test per gesture instead of one loop of them (lot D, 2026-12-06: the loop alone took 282 to 351 s of the proof's part 1,
#: on one worker; each gesture is now its own test, spread by `--shard` and played in parallel)
GESTURES = 75                   # 48 until the Builder's scan path left Mainnet (framing 91, lot 4), 46, then 48 with
#: spotting's service and timer installed (epic-spotting-notifications, S1), 50 with its day counters' (S3), then 63
#: with each unit's start count set back before its start (incident of 2026-12-17, 13:17 UTC), 57 once the engine's
#: timer and Admin were no longer stopped and started (2026-12-18), 60 with the pre-order review's night (AD-81), 63 with
#: Hyperliquid's flow collector stopped, its count set back and started (AD-117) — its own two never a refusal —, 66 with
#: the disk's watch timer stopped, its count set back and started (incident of 2026-12-21), 69 with the OI levels' pull
#: timer's (study 102-oi-levels, slice 1), 72 with « Trending »'s scan's (framing 109-spotting), 75 with the stop watch
#: stopped, its count set back and started (framing 111-raise-stop) — as the flow collector's, its own never a refusal


def test_the_switch_has_the_gestures_the_per_gesture_test_covers(box):
    """A gesture added to or removed from the switch changes the count: this test says so, and the constant above is the
    one thing to change — never a gesture left out of the failure test."""
    _served_a(box)
    _record(box.path / "metc", SHA2)
    dry = box.run("replace", SHA2, FAKE_FAIL=f"{SHA2}:0")                         # counts the gestures, fails none
    assert dry.returncode == 0, dry.stdout + dry.stderr
    assert int((box.path / "state" / f"fail-{SHA2}").read_text()) == GESTURES
    #: the guard of the old loop (`1 in outcomes`): a failure injected really fails the switch, back on A
    assert box.run("replace", SHA).returncode == 0
    (box.path / "state" / f"fail-{SHA2}").unlink()
    assert box.run("replace", SHA2, FAKE_FAIL=f"{SHA2}:1").returncode == 1


@pytest.mark.parametrize("gesture", range(1, GESTURES + 1))
def test_a_failure_at_any_gesture_of_the_switch_ends_served_and_checked_or_says_no_longer_served(box, gesture):
    """Dossier 80, §4, the rule of the exits (revue adverse, constat 1): past the first gesture of B, `replace` never exits
    0 or 1 without a check passed on the release `current` names — 0 on B, 1 on A, else 3 (the swap leaves trading
    closed). A failure injected at this gesture of the switch to B: systemctl, install, or a rename."""
    _served_a(box)
    _record(box.path / "metc", SHA2)
    (box.path / "sites.log").unlink(missing_ok=True)
    done = box.run("replace", SHA2, FAKE_FAIL=f"{SHA2}:{gesture}")
    assert done.returncode in (0, 1, 3), (gesture, done.stdout + done.stderr)
    if done.returncode == 3:
        assert "NO LONGER SERVED" in done.stderr, (gesture, done.stderr)
        assert box.run("replace", SHA).returncode in (0, 1)                       # taken back to A by the next one
        _served_as_checked(box, SHA)
    else:
        _served_as_checked(box, SHA2 if done.returncode == 0 else SHA)
        if done.returncode == 0:
            assert box.run("replace", SHA).returncode == 0
    assert "absent" not in _sites(box)


def test_the_app_s_proxy_holds_a_request_through_a_restart_and_never_replays_one():
    """Dossier 80: while the three services restart, Caddy retries the app instead of answering 502 — and only a request
    never sent (no `lb_retry_match`, no `lb_retries`: a POST already transmitted is never replayed on another
    version). The app's host only: the signer and the landing unchanged."""
    text = (MAINNET / "mainnet.caddy").read_text()
    app = _snippet(text, "oi_app_open")
    assert "\t\treverse_proxy 127.0.0.1:{args[0]} {\n\t\t\tlb_try_duration 20s\n\t\t\tlb_try_interval 250ms\n\t\t}" in app
    code = "\n".join(x for x in text.splitlines() if not x.lstrip().startswith("#"))
    assert "lb_retry_match" not in code and "lb_retries" not in code
    assert code.count("lb_try_duration") == 1 and code.count("lb_try_interval") == 1


# -- after the adversarial review of e41e788d (dossier 80, §10): the way back stops what the abandoned release started,
# the marker kept until a check passes, `replace` holding the rule of the exits itself, Testnet restarted ----------------


def test_the_way_back_stops_the_jobs_the_abandoned_release_started_and_serves_the_kept_one(box):
    """Constat 1 of the second review: B's triggers started, B's facts pass running, B failing its check — the way back
    read B's job as A's and refused, the machine left on B unchecked. Back to A, the abandoned release's jobs are stopped,
    never a refusal."""
    _served_a(box)
    _record(box.path / "metc", SHA2)
    done = box.run("replace", SHA2, FAKE_BROKEN_SHA=SHA2, FAKE_TRIGGER_JOB="markets-facts")
    assert done.returncode == 1 and f"{SHA[:8]} served again" in done.stderr, done.stdout + done.stderr
    calls = box.calls()
    to_b = calls.index(f"rename {_rel(box, SHA2)} {box.path / 'srv' / 'current'}")
    started = calls.index("systemctl enable --now openinterests-mainnet-markets-facts.timer", to_b)
    assert calls.index(f"systemctl stop {JOB}", started) < calls.index(f"rename {_rel(box, SHA)} {box.path / 'srv' / 'current'}", started)
    _served_as_checked(box, SHA)


def test_a_job_of_the_abandoned_release_that_does_not_stop_leaves_mainnet_unserved_and_its_marker_kept(box):
    _served_a(box)
    _record(box.path / "metc", SHA2)
    done = box.run("replace", SHA2, FAKE_BROKEN_SHA=SHA2, FAKE_TRIGGER_JOB="markets-facts", FAKE_STUCK=JOB)
    assert done.returncode == 3 and "NO LONGER SERVED" in done.stderr, done.stdout + done.stderr
    assert "markets-facts.service" in done.stdout + done.stderr
    assert [x for x in _before(box) if x.startswith("switching=")], _before(box)
    assert box.run("check").returncode == 1


def test_after_an_exit_3_the_next_replace_takes_the_machine_back_and_never_says_already_served(box):
    """Constat 1 and §10.2: the way back failing (exit 3) leaves `current` on B, the marker kept; `check` refuses it, and
    `replace A` takes it back — its jobs stopped — and never answers « already the served release »."""
    _served_a(box)
    _record(box.path / "metc", SHA2)
    done = box.run("replace", SHA2, FAKE_BROKEN_SHA=SHA2, FAKE_TRIGGER_JOB="markets-facts", FAKE_FAIL=f"{SHA}:1")
    assert done.returncode == 3, done.stdout + done.stderr
    assert _current(box) == _rel(box, SHA2) and [x for x in _before(box) if x.startswith("switching=")]
    assert box.run("check", FAKE_TRIGGER_JOB="markets-facts").returncode == 1
    back = box.run("replace", SHA, FAKE_TRIGGER_JOB="markets-facts")
    assert back.returncode == 0, back.stdout + back.stderr
    assert "already" not in back.stdout + back.stderr
    _served_as_checked(box, SHA)
    assert box.run("check").returncode == 0


def test_a_write_that_fails_past_the_new_release_s_failure_never_turns_the_exit_into_1(box):
    """Constat 3: `replace` under set -e, its log unwritable (a full disk), would exit 1 between B's failure and the way
    back — read « refused, A intact » by the swap, which reopens. Past B's failure, any exit but A checked is 3."""
    _served_a(box)
    _record(box.path / "metc", SHA2)
    proc = box.popen("replace", SHA2, FAKE_BROKEN_SHA=SHA2, FAKE_FAIL=f"{SHA}:1")
    seen = []
    for line in proc.stdout:                                  # B's check reads its app 502: B has failed
        seen.append(line)
        if f"{APP}/markets/ 502" in line:
            break
    proc.stdout.close()                                       # from here, every line `replace` writes fails
    err = proc.stderr.read()
    assert proc.wait() == 3, "".join(seen) + err
    assert any(f"{APP}/markets/ 502" in x for x in seen) and "write error" in err, err


def test_testnet_s_long_services_running_are_restarted_at_each_switch(box):
    """Constat 4: restarted only when the drop-in changed during that call, a Testnet service kept running past a way
    back without its restriction reloaded. Restarted at each switch, as `apply` always did."""
    _served_a(box)
    _record(box.path / "metc", SHA2)
    assert box.run("replace", SHA2).returncode == 0
    calls = box.calls()
    to_b = calls.index(f"rename {_rel(box, SHA2)} {box.path / 'srv' / 'current'}")
    assert calls.index("systemctl restart openinterests-approval.service", to_b) > to_b
    assert "systemctl restart openinterests-admin.service" not in calls                 # not running: left as it is


def test_a_switch_forward_leaves_only_a_release_served_and_marked(box):
    """§10.1: a switch forward starts only from the release served and marked — otherwise refused, nothing stopped."""
    assert box.run("prepare", SHA).returncode == 0 and box.run("apply", SHA).returncode == 0   # never read by `check`
    _record(box.path / "metc", SHA2)
    box.run("prepare", SHA2)                                         # B built (its ports, A's, refuse the rest)
    box.log.unlink()
    done = box.run("switch", SHA2)
    assert done.returncode == 1 and "marked" in done.stderr, done.stdout + done.stderr
    assert not [c for c in box.changes() if c.startswith(("systemctl", "rename"))], box.changes()


# -- dossier 80, §11 (Vincent's objection on 4d093096): the site that holds a request through a restart must be the one
# Caddy runs BEFORE anything restarts — `site <sha>`, the swap's first gesture, and the switch's before it stops the three

def _site_put(box):
    f = box.path / "caddy" / "oi" / "mainnet.caddy"
    return f"rename {f}.next {f}"


def test_the_site_verb_puts_a_proven_commit_s_site_validated_on_a_copy_and_reloads_caddy_nothing_else(box):
    assert box.run("site", SHA2).returncode == 1                                 # not applied: refused
    _served_a(box)
    _with_a_site_of_its_own(box)
    (box.path / "sites.log").unlink(missing_ok=True)
    in_place = box.path / "caddy" / "oi" / "mainnet.caddy"
    a = _hash(in_place)
    assert box.run("site", "main").returncode == 1
    unproven = box.run("site", SHA2)
    assert unproven.returncode == 1 and "no proof" in unproven.stderr, unproven.stdout + unproven.stderr
    assert _hash(in_place) == a and box.changes() == [], box.changes()
    _record(box.path / "metc", SHA2)
    done = box.run("site", SHA2)
    assert done.returncode == 0, done.stdout + done.stderr
    assert _hash(in_place) == _hash(box.path / "tree" / "deploy" / "mainnet" / "mainnet.caddy") != a
    calls = box.calls()
    assert calls.index("caddy validate") < calls.index(_site_put(box)) < calls.index("systemctl reload caddy")
    assert box.changes() == [_site_put(box), "systemctl reload caddy"], box.changes()
    assert _current(box) == _rel(box, SHA) and f"sha={SHA}" in _before(box)
    assert "absent" not in _sites(box)
    assert box.run("site", SHA).returncode == 0                                  # A, marked « served here »: its proof


@pytest.mark.parametrize("more, why", [({"FAKE_INVALID": "1"}, "does not validate"),
                                       ({"FAKE_REPLACE_FAILS": "1"}, "not put"),
                                       ({"FAKE_RELOAD_FAILS": "1"}, "did not reload")])
def test_a_site_refused_leaves_the_file_served_as_it_was_and_touches_nothing_else(box, more, why):
    _served_a(box)
    _record(box.path / "metc", SHA2)
    _with_a_site_of_its_own(box)
    (box.path / "sites.log").unlink(missing_ok=True)
    in_place = box.path / "caddy" / "oi" / "mainnet.caddy"
    a = in_place.read_bytes()
    done = box.run("site", SHA2, **more)
    assert done.returncode == 1 and why in done.stderr, done.stdout + done.stderr
    assert in_place.read_bytes() == a and not Path(str(in_place) + ".next").exists()
    assert not [c for c in box.changes() if c.startswith("systemctl") and c != "systemctl reload caddy"], box.changes()
    assert "absent" not in _sites(box)
    assert box.run("site", SHA2).returncode == 0


def test_a_switch_puts_its_site_and_reloads_caddy_before_it_stops_the_three_services_forward_and_back(box):
    """The site of the release aimed at — its proxy holds a request while the app restarts — is what Caddy runs before
    the three permanent services stop: after the point of refusal (the jobs stopped), to B and on the way back to A."""
    _served_a(box)
    _record(box.path / "metc", SHA2)
    _with_a_site_of_its_own(box)
    (box.path / "sites.log").unlink(missing_ok=True)
    done = box.run("replace", SHA2, FAKE_BROKEN_SHA=SHA2)
    assert done.returncode == 1 and f"{SHA[:8]} served again" in done.stderr, done.stdout + done.stderr
    calls = box.calls()
    current = str(box.path / "srv" / "current")
    to_b = calls.index(f"rename {_rel(box, SHA2)} {current}")
    to_a = calls.index(f"rename {_rel(box, SHA)} {current}", to_b)
    stop = "systemctl stop openinterests-mainnet-approval.service"
    for start, end in ((0, to_b), (to_b, to_a)):
        segment = calls[start:end]
        stopped = segment.index(stop)
        before = segment[:stopped]
        assert _site_put(box) in before, segment
        put = max(i for i, c in enumerate(before) if c == _site_put(box))
        timer = max(i for i, c in enumerate(before) if c == "systemctl stop openinterests-mainnet-paper.timer")
        assert timer < put and "systemctl reload caddy" in before[put:], segment
    #: WHAT CADDY WOULD READ WHEN THE THREE STOP: B's going to B, A's on the way back
    a = _hash(Path(_rel(box, SHA)) / "deploy" / "mainnet" / "mainnet.caddy")
    b = _hash(Path(_rel(box, SHA2)) / "deploy" / "mainnet" / "mainnet.caddy")
    seen = [h for c, h in zip([c for c in calls if c.startswith(("systemctl", "caddy"))], _sites(box)) if c == stop]
    assert a != b and seen == [b, a], seen
    _served_as_checked(box, SHA)


# -- `inspect`: the served environment read, nothing written (dossier 79, lot 2 B) ------------------------------------
# The diagnostic reads of Mainnet (files under /etc, journalctl and systemctl loops, incidents.py run as another user)
# asked Vincent's click each time: one verb reads what a diagnosis needs, writes nothing anywhere, takes no lock, and
# never prints a secret, the GO or the trading switch.

#: THE FAKES' OWN BOOKKEEPING, NOT THE MACHINE: every call appended to calls.log, the site read appended to sites.log
BOOKKEEPING = {"calls.log", "sites.log"}


def _machine(box):
    """Every path of the simulated machine with its mtime, size, mode and link target — directories included, so that
    a file created or removed in one shows."""
    out = {}
    for dirpath, dirnames, filenames in os.walk(box.path):
        for n in (dirpath, *(os.path.join(dirpath, x) for x in dirnames + filenames)):
            rel = os.path.relpath(n, box.path)
            if rel in BOOKKEEPING:
                continue
            s = os.lstat(n)
            out[rel] = (s.st_mtime_ns, s.st_size, s.st_mode, os.readlink(n) if stat.S_ISLNK(s.st_mode) else None)
    return out


def _inspected(box, **more):
    """`inspect` run: its result, after proving it wrote nothing and called systemctl for reads only."""
    for n in BOOKKEEPING:                               # the fakes' own logs there first: their creation is not inspect's
        (box.path / n).touch()
    before, seen = _machine(box), len(box.calls())
    done = box.run("inspect", **more)
    assert _machine(box) == before, "inspect wrote on the machine"
    calls = box.calls()[seen:]
    assert all(re.match(r"systemctl (is-active|show) |python3 bytecode=1$", c) for c in calls), calls
    for out in (done.stdout, done.stderr):
        assert MAINNET_TOKEN not in out and TESTNET_TOKEN not in out and PASSWORD not in out
    return done


def _job_ran(box, unit, *, start_us, exit_us, result="success", when="Mon 2026-11-30 19:50:00 UTC"):
    (box.path / "state" / f"{unit}.props").write_text(
        f"ExecMainStartTimestampMonotonic={start_us}\nExecMainExitTimestampMonotonic={exit_us}\nResult={result}\n"
        f"ExecMainStartTimestamp={when}\n")


def test_inspect_reads_the_served_environment_and_writes_nothing(box):
    import signal
    _served_a(box)
    _job_ran(box, JOB, start_us=1_000_000_000, exit_us=1_042_500_000)
    _job_ran(box, "openinterests-mainnet-paper.service", start_us=7_000_000, exit_us=8_000_000, result="exit-code")
    #: A DEPLOYMENT RUNNING MEANWHILE: inspect takes no lock — it neither waits nor blocks one
    holder = subprocess.Popen([sys.executable, "-c", "import fcntl, sys, time; f = open(sys.argv[1], 'a'); "
                               "fcntl.flock(f, fcntl.LOCK_EX); print('held', flush=True); time.sleep(60)",
                               str(box.path / "srv" / ".deploy.lock")], stdout=subprocess.PIPE, text=True)
    try:
        assert holder.stdout.readline().strip() == "held"
        done = _inspected(box)
    finally:
        holder.send_signal(signal.SIGKILL)
        holder.wait()
    assert done.returncode == 0, done.stdout + done.stderr
    out = done.stdout
    assert f"served: {SHA} ({box.path}/srv/current → {box.path}/srv/releases/{SHA})" in out, out
    assert re.search(r"^mark: « served here » since 20\d\d-\d\d-\d\dT\d\d:\d\d:\d\dZ$", out, re.M), out
    assert re.search(rf"^applied: {SHA}; no switch pending$", out, re.M), out
    assert ("permanent: openinterests-mainnet-approval.service active, openinterests-mainnet-strategy-editor.service "
            "active, openinterests-mainnet-dashboard.service active") in out
    assert f"units: {UNITS} identical, byte for byte, to the served release's" in out
    assert not re.search(r"^  (MISSING|DIFFERENT|FOREIGN) ", out, re.M), out
    assert "caddy: lb_try_duration on 1 line, lb_try_interval on 1 line (mainnet.caddy, not printed)" in out
    assert (f"job: {JOB} inactive · last run 42.5 s · result success · started Mon 2026-11-30 19:50:00 UTC"
            in out), out
    assert "job: openinterests-mainnet-paper.service inactive · last run 1.0 s · result exit-code" in out
    assert "job: openinterests-mainnet-spot-trades.service inactive · never run" in out
    #: THE PERMANENT SERVICES, THE SIGNER AND THE ALERT'S TEMPLATE ARE NO JOB
    assert not re.search(r"^job: openinterests-mainnet-(approval|strategy-editor|dashboard|signer|alert@)", out, re.M)
    assert "incidents: 0 open for more than a day without analysis" in out and "incidents: check exit 0" in out
    assert "trading: closed — trading.env absent; openinterests-mainnet-signer.service inactive" in out


def test_inspect_names_every_defect_and_never_prints_the_switch_the_go_or_a_secret(box):
    import time
    _served_a(box)
    units = box.path / "systemd"
    (units / "openinterests-mainnet-newjob.timer").write_text("[Timer]\nOnCalendar=hourly\n")
    f = units / "openinterests-mainnet-approval.service"
    f.write_text(f.read_text() + "# another release's\n")
    (units / "openinterests-mainnet-heartbeat.timer").unlink()
    site = box.path / "caddy" / "oi" / "mainnet.caddy"
    site.write_text("".join(x for x in site.read_text().splitlines(True) if "lb_try" not in x))
    (box.path / "metc" / "trading.env").write_text("OI_TRADING=mainnet\nSWITCH_CANARY=never-printed-1\n")
    (box.path / "metc" / "go.json").write_text(json.dumps({"network": "mainnet", "commit": SHA,
                                                           "origin": "GO_CANARY_never_printed_2"}))
    (box.path / "metc" / "approval.env").write_text(f"OI_TG_TOKEN_AGENT={MAINNET_TOKEN}\nOI_TG_CHAT_AGENT=1\n")
    (box.path / "state" / "openinterests-mainnet-signer.service").write_text("active")
    (box.path / "alerts").mkdir()
    old = int((time.time() - 2 * 86400) * 1000)
    (box.path / "alerts" / "incidents.jsonl").write_text(json.dumps(
        {"at_ms": old, "unit": "openinterests-mainnet-paper.service", "name": "paper", "text": "failed"}) + "\n")
    (box.path / "backups" / "before.txt").write_text(
        (box.path / "backups" / "before.txt").read_text() + f"switching={SHA2}\n")
    done = _inspected(box)
    assert done.returncode == 0, done.stdout + done.stderr
    out = done.stdout + done.stderr
    for secret in ("SWITCH_CANARY", "never-printed-1", "GO_CANARY", "OI_TRADING=mainnet"):
        assert secret not in out, secret
    assert re.search(rf"^applied: {SHA}; a switch to {SHA2} pending$", out, re.M), out
    #: THE COUNT FIRST, THEN EACH DEFECT UNDER IT
    assert (f"units: {UNITS - 2} identical, byte for byte, to the served release's\n"
            "  DIFFERENT  openinterests-mainnet-approval.service\n"
            "  MISSING    openinterests-mainnet-heartbeat.timer\n"
            "  FOREIGN    openinterests-mainnet-newjob.timer\n") in out, out
    assert "caddy: lb_try_duration on 0 lines, lb_try_interval on 0 lines (mainnet.caddy, not printed)" in out
    assert "LATE openinterests-mainnet-paper.service · 1" in out and "incidents: check exit 1" in out
    assert ("trading: open — trading.env present (not read); openinterests-mainnet-signer.service active" in out)


def test_inspect_on_a_machine_never_applied_says_so_and_creates_nothing(box):
    done = _inspected(box)
    assert done.returncode == 0, done.stdout + done.stderr
    out = done.stdout
    assert f"served: none ({box.path}/srv/current absent)" in out
    assert "applied: no" in out and "units: none rendered (no served release)" in out
    assert "caddy: no mainnet.caddy" in out and "incidents: unread, no served release" in out
    assert "trading: closed — trading.env absent" in out and "a deployment runs" not in out
    assert not (box.path / "srv").exists() and not (box.path / "backups").exists()


def test_inspect_is_a_verb_of_its_own_beside_check_and_takes_no_argument(box):
    done = box.run("inspect", SHA)
    assert done.returncode == 2 and "inspect" in done.stderr and not (box.path / "srv").exists()



def _locks(box, *, held, lock=None):
    """/proc/locks as Linux writes it (fs/locks.c: « <n>: FLOCK  ADVISORY  WRITE <pid> <major>:<minor>:<inode> 0 EOF »,
    the device in hex): the lock's own line when a deployment holds it, another file's otherwise."""
    s = os.stat(lock or box.path / "srv" / ".deploy.lock")
    mine = f"{os.major(s.st_dev):02x}:{os.minor(s.st_dev):02x}:{s.st_ino}"
    other = f"{os.major(s.st_dev):02x}:{os.minor(s.st_dev):02x}:{s.st_ino + 7}"
    lines = [f"1: POSIX  ADVISORY  WRITE 900 {other} 0 EOF"]
    if held:
        lines.append(f"2: FLOCK  ADVISORY  WRITE 4243 {mine} 0 EOF")
    (box.path / "proc" / "locks").write_text("\n".join(lines) + "\n")


@pytest.mark.parametrize("held", ["deploy lock", "swap lock", None])
def test_inspect_says_first_when_a_deployment_holds_the_lock_reading_it_without_taking_it(box, held):
    """Adversarial review of ecabb3c4 (constat 3): read while a switch runs, the report may mix two releases — said
    first. Read in /proc/locks, never by a flock of its own: `deploy_lock` is non-blocking, so even a shared lock held
    an instant would refuse the swap's `replace` or `check` starting at that moment."""
    _served_a(box)
    swap = box.path / "run" / "oi-mainnet-swap.lock"           # deploy/mainnet-swap.sh's, held for its whole run
    swap.parent.mkdir()
    swap.write_text("")
    _locks(box, held=bool(held), lock=swap if held == "swap lock" else None)
    done = _inspected(box, OI_SWAP_LOCK=str(swap))
    assert done.returncode == 0, done.stdout + done.stderr
    lines = done.stdout.splitlines()
    said = "a deployment runs: this reading may mix two releases"
    assert (lines[1] == said) if held else (said not in done.stdout), lines[:3]


def test_inspect_reads_every_line_from_the_release_current_named_once(box):
    """Adversarial review of ecabb3c4 (constat 3): `current` read once, then dereferenced again — a switch renaming it
    meanwhile made the units compared and the incident script B's under « served: A »."""
    _served_a(box)
    _record(box.path / "metc", SHA2)
    box.run("prepare", SHA2)
    b = Path(_rel(box, SHA2))
    assert (b / ".mainnet-units").is_dir()
    f = b / ".mainnet-units" / "openinterests-mainnet-approval.service"
    f.write_text(f.read_text() + "# B's own\n")
    done = box.run("inspect", FAKE_RENAME_CURRENT=str(b))
    assert done.returncode == 0, done.stdout + done.stderr
    assert _current(box) == str(b)                                   # the switch did happen, mid-reading
    out = done.stdout
    assert f"served: {SHA} " in out and f"units: {UNITS} identical, byte for byte, to the served release's" in out, out
    assert "DIFFERENT" not in out and SHA2 not in out, out
    assert f"incidents: check exit 0 by {SHA[:8]}'s incidents.py" in out, out


def test_inspect_runs_the_incident_script_isolated_from_the_python_path_it_is_given(box):
    """Adversarial review of ecabb3c4 (constat 1): the guard lets `PYTHONPATH=<x>` precede the gesture; root's Python
    would import a module of <x> before the release's own — run isolated (-I: incidents.py imports nothing of its folder)."""
    _served_a(box)
    evil = box.path / "evil"
    evil.mkdir()
    (evil / "datetime.py").write_text(f"open({str(box.path / 'hijacked')!r}, 'w').write('1')\nprint('HIJACKED')\n")
    done = _inspected(box, PYTHONPATH=str(evil), PYTHONSTARTUP=str(evil / "datetime.py"))
    assert done.returncode == 0, done.stdout + done.stderr
    assert "HIJACKED" not in done.stdout + done.stderr and not (box.path / "hijacked").exists()
    assert "incidents: 0 open for more than a day without analysis" in done.stdout, done.stdout


def test_inspect_needs_no_temporary_file(box, tmp_path_factory):
    """Adversarial review of ecabb3c4 (constat 2): a here-string may be a file under $TMPDIR (bash, beyond a pipe's
    size) — /tmp full, `inspect` would end under set -e. None in it; and $TMPDIR unwritable, it reads to its end."""
    text = (DEPLOY / "mainnet-env.sh").read_text()
    body = text.split("\ninspect_env() {\n", 1)[1].split("\n}\n", 1)[0]
    assert "<<" not in body and "mktemp" not in body, "a here-string, a here-document or a temporary file"
    _served_a(box)
    ro = tmp_path_factory.mktemp("ro")
    ro.chmod(0o500)
    try:
        done = _inspected(box, TMPDIR=str(ro))
    finally:
        ro.chmod(0o700)
    assert done.returncode == 0 and "\ntrading: closed — trading.env absent" in done.stdout, done.stdout + done.stderr


# -- the tests that have a machine of their own, played at once ----------------------------------------------------------
# 2026-12-06 (Vincent: each local control within 5 min): a test here is a machine in a folder of its own and the script's
# processes on it — about 400 a `replace`, 2 to 10 s — waiting on nothing another test holds. One after the other they
# took 12 min of a local control. Every test whose only fixture is `box` is played whole, as written, in its own box,
# `AT_ONCE` of them at a time, before the first one reports; each then reports its own end, a failure with its trace.
# Under pytest-xdist the workers already share the tests: each is played when it is run.

# AT MOST 4 AT ONCE, AT LOW PRIORITY (Vincent, 2026-12-06, asked whether a local control may play several at once:
# « Oui, mais au plus 4 »): each play's processes inherit the priority `scripts/local_tests.py` starts pytest with
# (`nice -n 19`). `OI_AT_ONCE=1` plays each test when it is run — what `--durations` needs to name this file's slow
# tests one by one: played ahead, their time is the setup of the first one.

#: THE MOST TESTS PLAYED AT ONCE, whatever asks for more
MOST_AT_ONCE = 4


def _at_once(environ, cores):
    """How many tests are played at once: 1 under pytest-xdist, else `OI_AT_ONCE` or the cores, never over 4."""
    if environ.get("PYTEST_XDIST_WORKER"):
        return 1
    asked = environ.get("OI_AT_ONCE", "")
    return max(1, min(MOST_AT_ONCE, int(asked) if asked.isdigit() else cores or 1))


AT_ONCE = _at_once(os.environ, os.cpu_count())


def _ends(plays, at_once):
    """What each play ends with — None, or what it raised —, by its key: `at_once` of them at a time."""
    from concurrent.futures import ThreadPoolExecutor

    def end(play):
        try:
            play()
        except BaseException as exc:                                             # raised again by its own test
            return exc
    with ThreadPoolExecutor(max(1, min(MOST_AT_ONCE, at_once))) as pool:
        return dict(zip([key for key, _ in plays], pool.map(end, [play for _, play in plays])))


@pytest.fixture(scope="session")
def played_at_once(request, tmp_path_factory, frozen_code, first_verbs):
    """The end of every test of this session that has a machine of its own, by its node id."""
    def play(test, given, name):
        def run():
            made = _box_at(tmp_path_factory.mktemp(re.sub(r"\W", "_", name)[:40]), frozen_code)
            made.first_verbs = lambda: first_verbs
            test(box=made, **given)
        return run
    mine = [item for item in request.session.items if hasattr(getattr(item, "function", None), "played")]
    ahead = _ends([(item.nodeid, play(item.function.played, _given(item.function, getattr(item, "callspec", None)), item.name))
                   for item in mine], AT_ONCE) if AT_ONCE > 1 else {}

    def end_of(node, test, given):
        if node.nodeid in ahead:
            return ahead[node.nodeid]
        return _ends([(node.nodeid, play(test, given, node.name))], 1)[node.nodeid]
    return end_of


def _given(wrapper, callspec):
    return {name: callspec.params[name] for name in wrapper.given} if callspec is not None else {}


def _with_a_machine_of_its_own(test):
    """The names `test` is parametrized by, when `box` is its only fixture — else None."""
    import inspect
    given = []
    for mark in getattr(test, "pytestmark", []):
        if mark.name == "parametrize":
            names = mark.args[0]
            given += [n.strip() for n in names.split(",")] if isinstance(names, str) else list(names)
    asked = list(inspect.signature(test).parameters)
    return given if sorted(asked) == sorted(["box", *given]) else None


def _played_at_once(test, given):
    """`test`, under its name, marks and parameters: it reports the end `played_at_once` kept of it."""
    import inspect

    def reported(request, played_at_once, **params):
        end = played_at_once(request.node, test, params)
        if end is not None:
            raise end
    for name in ("__name__", "__qualname__", "__doc__", "__module__"):
        setattr(reported, name, getattr(test, name))
    if hasattr(test, "pytestmark"):
        reported.pytestmark = list(test.pytestmark)
    reported.__signature__ = inspect.Signature([inspect.Parameter(name, inspect.Parameter.POSITIONAL_OR_KEYWORD)
                                                for name in ("request", "played_at_once", *given)])
    reported.played, reported.given = test, given
    return reported


for _name, _test in list(globals().items()):
    if _name.startswith("test_") and callable(_test) and _with_a_machine_of_its_own(_test) is not None:
        globals()[_name] = _played_at_once(_test, _with_a_machine_of_its_own(_test))


def test_at_most_4_tests_are_played_at_once_whatever_the_machine_or_the_asking():
    """Vincent, 2026-12-06: « Oui, mais au plus 4 ». The number chosen, and the plays really running together."""
    import threading
    assert MOST_AT_ONCE == 4 and 1 <= AT_ONCE <= 4
    assert [_at_once({}, cores) for cores in (None, 1, 2, 4, 8, 12, 64)] == [1, 1, 2, 4, 4, 4, 4]
    assert [_at_once({"OI_AT_ONCE": asked}, 12) for asked in ("1", "3", "8", "0", "", "many")] == [1, 3, 4, 1, 4, 4]
    assert _at_once({"PYTEST_XDIST_WORKER": "gw0"}, 12) == 1 and _at_once({"PYTEST_XDIST_WORKER": "gw0", "OI_AT_ONCE": "4"}, 12) == 1
    running, most, lock = [0], [0], threading.Lock()
    four = threading.Barrier(4, timeout=20)

    def play():
        with lock:
            running[0] += 1
            most[0] = max(most[0], running[0])
        try:
            four.wait()                                                          # 4 together, or it fails: really at once
        finally:
            with lock:
                running[0] -= 1
    ends = _ends([(n, play) for n in range(12)], 12)                              # 12 asked at once
    assert most[0] == 4 and list(ends.values()) == [None] * 12, (most, ends)


def test_a_test_played_runs_at_the_priority_pytest_was_started_with(box):
    """`scripts/local_tests.py` starts pytest by `nice -n 19` (tests/test_local_tests.py holds that): the script and the
    doubles a test starts, played ahead or not, run at this process's priority — never back at the default one."""
    getent = box.path / "bin" / "getent"
    getent.write_text(getent.read_text().replace("#!/bin/sh\n", '#!/bin/sh\nps -o ni= -p $$ > "$FAKE_STATE/priority"\n', 1))
    done = box.run("prepare", SHA)                                               # the script itself: the box is changed
    assert isinstance(done.args, list) and done.returncode == 0, done.stdout + done.stderr
    assert int((box.path / "state" / "priority").read_text()) == os.getpriority(os.PRIO_PROCESS, 0)


def test_the_script_never_reads_a_file_s_date():
    """What `_done_once` gives a box is the files' content, kind and mode — not their dates, which are the instant of
    the copy (review of 4e83d163): a script choosing by date (`-nt`, `find -newer`, `ls -t`) would see another order in
    a box given than in a box where it ran. It reads none; the day it does, the first verbs are run, not given."""
    code = "\n".join(line for line in (DEPLOY / "mainnet-env.sh").read_text().splitlines() if not line.lstrip().startswith("#"))
    assert not re.findall(r"\s-(?:nt|ot|newer\w*|cnewer|mtime|mmin|ctime|cmin)\s|\bls\s+-\w*t|\bstat\s", code)
    assert re.search(r"\s-nt\s", ' [ "$a" -nt "$b" ] ') and re.search(r"\bls\s+-\w*t", "ls -1t x")


def test_each_play_ends_under_its_own_key_a_failure_kept_for_its_test_alone():
    import threading
    together = threading.Barrier(3, timeout=20)
    broken = AssertionError("the second fails")

    def fails():
        together.wait()
        raise broken
    ends = _ends([("a", together.wait), ("b", fails), ("c", together.wait)], 3)   # three at once: each waits for the others
    assert list(ends) == ["a", "b", "c"] and ends["a"] is None and ends["c"] is None and ends["b"] is broken
    assert _ends([("a", lambda: None)], 0) == {"a": None}


def test_a_test_with_a_machine_of_its_own_reports_what_its_play_ended_with_and_no_other_does():
    import inspect

    @pytest.mark.parametrize("n, why", [(1, "x")])
    def test_one(box, n, why):
        """Its words."""
        assert n == 2, why

    def test_other(box, tmp_path):
        pass
    assert _with_a_machine_of_its_own(test_one) == ["n", "why"] and _with_a_machine_of_its_own(test_other) is None
    assert _with_a_machine_of_its_own(lambda box: None) == [] and _with_a_machine_of_its_own(lambda: None) is None
    reported = _played_at_once(test_one, ["n", "why"])
    assert list(inspect.signature(reported).parameters) == ["request", "played_at_once", "n", "why"]
    assert (reported.__name__, reported.__doc__, reported.pytestmark) == ("test_one", "Its words.", test_one.pytestmark)
    seen = []

    def end_of(node, test, given):
        seen.append((node, test, given))
        return _ends([("it", lambda: test(box=None, **given))], 1)["it"]
    reported(request=type("R", (), {"node": "the node"}), played_at_once=end_of, n=2, why="x")
    with pytest.raises(AssertionError, match="x"):
        reported(request=type("R", (), {"node": "the node"}), played_at_once=end_of, n=1, why="x")
    assert seen[0] == ("the node", test_one, {"n": 2, "why": "x"})
    #: here: the 48 gestures and the tests of `replace` are played at once, a test with another fixture is not
    by_name = globals()
    assert hasattr(by_name["test_a_failure_at_any_gesture_of_the_switch_ends_served_and_checked_or_says_no_longer_served"], "played")
    assert hasattr(by_name["test_replace_with_its_record_serves_the_new_release"], "played")
    assert not hasattr(by_name["test_the_first_verbs_given_are_what_the_script_does_in_the_box"], "played")
    assert not hasattr(by_name["test_the_scripts_are_executable"], "played")
