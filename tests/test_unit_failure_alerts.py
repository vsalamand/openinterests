"""EVERY PRODUCTION UNIT SAYS ITS FAILURE, AND THE VPS SAYS IT IS ALIVE (Vincent, 2026-10-15: minimal operations).

Before: two units of eighteen carried `OnFailure=` (the 4h detection and the strategy engine); the approval
receiver, the Testnet trader, the reference follow or the notifier could die in silence. Now every service of
`deploy/` names one template, `openinterests-alert@.service`, which runs the existing alert script with the
approval service's bot file and nothing else. A unit failing every minute is said once an hour, never sixty
times. Beside it, an external heartbeat pings a URL Vincent creates (healthchecks.io): silent when the VPS dies
or loses its network — the case no alert sent FROM the VPS can cover — and disabled while the URL is absent."""
from __future__ import annotations

import importlib.util
import re
from pathlib import Path

import pytest

from tests.l4_telegram_double import TelegramDouble

ROOT = Path(__file__).resolve().parents[1]
DEPLOY = ROOT / "deploy"
TEMPLATE = "openinterests-alert@.service"
ON_FAILURE = "OnFailure=openinterests-alert@%n.service"
JETON, CHAT = "jeton-alert", 424242


def _load(file):
    spec = importlib.util.spec_from_file_location(Path(file).stem, ROOT / "scripts" / "machine" / file)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _section(text: str, name: str) -> list:
    """The lines of one section of a unit file, comments dropped."""
    out, inside = [], False
    for line in text.splitlines():
        s = line.strip()
        if s.startswith("[") and s.endswith("]"):
            inside = s == f"[{name}]"
        elif inside and s and not s.startswith("#"):
            out.append(s)
    return out


def _production_services():
    return sorted(p for p in DEPLOY.glob("*.service") if p.name != TEMPLATE)


def test_every_production_service_names_the_alert_in_its_unit_section():
    services = _production_services()
    #: eighteen, less the three retired with Momentum's detection (timeframe mandate §5, lot 6: the detection,
    #: Momentum's notifier, the opening scans' template)
    assert len(services) >= 15, [p.name for p in services]
    missing = [p.name for p in services if ON_FAILURE not in _section(p.read_text(), "Unit")]
    assert missing == [], f"services that would fail in silence: {missing}"


def test_one_alert_template_only_and_it_never_alerts_on_itself():
    assert not (DEPLOY / "openinterests-momentum-alert@.service").exists(), "two templates for one job"
    unit = (DEPLOY / TEMPLATE).read_text()
    assert not [l for l in _section(unit, "Unit") if l.startswith("OnFailure=")], \
        "an alert that fails would start an alert about itself, without end"
    service = _section(unit, "Service")
    assert "EnvironmentFile=/etc/openinterests/approval.env" in service
    assert "Environment=OI_ALERT_STATE=/var/lib/openinterests/alerts" in service
    assert any(l.endswith("scripts/machine/momentum_unit_alert.py %i") for l in service if l.startswith("ExecStart="))
    #: the bot's token and chat only: never the Testnet key, never the production .env
    assert "testnet.env" not in unit and "HL_" not in unit and "/openinterests/.env" not in unit


def test_the_installers_name_the_one_template():
    for f in DEPLOY.glob("install-*.sh"):
        #: the former template is only ever removed, never installed again
        named = [l for l in f.read_text().splitlines() if "openinterests-momentum-alert@" in l and not l.lstrip().startswith("#")]
        assert all(l.startswith("rm -f ") for l in named), (f.name, named)
    alerts = (DEPLOY / "install-alerts.sh").read_text()
    assert TEMPLATE in alerts and "openinterests-heartbeat.timer" in alerts


def test_the_alert_installer_restarts_nothing_and_starts_no_trader():
    """Installing the alerts re-copies the units already installed — the Testnet trader's included, which only
    re-reads its unit at the next daemon-reload — and never restarts or enables a service: a running campaign
    keeps its process."""
    text = "\n".join(l for l in (DEPLOY / "install-alerts.sh").read_text().splitlines()
                     if not l.lstrip().startswith("#"))
    assert "systemctl daemon-reload" in text
    assert "restart" not in text and "systemctl start" not in text
    assert re.findall(r"systemctl enable[^\n]*", text) == ["systemctl enable --now openinterests-heartbeat.timer",
                                                            "systemctl enable --now openinterests-outside-watch.timer"]
    #: only a unit already present in /etc/systemd/system is refreshed: nothing new gets installed by the way
    assert '[ -f "/etc/systemd/system/$name" ]' in text


