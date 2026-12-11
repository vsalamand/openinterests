"""MAINNET SEEN FROM OUTSIDE (framing 91-reprise-en-main, lot 5; audit of 2026-12-11): a site down as a visitor sees it,
or a day with no backup kept, was said by nothing. `scripts/machine/outside_watch.py`, every five minutes on the Testnet
machine, says a check failing twice in a row once, and its recovery once, through Testnet's existing bot; the backup
workflow writes there the time its archive was kept. No network here: the fetch, the certificate and the send are
doubles."""
from __future__ import annotations

import importlib.util
import json
import re
import ssl
import urllib.error
from datetime import datetime, timezone
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
DEPLOY = ROOT / "deploy"
spec = importlib.util.spec_from_file_location("outside_watch", ROOT / "scripts" / "machine" / "outside_watch.py")
W = importlib.util.module_from_spec(spec)
spec.loader.exec_module(W)

PAGE = "<html><head><title>Open Interests: Trade like a machine</title></head></html>"
FAR = 60 * 86400


def at(text: str) -> float:
    return datetime.strptime(text, "%Y-%m-%d %H:%M").replace(tzinfo=timezone.utc).timestamp()


class Web:
    """The two sites as the test sets them: `{host: (status, page) | an exception}`."""

    def __init__(self):
        self.answers = {}

    def get(self, url):
        got = self.answers.get(url.split("/")[2], (200, PAGE))
        if isinstance(got, Exception):
            raise got
        return got


class Sent:
    def __init__(self, fail=None):
        self.texts, self.fail = [], fail

    def __call__(self, environ, text):
        if self.fail:
            raise self.fail
        self.texts.append(text)


def run(tmp_path, now, web, sent, *, expires_in=FAR, environ=None):
    env = {"OI_TG_TOKEN_AGENT": "123:abc", "OI_TG_CHAT_AGENT": "42", "OI_ALERT_STATE": str(tmp_path),
           **(environ or {})}
    return W.main([], env, clock=lambda: now, get=web.get, expires=lambda host: now + expires_in, send=sent)


def kept(tmp_path, when: float):
    (tmp_path / W.BACKUP_STAMP).write_text(f"{when:.0f}\n")


def test_a_site_down_is_said_once_after_two_passes_and_its_recovery_once(tmp_path):
    web, sent, now = Web(), Sent(), at("2026-12-11 12:00")
    kept(tmp_path, now)
    assert run(tmp_path, now, web, sent) == 0 and sent.texts == []
    web.answers["app.openinterests.trade"] = (502, "")
    assert run(tmp_path, now + 300, web, sent) == 0 and sent.texts == []          # one failure: nothing yet
    assert run(tmp_path, now + 600, web, sent) == 0
    assert len(sent.texts) == 1 and "app.openinterests.trade down" in sent.texts[0] and "HTTP 502" in sent.texts[0]
    for i in range(3, 8):                                                          # still down: said once
        assert run(tmp_path, now + 300 * i, web, sent) == 0
    assert len(sent.texts) == 1
    del web.answers["app.openinterests.trade"]
    assert run(tmp_path, now + 3000, web, sent) == 0
    assert len(sent.texts) == 2 and "app.openinterests.trade back" in sent.texts[1]
    assert run(tmp_path, now + 3300, web, sent) == 0 and len(sent.texts) == 2


def test_one_failed_pass_then_a_good_one_says_nothing(tmp_path):
    web, sent, now = Web(), Sent(), at("2026-12-11 12:00")
    kept(tmp_path, now)
    web.answers["openinterests.trade"] = urllib.error.URLError(OSError("Connection refused"))
    run(tmp_path, now, web, sent)
    web.answers.clear()
    run(tmp_path, now + 300, web, sent)
    web.answers["openinterests.trade"] = urllib.error.URLError(OSError("Connection refused"))
    run(tmp_path, now + 600, web, sent)
    assert sent.texts == []


