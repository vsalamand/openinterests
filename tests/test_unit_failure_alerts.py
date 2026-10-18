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


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / "machine" / f"{name}.py")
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
    assert re.findall(r"systemctl enable[^\n]*", text) == ["systemctl enable --now openinterests-heartbeat.timer"]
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


def _send(m, tmp_path, double, now):
    return m.main([TRADER], env(tmp_path), show=lambda u: SHOW, journal=lambda u: JOURNAL,
                  transport=double, clock=lambda: now)


def test_a_failed_unit_is_formatted_and_sent_through_the_sender(tmp_path):
    double = TelegramDouble(jeton=JETON, chat=CHAT)
    assert _send(_load("momentum_unit_alert"), tmp_path, double, 1_800_000_000) == 0
    [sent] = [x["text"] for x in double.envoyes.values()]
    assert sent == ("⚠️ <b>OpenInterests - Momentum Breakout Testnet trader failed</b>\n"
                    "Result: exit-code · RuntimeError: the transport refused")


def test_a_unit_failing_every_minute_is_said_once_an_hour(tmp_path):
    m, double = _load("momentum_unit_alert"), TelegramDouble(jeton=JETON, chat=CHAT)
    t0 = 1_800_000_000
    for minute in range(60):
        assert _send(m, tmp_path, double, t0 + 60 * minute) == 0
    assert len(double.envoyes) == 1
    assert _send(m, tmp_path, double, t0 + 3600) == 0
    assert len(double.envoyes) == 2
    #: another unit is never silenced by the first one's hour
    assert m.main(["openinterests-approval.service"], env(tmp_path), show=lambda u: SHOW, journal=lambda u: [],
                  transport=double, clock=lambda: t0 + 3601) == 0
    assert len(double.envoyes) == 3


def test_a_throttle_it_cannot_write_never_silences_the_alert(tmp_path):
    blocked = tmp_path / "file"
    blocked.write_text("not a directory")
    double = TelegramDouble(jeton=JETON, chat=CHAT)
    m = _load("momentum_unit_alert")
    for _ in range(2):
        assert m.main([TRADER], {**env(), "OI_ALERT_STATE": str(blocked / "alerts")}, show=lambda u: SHOW,
                      journal=lambda u: JOURNAL, transport=double, clock=lambda: 1_800_000_000) == 0
    assert len(double.envoyes) == 2


# -- the external heartbeat ------------------------------------------------------------------------

URL = "https://hc-ping.com/0b7a6c1e-0000-4000-8000-000000000000"


class Pings:
    def __init__(self, fail=None):
        self.calls, self.fail = [], fail

    def __call__(self, url, body):
        self.calls.append((url, body))
        if self.fail:
            raise self.fail


def test_without_its_url_the_heartbeat_is_disabled_and_pings_nothing(capsys):
    pings = Pings()
    assert _load("heartbeat").main({}, ping=pings, failed=lambda: []) == 0
    assert pings.calls == []
    assert "disabled" in capsys.readouterr().out


def test_a_healthy_vps_pings_the_url():
    pings = Pings()
    assert _load("heartbeat").main({"OI_HEARTBEAT_URL": URL}, ping=pings, failed=lambda: []) == 0
    assert pings.calls == [(URL, "")]


def test_a_failed_unit_turns_the_ping_into_a_failure_naming_it():
    pings = Pings()
    failed = ["openinterests-momentum-follow.service", "openinterests-approval.service"]
    assert _load("heartbeat").main({"OI_HEARTBEAT_URL": URL + "/"}, ping=pings, failed=lambda: failed) == 0
    assert pings.calls == [(URL + "/fail", "openinterests-momentum-follow.service\nopeninterests-approval.service")]


def test_a_ping_that_cannot_leave_fails_the_unit_and_a_plain_http_url_is_refused():
    m = _load("heartbeat")
    assert m.main({"OI_HEARTBEAT_URL": URL}, ping=Pings(fail=OSError("down")), failed=lambda: []) == 1
    assert m.main({"OI_HEARTBEAT_URL": "http://hc-ping.com/x"}, ping=Pings(), failed=lambda: []) == 2


@pytest.mark.parametrize("line, expected", [
    ("openinterests-paper.service loaded failed failed OpenInterests - MVP 1", "openinterests-paper.service"),
    ("", None)])
def test_the_failed_units_are_read_from_systemd(line, expected):
    m = _load("heartbeat")
    assert m.parse_failed(line) == ([expected] if expected else [])


def test_the_heartbeat_units_are_optional_light_and_alert_too():
    service = (DEPLOY / "openinterests-heartbeat.service").read_text()
    assert "EnvironmentFile=-/etc/openinterests/heartbeat.env" in _section(service, "Service")
    assert ON_FAILURE in _section(service, "Unit")
    assert "approval.env" not in service and "testnet.env" not in service
    timer = _section((DEPLOY / "openinterests-heartbeat.timer").read_text(), "Timer")
    assert "OnCalendar=*-*-* *:04/5:00 UTC" in timer


# -- review of 2026-10-15: the hour is stamped only once the message is out ------------------------

def test_a_failed_send_never_silences_the_next_hour(tmp_path):
    """The stamp was written BEFORE the send: a Telegram outage at the first failure silenced the unit for an
    hour. Now the hour starts only once Telegram took the message."""
    from tests.l4_telegram_double import PanneTelegram
    m = _load("momentum_unit_alert")
    down = TelegramDouble(jeton=JETON, chat=CHAT, pannes={"send_message": "telegram down"})
    with pytest.raises(PanneTelegram):
        _send(m, tmp_path, down, 1_800_000_000)
    assert not (tmp_path / "alerts" / f"{TRADER}.said").exists()
    up = TelegramDouble(jeton=JETON, chat=CHAT)
    assert _send(m, tmp_path, up, 1_800_000_060) == 0
    assert len(up.envoyes) == 1
    assert (tmp_path / "alerts" / f"{TRADER}.said").read_text().strip() == "1800000060"


def test_a_dry_run_never_starts_the_hour(tmp_path):
    m, double = _load("momentum_unit_alert"), TelegramDouble(jeton=JETON, chat=CHAT)
    assert m.main(["--dry-run", TRADER], env(tmp_path), show=lambda u: SHOW, journal=lambda u: JOURNAL,
                  transport=double, clock=lambda: 1_800_000_000) == 0
    assert _send(m, tmp_path, double, 1_800_000_010) == 0
    assert len(double.envoyes) == 1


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