# -- the alert itself: formatted, sent through a fake sender, said once an hour ------------------

def env(tmp_path=None, **more):
    out = {"OI_TG_TOKEN_AGENT": JETON, "OI_TG_CHAT_AGENT": str(CHAT), **more}
    if tmp_path is not None:
        out["OI_ALERT_STATE"] = str(tmp_path / "alerts")
    return out


TRADER = "openinterests-momentum-trader.service"
SHOW = {"Result": "exit-code", "Description": "OpenInterests - Momentum Breakout Testnet trader"}
JOURNAL = ["Starting x", "Traceback (most recent call last):", "RuntimeError: the transport refused",
           "openinterests-momentum-trader.service: Failed with result 'exit-code'."]


def _send(m, tmp_path, double, now, net="testnet"):
    return m.main([TRADER], env(tmp_path), show=lambda u: SHOW, journal=lambda u: JOURNAL, clock=lambda: now,
                  transport=double, network_of=lambda e: net)


def _incidents(tmp_path):
    import json
    path = tmp_path / "alerts" / "incidents.jsonl"
    return [json.loads(l) for l in path.read_text().splitlines()] if path.exists() else []


def test_a_failed_unit_is_recorded_for_its_analysis_and_never_sent_to_telegram(tmp_path):
    """Vincent, 2026-11-03 (manual trade mandate §0septies.6): « Telegram : recommandations uniquement sur Testnet …
    Les erreurs techniques sont détectées, analysées et suivies jusqu'à résolution ». A failed unit is written to the
    incident register with what its analysis needs — its words, its result, its last error, its journal's tail."""
    double = TelegramDouble(jeton=JETON, chat=CHAT)
    assert _send(_load("momentum_unit_alert.py"), tmp_path, double, 1_800_000_000) == 0
    assert double.envoyes == {}
    [i] = _incidents(tmp_path)
    assert (i["unit"], i["at_ms"], i["result"]) == (TRADER, 1_800_000_000_000, "exit-code")
    assert i["text"] == ("OpenInterests - Momentum Breakout Testnet trader failed\n"
                         "Result: exit-code · RuntimeError: the transport refused")
    assert i["error"] == "RuntimeError: the transport refused" and i["journal"][-1].endswith("'exit-code'.")


def test_a_unit_failing_every_minute_is_recorded_each_time(tmp_path):
    m, double = _load("momentum_unit_alert.py"), TelegramDouble(jeton=JETON, chat=CHAT)
    t0 = 1_800_000_000
    for minute in range(60):
        assert _send(m, tmp_path, double, t0 + 60 * minute) == 0
    assert len(_incidents(tmp_path)) == 60 and double.envoyes == {}


def test_a_register_it_cannot_write_fails_the_alert_and_says_it_in_the_journal(tmp_path, capsys):
    """Never silent: the alert's unit fails, which `systemctl --failed` shows to the next analysis, and the incident's
    words are in its journal."""
    blocked = tmp_path / "file"
    blocked.write_text("not a directory")
    m = _load("momentum_unit_alert.py")
    assert m.main([TRADER], {**env(), "OI_ALERT_STATE": str(blocked / "alerts")}, show=lambda u: SHOW,
                  journal=lambda u: JOURNAL, clock=lambda: 1_800_000_000, network_of=lambda e: "testnet") == 1
    assert "RuntimeError: the transport refused" in capsys.readouterr().err


# -- the external heartbeat ------------------------------------------------------------------------

URL = "https://hc-ping.com/0b7a6c1e-0000-4000-8000-000000000000"
#: THE ROOT FILESYSTEM'S SHARE USED, AS THE TESTS GIVE IT: never this computer's own disk
SPACE = lambda: 20                                       # noqa: E731


