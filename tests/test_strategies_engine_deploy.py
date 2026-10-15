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
    assert "Environment=OI_WAIT_DETECTION_S=900" in lines                           # then its record, or 15 min
    assert "ExecStartPost=/bin/systemctl start --no-block openinterests-recommendations-notify.service" in lines


def test_only_the_cards_read_the_bot_s_token():
    lines = _lines(CARDS)
    assert "EnvironmentFile=/etc/openinterests/approval.env" in lines
    assert "ExecStart=/root/openinterests/.venv/bin/python /root/openinterests/scripts/machine/recommendations_notify.py" in lines


def test_the_installer_enables_the_timer_and_touches_nothing_else():
    commands = [x.strip() for x in _lines(INSTALL) if x.strip().startswith(("systemctl", "install ", "for ", "done"))]
    assert "systemctl enable --now openinterests-strategies-engine.timer" in commands
    assert not [x for x in commands if any(s in x for s in ("approval.service", "trader", "restart", "momentum-detect", "dashboard"))]


def test_the_cards_pictures_are_drawn_after_each_pass_of_the_engine_and_of_scan_now():
    """Vincent, 2026-10-15: the cards had lost their chart — the pictures were drawn only after Momentum's
    detection, before the engine issued anything. Every pass that issues recommendations starts them."""
    scan = (ROOT / "deploy" / "openinterests-strategies-scan.service").read_text()
    for unit in (ENGINE, scan):
        assert "ExecStartPost=/bin/systemctl start --no-block openinterests-momentum-charts.service" in _lines(unit)


def test_the_engine_waits_for_momentum_s_detection_record_then_reads_anyway(tmp_path):
    import importlib.util
    spec = importlib.util.spec_from_file_location("se2", ROOT / "scripts" / "machine" / "strategies_engine.py")
    se = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(se)
    from datetime import datetime, timezone
    close = int(datetime(2026, 10, 9, 12, tzinfo=timezone.utc).timestamp() * 1000)
    assert not se.detection_done(tmp_path, close)
    (tmp_path / "scans").mkdir()
    (tmp_path / "scans" / "scan-h4-2026-10-09T12.json").write_text("{}")  # the detection's record of the 12:00 close
    assert se.detection_done(tmp_path, close)
    slept = []
    from openinterests.research.strategies import store
    store.seed(tmp_path / "late")
    from openinterests.research.strategies import momentum
    store.deactivate(tmp_path / "late", momentum.ID, now="2026-10-09T12:00:00.000Z")   # nothing to read here
    assert se.main([], {"OI_MOMENTUM_DIR": str(tmp_path / "late"), "OI_WAIT_DETECTION_S": "600"}, clock=lambda: (close + 120_000) / 1000,
                   sleep=slept.append, pacer=object(), read=None, contexts=None) == 0
    assert sum(slept) == 600                                               # waited, then went on
