"""THE ACTIVE STRATEGIES' ENGINE, DEPLOYED (activation mandate lots 2–3; a deploy/ change ratified
by Vincent): the engine's unit reads no environment file — no key, no token — after each 4h
close, after Momentum's detection; only the cards' unit reads the bot's token; the installer
enables the timer and touches no other service."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENGINE = (ROOT / "deploy" / "openinterests-strategies-engine.service").read_text()
TIMER = (ROOT / "deploy" / "openinterests-strategies-engine.timer").read_text()
CARDS = (ROOT / "deploy" / "openinterests-recommendations-notify.service").read_text()
INSTALL = (ROOT / "deploy" / "install-strategies-engine.sh").read_text()


def _lines(text):
    return [line for line in text.splitlines() if line and not line.startswith("#")]


def test_the_engine_reads_no_key_and_runs_after_momentum_s_detection():
    lines = _lines(ENGINE)
    assert "ExecStart=/root/openinterests/.venv/bin/python /root/openinterests/scripts/machine/strategies_engine.py" in lines
    assert not [x for x in lines if x.startswith("EnvironmentFile")]
    assert "OnCalendar=*-*-* 00,04,08,12,16,20:02:00 UTC" in _lines(TIMER)          # Momentum's detection at :00:05
    assert "ExecStartPost=/bin/systemctl start --no-block openinterests-recommendations-notify.service" in lines


def test_only_the_cards_read_the_bot_s_token():
    lines = _lines(CARDS)
    assert "EnvironmentFile=/etc/openinterests/approval.env" in lines
    assert "ExecStart=/root/openinterests/.venv/bin/python /root/openinterests/scripts/machine/recommendations_notify.py" in lines


def test_the_installer_enables_the_timer_and_touches_nothing_else():
    commands = [x.strip() for x in _lines(INSTALL) if x.strip().startswith(("systemctl", "install ", "for ", "done"))]
    assert "systemctl enable --now openinterests-strategies-engine.timer" in commands
    assert not [x for x in commands if any(s in x for s in ("approval.service", "trader", "restart", "momentum-detect", "dashboard"))]