@pytest.mark.parametrize("answer, expires_in, said", [
    ((502, ""), FAR, "HTTP 502"),
    ((200, "<html>Bad gateway</html>"), FAR, "answered 200 without its page"),
    (urllib.error.URLError(OSError("Name or service not known")), FAR, "unreachable: Name or service not known"),
    (urllib.error.URLError(ssl.SSLCertVerificationError("certificate has expired")), FAR, "TLS refused"),
    ((200, PAGE), 5 * 86400, "certificate expires in 5.0 days"),
])
def test_what_a_visitor_would_meet_is_a_problem(answer, expires_in, said):
    now = at("2026-12-11 12:00")
    got = W.site_problem("https://app.openinterests.trade/", "<title>Open Interests", now,
                         get=lambda url: (_ for _ in ()).throw(answer) if isinstance(answer, Exception) else answer,
                         expires=lambda host: now + expires_in)
    assert got is not None and got.startswith(said), got
    assert W.site_problem("https://app.openinterests.trade/", "<title>Open Interests", now,
                          get=lambda url: (200, PAGE), expires=lambda host: now + FAR) is None


def test_a_utc_day_without_a_backup_is_said_at_two_the_next_morning(tmp_path):
    """2026-12-02: backup.yml ran at 2026-12-01 21:00 UTC, then 2026-12-03 02:13. Said at 02:00 UTC on the 3rd, 26 hours
    after the day without an archive began; the check above it (30 hours) said nothing."""
    kept(tmp_path, at("2026-12-01 21:00"))
    assert W.backup_problem(tmp_path, at("2026-12-03 01:55"), 0) is None
    got = W.backup_problem(tmp_path, at("2026-12-03 02:00"), 0)
    assert got == "no archive kept for 2026-12-02; last archive kept 2026-12-01 21:00 UTC"


def test_the_measured_schedule_says_the_one_missing_day_and_nothing_else(tmp_path):
    """backup.yml's scheduled starts, read from GitHub (gh run list, 2026-11-21 to 2026-12-10): 8 to 15 hours late, one
    day without a run. Replayed every five minutes: one alert, for 2026-12-02, and its recovery; no other."""
    starts = ["2026-11-21 10:59", "2026-11-22 11:22", "2026-11-23 12:36", "2026-11-24 13:41", "2026-11-25 12:52",
              "2026-11-26 12:30", "2026-11-27 12:16", "2026-11-28 11:42", "2026-11-29 11:54", "2026-11-30 13:37",
              "2026-12-01 21:00", "2026-12-03 02:13", "2026-12-04 04:14", "2026-12-05 11:55", "2026-12-06 11:52",
              "2026-12-07 13:21", "2026-12-08 14:23", "2026-12-09 16:40", "2026-12-10 18:07"]
    #: kept about four minutes after the start (the backup job's measured length)
    kept_at = [at(s) + 240 for s in starts]
    web, sent = Web(), Sent()
    t, end, i = kept_at[0], at("2026-12-11 12:00"), 0
    while t < end:
        while i < len(kept_at) and kept_at[i] <= t:
            kept(tmp_path, kept_at[i])
            i += 1
        run(tmp_path, t, web, sent)
        t += 300
    assert len(sent.texts) == 2, sent.texts
    assert plain(sent.texts[0]).startswith("Backup late: no archive kept for 2026-12-02")
    assert plain(sent.texts[1]) == "Backup kept again: no archive was kept for 2026-12-02."


def test_a_run_the_next_day_before_two_still_says_the_missing_day(tmp_path):
    """Review of 59a158d4: the last archive 2026-12-01 21:04, none on the 2nd, the next run on the 3rd at 01:30, before
    the 02:00 deadline: the 2nd is said at once, in one message, and nothing more after."""
    web, sent = Web(), Sent()
    kept(tmp_path, at("2026-12-01 21:04"))
    t = at("2026-12-01 21:05")
    while t < at("2026-12-03 01:30"):
        run(tmp_path, t, web, sent)
        t += 300
    assert sent.texts == []
    kept(tmp_path, at("2026-12-03 01:30"))
    while t < at("2026-12-04 12:00"):
        run(tmp_path, t, web, sent)
        t += 300
    assert len(sent.texts) == 1, sent.texts
    assert "Backup late: no archive kept for 2026-12-02" in plain(sent.texts[0])