class Pings:
    def __init__(self, fail=None):
        self.calls, self.fail = [], fail

    def __call__(self, url, body):
        self.calls.append((url, body))
        if self.fail:
            raise self.fail


def test_without_its_url_the_heartbeat_is_disabled_and_pings_nothing(capsys):
    pings = Pings()
    assert _load("heartbeat.py").main({}, ping=pings, failed=lambda: [], disk=SPACE) == 0
    assert pings.calls == []
    assert "disabled" in capsys.readouterr().out


def test_a_healthy_vps_pings_the_url():
    pings = Pings()
    assert _load("heartbeat.py").main({"OI_HEARTBEAT_URL": URL}, ping=pings, failed=lambda: [], disk=SPACE) == 0
    assert pings.calls == [(URL, "")]


def test_a_failed_unit_turns_the_ping_into_a_failure_naming_it():
    pings = Pings()
    failed = ["openinterests-momentum-follow.service", "openinterests-approval.service"]
    assert _load("heartbeat.py").main({"OI_HEARTBEAT_URL": URL + "/"}, ping=pings, failed=lambda: failed, disk=SPACE) == 0
    assert pings.calls == [(URL + "/fail", "openinterests-momentum-follow.service\nopeninterests-approval.service")]


def test_a_ping_that_cannot_leave_fails_the_unit_and_a_plain_http_url_is_refused():
    m = _load("heartbeat.py")
    assert m.main({"OI_HEARTBEAT_URL": URL}, ping=Pings(fail=OSError("down")), failed=lambda: [], disk=SPACE) == 1
    assert m.main({"OI_HEARTBEAT_URL": "http://hc-ping.com/x"}, ping=Pings(), failed=lambda: [], disk=SPACE) == 2


# -- the disk said before it is full (incident of 2026-12-21: Mainnet's 29 GB root filesystem full at 15:29 UTC, 90
# releases never pruned, and nothing said it while it filled) ----------------------------------------------------------

def test_a_disk_used_at_80_percent_fails_the_heartbeat_and_turns_its_ping_into_a_failure_naming_it(capsys):
    m = _load("heartbeat.py")
    pings = Pings()
    assert m.main({"OI_HEARTBEAT_URL": URL}, ping=pings, failed=lambda: [], disk=lambda: 80) == 1
    assert pings.calls == [(URL + "/fail", "disk / 80 % used")]
    line = [x for x in capsys.readouterr().out.splitlines() if "disk" in x]
    #: THE LINE THE UNIT'S ALERT QUOTES (`momentum_unit_alert.last_error`): the incident register and Mainnet's bot
    assert line and _load("momentum_unit_alert.py").last_error(line) == line[-1] and "80 %" in line[-1]
    pings = Pings()
    failed = ["openinterests-mainnet-hl-flow.service"]
    assert m.main({"OI_HEARTBEAT_URL": URL}, ping=pings, failed=lambda: failed, disk=lambda: 97) == 1
    assert pings.calls == [(URL + "/fail", "openinterests-mainnet-hl-flow.service\ndisk / 97 % used")]
    pings = Pings()
    assert m.main({"OI_HEARTBEAT_URL": URL}, ping=pings, failed=lambda: [], disk=lambda: 79) == 0
    assert pings.calls == [(URL, "")]


def test_without_its_url_a_disk_used_at_80_percent_still_fails_the_heartbeat_so_its_alert_records_it(capsys):
    """Testnet's heartbeat has no URL: its unit's failure is what records the incident (`OnFailure=`)."""
    pings = Pings()
    assert _load("heartbeat.py").main({}, ping=pings, failed=lambda: [], disk=lambda: 93) == 1
    assert pings.calls == [] and "disk / 93 % used" in capsys.readouterr().out


def test_the_disk_is_read_as_df_reads_it_the_root_s_reserve_not_counted_free(monkeypatch):
    """`df`'s Use%: used over used plus what an unprivileged writer still has (the app's user got ENOSPC first, on
    2026-12-21, while root's reserve kept journald writing), rounded up."""
    m = _load("heartbeat.py")

    class Fs:
        f_blocks, f_bfree, f_bavail = 1000, 250, 200
    monkeypatch.setattr(m.os, "statvfs", lambda path: Fs)
    assert m.disk_used_pct() == 79                       # 750 / 950 = 78.9 %


