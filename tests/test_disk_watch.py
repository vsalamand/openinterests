"""THE DISK SAID BEFORE IT IS FULL (incident of 2026-12-21: Mainnet's 29 GB root filesystem full at 15:29 UTC, 90
releases never pruned, and nothing said it while it filled).

What it must hold (adversarial review of #1805, C1 and C2): said apart from the heartbeat, whose own signal stays what
it was; once when the root filesystem crosses 80 %, once again when it is back under 75 %, nothing in between; through
Telegram, never an incident line every five minutes; a deployment's peak (a release built before the prune) never
read; its state written only when there is room, and nothing breaks when there is none."""
from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
DEPLOY = ROOT / "deploy"
JETON, CHAT = "jeton-disk", 424242


def _load():
    spec = importlib.util.spec_from_file_location("disk_watch", ROOT / "scripts" / "machine" / "disk_watch.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Sent:
    def __init__(self, fail=None):
        self.texts, self.fail = [], fail

    def __call__(self, environ, text):
        if self.fail:
            raise self.fail
        self.texts.append(text)


def _env(tmp_path):
    return {"OI_TG_TOKEN_AGENT": JETON, "OI_TG_CHAT_AGENT": str(CHAT), "OI_ALERT_STATE": str(tmp_path / "alerts")}


def _pass(m, tmp_path, pct, sent, held=lambda: None):
    return m.main([], _env(tmp_path), used=lambda: pct, held=held, send=sent)


def test_said_once_on_the_way_up_and_once_on_the_way_down_nothing_in_between(tmp_path):
    m, sent = _load(), Sent()
    for pct in (60, 79):
        assert _pass(m, tmp_path, pct, sent) == 0
    assert sent.texts == []
    assert _pass(m, tmp_path, 80, sent) == 0
    assert len(sent.texts) == 1 and "80 %" in sent.texts[0]
    for pct in (97, 100, 76, 75, 82):                  # still at or above 75: nothing more, whatever it does
        assert _pass(m, tmp_path, pct, sent) == 0
    assert len(sent.texts) == 1
    assert _pass(m, tmp_path, 74, sent) == 0
    assert len(sent.texts) == 2 and "74 %" in sent.texts[1]
    for pct in (74, 79, 60):
        assert _pass(m, tmp_path, pct, sent) == 0
    assert len(sent.texts) == 2
    assert _pass(m, tmp_path, 81, sent) == 0 and len(sent.texts) == 3


def test_while_a_deployment_holds_its_lock_the_disk_is_not_read(tmp_path, capsys):
    """A release built before the prune is a peak of one swap: never read, never said."""
    m, sent = _load(), Sent()

    def used():
        raise AssertionError("read during a deployment")
    assert m.main([], _env(tmp_path), used=used, held=lambda: "/run/oi-mainnet-swap.lock", send=sent) == 0
    assert sent.texts == [] and not (tmp_path / "alerts").exists()
    assert "/run/oi-mainnet-swap.lock" in capsys.readouterr().out


def test_a_message_that_cannot_leave_records_nothing_and_the_next_pass_says_it(tmp_path, capsys):
    m = _load()
    assert _pass(m, tmp_path, 90, Sent(fail=OSError("telegram down"))) == 0
    assert "NOT sent" in capsys.readouterr().err
    sent = Sent()
    assert _pass(m, tmp_path, 90, sent) == 0 and len(sent.texts) == 1


def test_a_state_that_cannot_be_written_breaks_nothing(tmp_path, capsys):
    m, sent = _load(), Sent()
    (tmp_path / "alerts").write_text("a file where the folder should be")
    assert _pass(m, tmp_path, 95, sent) == 0 and len(sent.texts) == 1
    assert "state not recorded" in capsys.readouterr().err


def test_without_the_bot_s_settings_it_says_so_and_records_nothing(tmp_path, capsys):
    m = _load()
    assert m.main([], {"OI_ALERT_STATE": str(tmp_path / "alerts")}, used=lambda: 90, held=lambda: None,
                  send=Sent()) == 0
    assert "NOT sent" in capsys.readouterr().err and not (tmp_path / "alerts" / m.STATE).exists()


def test_a_key_in_the_environment_is_refused(tmp_path):
    m = _load()
    env = {**_env(tmp_path), "HL_PRIVATE_KEY": "0x" + "1" * 64}
    assert m.main([], env, used=lambda: 90, held=lambda: None, send=Sent()) == 2


def test_the_disk_is_read_as_df_reads_it_the_root_s_reserve_not_counted_free(monkeypatch):
    """`df`'s Use%: used over used plus what an unprivileged writer still has (the app's user got ENOSPC first, on
    2026-12-21, while root's reserve kept journald writing), rounded up."""
    m = _load()

    class Fs:
        f_blocks, f_bfree, f_bavail = 1000, 250, 200
    monkeypatch.setattr(m.os, "statvfs", lambda path: Fs)
    assert m.used_pct() == 79                           # 750 / 950 = 78.9 %


def test_a_lock_is_read_held_from_the_kernel_s_list_never_taken(tmp_path):
    """Taking the deployment's lock, even for an instant, would refuse a swap starting then: /proc/locks is read."""
    m = _load()
    lock, free = tmp_path / "swap.lock", tmp_path / "deploy.lock"
    lock.write_text("")
    free.write_text("")
    st = os.stat(lock)
    dev = f"{os.major(st.st_dev):02x}:{os.minor(st.st_dev):02x}"
    proc = tmp_path / "locks"
    proc.write_text(f"1: FLOCK  ADVISORY  WRITE 4242 {dev}:{st.st_ino} 0 EOF\n"
                    f"2: -> FLOCK  ADVISORY  WRITE 4243 {dev}:{st.st_ino} 0 EOF\n")
    assert m.busy((str(free), str(tmp_path / "absent.lock"), str(lock)), proc) == str(lock)
    assert m.busy((str(free),), proc) is None
    assert m.busy((str(lock),), tmp_path / "unreadable") is None


def _section(text: str, name: str) -> list:
    out, inside = [], False
    for line in text.splitlines():
        s = line.strip()
        if s.startswith("[") and s.endswith("]"):
            inside = s == f"[{name}]"
        elif inside and s and not s.startswith("#"):
            out.append(s)
    return out


def test_its_unit_runs_every_five_minutes_with_the_bot_s_settings_only():
    service = (DEPLOY / "openinterests-disk-watch.service").read_text()
    assert "OnFailure=openinterests-alert@%n.service" in _section(service, "Unit")
    s = _section(service, "Service")
    assert "Type=oneshot" in s and "EnvironmentFile=/etc/openinterests/approval.env" in s
    assert "Environment=OI_ALERT_STATE=/var/lib/openinterests/alerts" in s
    assert any(x.endswith("scripts/machine/disk_watch.py") for x in s if x.startswith("ExecStart="))
    assert "testnet.env" not in service and "HL_" not in service and "/openinterests/.env" not in service
    timer = _section((DEPLOY / "openinterests-disk-watch.timer").read_text(), "Timer")
    assert "OnCalendar=*-*-* *:01/5:00 UTC" in timer


def test_on_mainnet_it_runs_in_the_alert_s_sandbox_with_mainnet_s_bot():
    spec = importlib.util.spec_from_file_location("units", DEPLOY / "mainnet" / "units.py")
    units = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(units)
    lines = units.units(DEPLOY)["openinterests-mainnet-disk-watch.service"].splitlines()
    for line in ("EnvironmentFile=/etc/openinterests-mainnet/approval.env",
                 "Environment=OI_ALERT_STATE=/var/lib/openinterests-mainnet-alerts",
                 "StateDirectory=openinterests-mainnet-alerts", "ProtectSystem=strict", "CapabilityBoundingSet=",
                 "OnFailure=openinterests-mainnet-alert@%n.service"):
        assert line in lines, line
    assert not [x for x in lines if x.startswith(("User=", "DynamicUser=", "ReadWritePaths="))], lines