def test_days_missed_after_an_alert_are_named_at_the_recovery(tmp_path):
    """Said at 02:00 on the 3rd for the 2nd; the run comes back on the 4th: the recovery names the 2nd and the 3rd."""
    web, sent = Web(), Sent()
    kept(tmp_path, at("2026-12-01 21:04"))
    t = at("2026-12-01 21:05")
    while t < at("2026-12-04 10:00"):
        run(tmp_path, t, web, sent)
        t += 300
    assert len(sent.texts) == 1 and "no archive kept for 2026-12-02" in plain(sent.texts[0])
    kept(tmp_path, at("2026-12-04 10:00"))
    run(tmp_path, t, web, sent)
    assert len(sent.texts) == 2 and "Backup kept again" in plain(sent.texts[1])
    assert "2026-12-02, 2026-12-03" in plain(sent.texts[1])


def test_a_garbled_http_answer_is_a_site_problem_not_a_dead_pass(tmp_path):
    """Review of 59a158d4: `http.client.HTTPException` (BadStatusLine, IncompleteRead, LineTooLong) is no OSError — it
    killed the pass before its state was written, and nothing was ever said."""
    import http.client
    web, sent, now = Web(), Sent(), at("2026-12-11 12:00")
    kept(tmp_path, now)
    web.answers["app.openinterests.trade"] = http.client.BadStatusLine("garbage")
    assert run(tmp_path, now, web, sent) == 0
    assert run(tmp_path, now + 300, web, sent) == 0
    assert len(sent.texts) == 1 and "app.openinterests.trade down" in sent.texts[0]
    assert "bad HTTP answer" in sent.texts[0]


def test_the_backup_message_says_the_run_not_mainnet_s_archive_alone():
    """Review of 59a158d4: the stamp is written by the Testnet leg after its upload; it measures the backup run (both
    machines' legs), never Mainnet's archive alone, which its own `/fail` says."""
    got = plain(W.message("backups", "no archive kept for 2026-12-02; last archive kept 2026-12-01 21:04 UTC"))
    assert got.startswith("Backup late: no archive kept for 2026-12-02") and "Mainnet backup" not in got


def plain(text: str) -> str:
    import html
    return html.unescape(re.sub(r"<[^>]+>", "", text)).replace("⚠️ ", "").replace("✅ ", "")


def test_without_a_stamp_the_watch_s_first_pass_stands_in(tmp_path):
    web, sent, first = Web(), Sent(), at("2026-12-11 12:00")
    run(tmp_path, first, web, sent)
    assert json.loads((tmp_path / W.STATE).read_text())["since"] == first
    run(tmp_path, at("2026-12-13 01:55"), web, sent)
    assert sent.texts == []
    run(tmp_path, at("2026-12-13 02:00"), web, sent)
    run(tmp_path, at("2026-12-13 02:05"), web, sent)
    assert len(sent.texts) == 1 and "no archive recorded on this machine yet" in sent.texts[0]


def test_an_alert_that_cannot_leave_fails_the_unit_and_is_tried_again(tmp_path, capsys):
    web, now = Web(), at("2026-12-11 12:00")
    kept(tmp_path, now)
    web.answers["openinterests.trade"] = (503, "")
    run(tmp_path, now, web, Sent())
    assert run(tmp_path, now + 300, web, Sent(fail=OSError("telegram down"))) == 1
    assert "alert NOT sent" in capsys.readouterr().err
    sent = Sent()
    assert run(tmp_path, now + 600, web, sent) == 0 and len(sent.texts) == 1
    #: no bot settings: the same, said, never a silent pass
    web.answers["openinterests.trade"] = (200, PAGE)
    assert run(tmp_path, now + 900, web, Sent(), environ={"OI_TG_TOKEN_AGENT": ""}) == 1