def test_a_listing_of_systemd_that_fails_is_said_in_the_journal_never_silent(monkeypatch, capsys):
    """2026-12-21, 15:34 UTC: two Mainnet units failed, its heartbeat said « 0 failed unit(s) » — what systemctl said
    then was dropped. Its exit and its words now go to the journal."""
    m = _load("heartbeat.py")

    class Done:
        returncode, stdout, stderr = 1, "", "Failed to connect to bus: Permission denied\n"
    monkeypatch.setattr(m.subprocess, "run", lambda *a, **k: Done)
    assert m.failed_units() == []
    assert "systemd unread (exit 1): Failed to connect to bus: Permission denied" in capsys.readouterr().err


@pytest.mark.parametrize("line, expected", [
    ("openinterests-paper.service loaded failed failed OpenInterests - MVP 1", "openinterests-paper.service"),
    ("", None)])
def test_the_failed_units_are_read_from_systemd(line, expected):
    m = _load("heartbeat.py")
    assert m.parse_failed(line) == ([expected] if expected else [])


def test_the_heartbeat_units_are_optional_light_and_alert_too():
    service = (DEPLOY / "openinterests-heartbeat.service").read_text()
    assert "EnvironmentFile=-/etc/openinterests/heartbeat.env" in _section(service, "Service")
    assert ON_FAILURE in _section(service, "Unit")
    assert "approval.env" not in service and "testnet.env" not in service
    timer = _section((DEPLOY / "openinterests-heartbeat.timer").read_text(), "Timer")
    assert "OnCalendar=*-*-* *:04/5:00 UTC" in timer


# -- a dry run records nothing ------------------------------------------------------------------------

@pytest.mark.parametrize("net", ["mainnet", None])
def test_on_mainnet_or_an_unread_network_the_alert_is_also_sent_once_an_hour(tmp_path, net):
    """Review of 726a5543: Mainnet's perimeter kept — beside the register, the alert goes to Telegram once an hour per
    unit, as before; a network that cannot be read is treated so."""
    m, double = _load("momentum_unit_alert.py"), TelegramDouble(jeton=JETON, chat=CHAT)
    t0 = 1_800_000_000
    for minute in range(60):
        assert _send(m, tmp_path, double, t0 + 60 * minute, net=net) == 0
    assert len(double.envoyes) == 1 and len(_incidents(tmp_path)) == 60
    [sent] = [x["text"] for x in double.envoyes.values()]
    assert sent == ("⚠️ <b>OpenInterests - Momentum Breakout Testnet trader failed</b>\n"
                    "Result: exit-code · RuntimeError: the transport refused")
    assert _send(m, tmp_path, double, t0 + 3600, net=net) == 0
    assert len(double.envoyes) == 2


def test_the_network_is_the_alert_s_own_else_its_trader_unit_s():
    m = _load("momentum_unit_alert.py")
    assert m.deployment_network({"OI_NETWORK": "Mainnet"}) == "mainnet"


def test_a_dry_run_records_nothing(tmp_path, capsys):
    m = _load("momentum_unit_alert.py")
    assert m.main(["--dry-run", TRADER], env(tmp_path), show=lambda u: SHOW, journal=lambda u: JOURNAL,
                  clock=lambda: 1_800_000_000, network_of=lambda e: "testnet") == 0
    assert _incidents(tmp_path) == [] and "Testnet trader failed" in capsys.readouterr().out


# -- review of 2026-10-15: a unit restarting in a loop must end FAILED, or no one hears it ----------

def _seconds(value: str) -> float:
    """A systemd time span as this repository writes them: `600`, `5s`, `2min`."""
    m = re.fullmatch(r"(\d+)\s*(s|sec|min|h)?", value.strip())
    assert m, value
    return int(m.group(1)) * {None: 1, "s": 1, "sec": 1, "min": 60, "h": 3600}[m.group(2)]