def test_a_dry_run_sends_and_records_nothing(tmp_path, capsys):
    web, sent, now = Web(), Sent(), at("2026-12-11 12:00")
    web.answers["openinterests.trade"] = (502, "")
    env = {"OI_TG_TOKEN_AGENT": "123:abc", "OI_TG_CHAT_AGENT": "42", "OI_ALERT_STATE": str(tmp_path)}
    for _ in range(3):
        assert W.main(["--dry-run"], env, clock=lambda: now, get=web.get, expires=lambda h: now + FAR, send=sent) == 0
    assert sent.texts == [] and not (tmp_path / W.STATE).exists()
    assert "openinterests.trade: HTTP 502" in capsys.readouterr().out


def test_the_sites_watched_are_mainnet_s_two_public_names():
    assert [u for u, _ in W.SITES] == ["https://openinterests.trade/", "https://app.openinterests.trade/"]


def _section(text: str, name: str) -> list:
    lines, inside = [], False
    for line in text.splitlines():
        if line.startswith("["):
            inside = line.strip() == f"[{name}]"
        elif inside and line and not line.startswith("#"):
            lines.append(line)
    return lines


def test_the_units_run_on_testnet_with_its_bot_only_and_alert_when_they_fail():
    service = (DEPLOY / "openinterests-outside-watch.service").read_text()
    assert "OnFailure=openinterests-alert@%n.service" in _section(service, "Unit")
    run_ = _section(service, "Service")
    assert "EnvironmentFile=/etc/openinterests/approval.env" in run_
    assert "Environment=OI_ALERT_STATE=/var/lib/openinterests/alerts" in run_
    assert any(l.endswith("scripts/machine/outside_watch.py") for l in run_ if l.startswith("ExecStart="))
    assert "testnet.env" not in service and "HL_" not in service and "/openinterests/.env" not in service
    timer = _section((DEPLOY / "openinterests-outside-watch.timer").read_text(), "Timer")
    assert "OnCalendar=*-*-* *:01/5:30 UTC" in timer


def test_never_on_the_machine_it_watches_and_kept_when_testnet_stops():
    s = importlib.util.spec_from_file_location("mainnet_units_for_watch", DEPLOY / "mainnet" / "units.py")
    mainnet_units = importlib.util.module_from_spec(s)
    s.loader.exec_module(mainnet_units)
    assert {"openinterests-outside-watch.service", "openinterests-outside-watch.timer"} <= set(mainnet_units.LEFT_OUT)
    assert not {"openinterests-outside-watch.service", "openinterests-outside-watch.timer"} & set(mainnet_units.RENDERED)
    assert "openinterests-outside-watch.*) continue" in (DEPLOY / "testnet-stop.sh").read_text()
    assert "systemctl enable --now openinterests-outside-watch.timer" in (DEPLOY / "install-alerts.sh").read_text()


def test_the_backup_writes_the_time_its_testnet_archive_was_kept_after_keeping_it():
    flow = yaml.safe_load((ROOT / ".github" / "workflows" / "backup.yml").read_text())
    steps = flow["jobs"]["backup"]["steps"]
    keep = next(i for i, s in enumerate(steps) if "gh release upload" in s.get("run", ""))
    stamp = next(i for i, s in enumerate(steps) if "/var/lib/openinterests/alerts/backup-kept" in s.get("run", ""))
    step = steps[stamp]
    assert stamp > keep and step["if"] == "matrix.machine == 'testnet'" and step["continue-on-error"] is True
    assert step["env"] == {"VPS_KEY": "${{ secrets.VPS_SSH_KEY }}"}
    assert "MAINNET" not in str(step) and "OI_BACKUP_PING_URL" not in str(step)
    #: the file the watch reads, written whole
    assert re.search(r"date -u \+%s > /var/lib/openinterests/alerts/backup-kept\.tmp && mv "
                     r"/var/lib/openinterests/alerts/backup-kept\.tmp /var/lib/openinterests/alerts/backup-kept",
                     step["run"])
    assert W.BACKUP_STAMP == "backup-kept"