def test_every_restarting_service_reaches_the_failed_state_when_it_loops():
    """Read on the VPS on 2026-10-15 (`systemctl show`): the follow (Restart=always, RestartSec=2), the dashboard,
    the admin and the strategy editor (Restart=on-failure, RestartSec=5) ran on systemd's defaults, 5 starts in
    10 s. Five starts five seconds apart need 20 s: the limit is never reached, the unit restarts forever in
    « activating (auto-restart) », never `failed` — its OnFailure= never fires and the heartbeat, which reads the
    failed state, never sees it. One rule for every service that restarts: its [Unit] declares a start limit
    that a loop does reach (burst × RestartSec inside the interval)."""
    loose = []
    for p in _production_services():
        unit, service = _section(p.read_text(), "Unit"), _section(p.read_text(), "Service")
        keys = dict(l.split("=", 1) for l in unit + service if "=" in l)
        if keys.get("Restart", "no") == "no":
            continue
        declared = all(any(l.startswith(k + "=") for l in unit) for k in ("StartLimitIntervalSec", "StartLimitBurst"))
        if not (declared and int(keys["StartLimitBurst"]) * _seconds(keys.get("RestartSec", "1"))
                < _seconds(keys["StartLimitIntervalSec"])):
            loose.append(p.name)
    assert loose == [], f"services that can restart forever without failing: {loose}"


# -- Vincent, 2026-12-17: « n'envoie plus les messages inutiles sur mon bot ». Mainnet's bot, seven days read on the
# machine (incident register): 34 messages, 27 of them a job the swap stopped (`Result: signal`), 4 a job that failed
# once and passed at its next run, 3 the start limit of 13:17 (a real outage, its cause removed by the swap) ----------

def _oneshots():
    """{name: (unit lines, service lines)} of every oneshot job that says its failure: deploy/'s, and Mainnet's own."""
    spec = importlib.util.spec_from_file_location("mainnet_units", DEPLOY / "mainnet" / "units.py")
    units = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(units)
    texts = {p.name: p.read_text() for p in _production_services()}
    texts.update({n: t for n, t in units.units(DEPLOY).items() if n.endswith(".service")})
    out = {}
    for n, t in texts.items():
        unit, service = _section(t, "Unit"), _section(t, "Service")
        if "Type=oneshot" in service and any(l.startswith("OnFailure=") for l in unit):
            out[n] = (unit, service)
    return out


def test_a_job_stopped_by_systemd_ends_clean_and_alerts_no_one():
    """A swap (and a Testnet installation) stops the jobs in flight: `systemctl stop` sends SIGTERM, and for a oneshot
    service systemd counts SIGTERM as a failure unless the unit says otherwise — « except for Type=oneshot, the signals
    SIGHUP, SIGINT, SIGTERM, and SIGPIPE » are clean
    (https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html#SuccessExitStatus=). A job's own
    timeout stays a failure: systemd records `timeout` before it sends the signal."""
    jobs = _oneshots()
    assert len(jobs) >= 14, sorted(jobs)
    loud = [n for n, (_, service) in jobs.items()
            if not any(l.startswith("SuccessExitStatus=") and "SIGTERM" in l.split("=", 1)[1].split()
                       for l in service)]
    assert loud == [], f"jobs whose stop by a swap would alert: {loud}"


SHOW_JOB = {"Result": "timeout", "Description": "OpenInterests Mainnet - MVP 1 paper pilot (one run)",
            "Type": "oneshot", "Restart": "no"}
JOB = "openinterests-mainnet-paper.service"


def _job(m, tmp_path, double, now, show=SHOW_JOB, unit=JOB):
    return m.main([unit], env(tmp_path), show=lambda u: show, journal=lambda u: JOURNAL, clock=lambda: now,
                  transport=double, network_of=lambda e: "mainnet")


def test_a_job_that_fails_once_is_recorded_and_said_only_when_it_fails_again(tmp_path):
    """The paper run timed out once at 09:07 and 21:06 on 2026-12-15, the spot trades' collector once on each of two
    days: the next run passed, and each was a message. A job's one failure is recorded for its analysis; it is said
    when the same job fails again within two hours — a job that stays broken is still said, at its next run."""
    m, double = _load("momentum_unit_alert.py"), TelegramDouble(jeton=JETON, chat=CHAT)
    t0 = 1_800_000_000
    assert _job(m, tmp_path, double, t0) == 0
    assert double.envoyes == {} and len(_incidents(tmp_path)) == 1
    assert _job(m, tmp_path, double, t0 + 60) == 0                           # the next minute's run fails too
    assert len(double.envoyes) == 1 and len(_incidents(tmp_path)) == 2
    #: once more, eight days later: a first failure again
    assert _job(m, tmp_path, double, t0 + 8 * 86_400) == 0
    assert len(double.envoyes) == 1 and len(_incidents(tmp_path)) == 3
    #: another job's failure never counts for this one
    assert _job(m, tmp_path, double, t0 + 8 * 86_400 + 60, unit="openinterests-mainnet-spot-trades.service") == 0
    assert len(double.envoyes) == 1


def test_a_job_failing_once_a_day_is_said_at_its_third_failure_in_a_week(tmp_path):
    """Relecteur, 2026-12-17: a failure at the same run each day (the midnight paper run of 2026-11-08, twice more by
    2026-11-15) is never twice within two hours: it is said at its third within seven days."""
    m, double = _load("momentum_unit_alert.py"), TelegramDouble(jeton=JETON, chat=CHAT)
    t0 = 1_800_000_000
    for day in range(2):
        assert _job(m, tmp_path, double, t0 + 86_400 * day) == 0
    assert double.envoyes == {}
    assert _job(m, tmp_path, double, t0 + 86_400 * 2) == 0
    assert len(double.envoyes) == 1


def test_only_the_register_s_tail_is_read_and_an_unreadable_row_is_skipped(tmp_path):
    m = _load("momentum_unit_alert.py")
    state, t0 = tmp_path / "alerts", 1_800_000_000
    state.mkdir()
    old = '{"unit": "%s", "at_ms": %d, "journal": ["%s"]}\n' % (JOB, (t0 - 60) * 1000, "x" * (m.TAIL_BYTES + 10))
    (state / "incidents.jsonl").write_text(old + "\xff not json\n")
    assert m.failed_before(state, JOB, t0) is False                           # past the tail: not read
    with (state / "incidents.jsonl").open("a") as f:
        f.write('{"unit": "%s", "at_ms": %d}\n' % (JOB, (t0 - 60) * 1000))
    assert m.failed_before(state, JOB, t0) is True
    assert m.failed_before(tmp_path / "missing", JOB, t0) is True             # unread: said
    #: a row that is no object, a stamp that is no number: skipped, never a crash before the send
    (state / "incidents.jsonl").write_text('[1, 2]\n{"unit": "%s", "at_ms": "x"}\n' % JOB)
    assert m.failed_before(state, JOB, t0) is False


def test_the_ssh_keys_check_is_said_at_its_first_failure(tmp_path):
    """Adversarial review, 2026-12-17: keys changed then put back within five minutes fail one run only; for this
    check the one failure is the finding (docs/PILOTAGE.md: an SSH alert when the accepted keys change)."""
    m, double = _load("momentum_unit_alert.py"), TelegramDouble(jeton=JETON, chat=CHAT)
    show = {"Result": "exit-code", "Description": "OpenInterests Mainnet - the SSH keys it accepts", "Type": "oneshot",
            "Restart": "no"}
    assert _job(m, tmp_path, double, 1_800_000_000, show=show, unit="openinterests-mainnet-ssh-keys.service") == 0
    assert len(double.envoyes) == 1


@pytest.mark.parametrize("show", [
    {"Result": "start-limit-hit", "Description": "OpenInterests Mainnet - Telegram approval receiver",
     "Type": "simple", "Restart": "on-failure"},
    {"Result": "exit-code", "Description": "OpenInterests Mainnet - Break / Bounce", "Type": "oneshot",
     "Restart": "on-failure"},
    {"Result": "exit-code", "Description": "a unit whose type systemd did not say"},
], ids=["a permanent service", "a job that already retried by itself", "a type unread"])
def test_a_service_down_or_a_job_out_of_its_own_retries_is_said_at_its_first_failure(tmp_path, show):
    m, double = _load("momentum_unit_alert.py"), TelegramDouble(jeton=JETON, chat=CHAT)
    assert _job(m, tmp_path, double, 1_800_000_000, show=show) == 0
    assert len(double.envoyes) == 1
