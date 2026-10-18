"""THE ACTIVE STRATEGIES' ENGINE, DEPLOYED (activation mandate lots 2–3; a deploy/ change ratified
by Vincent): the engine's unit reads no environment file — no key, no token — every hour, waiting
for no detection (Momentum's retired, timeframe mandate §5, lot 6); only the cards' unit reads the
bot's token; the installer enables the timer and touches no other service."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENGINE = (ROOT / "deploy" / "openinterests-strategies-engine.service").read_text()
TIMER = (ROOT / "deploy" / "openinterests-strategies-engine.timer").read_text()
CARDS = (ROOT / "deploy" / "openinterests-recommendations-notify.service").read_text()
INSTALL = (ROOT / "deploy" / "install-strategies-engine.sh").read_text()


def _lines(text):
    return [line for line in text.splitlines() if line and not line.startswith("#")]


def test_the_engine_reads_no_key_and_waits_for_no_detection():
    """Timeframe mandate §5, lot 6: Momentum's detection retired, the engine's unit no longer waits for its record."""
    lines = _lines(ENGINE)
    assert "ExecStart=/root/openinterests/.venv/bin/python /root/openinterests/scripts/machine/strategies_engine.py" in lines
    assert not [x for x in lines if x.startswith("EnvironmentFile")]
    assert "OnCalendar=*-*-* *:02:00 UTC" in _lines(TIMER)                          # one hourly timer (§4)
    assert not [x for x in lines if "OI_WAIT_DETECTION_S" in x]                     # no wait for a retired detection
    assert "Environment=OI_APPROVAL_DIR=/var/lib/openinterests/approval" in lines   # read only: the declined ones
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


def _script():
    import importlib.util
    spec = importlib.util.spec_from_file_location("se3", ROOT / "scripts" / "machine" / "strategies_engine.py")
    se = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(se)
    return se


def _attempt(tmp_path, monkeypatch, start_ms, wait_s=300):
    """One attempt of the unit with no record of Momentum's detection: a clock that the sleeps move on; returns the
    seconds slept and the seconds from the attempt's start to the judgment."""
    from openinterests.research.strategies import engine, store
    se = _script()
    root = tmp_path / str(start_ms)
    store.seed(root)
    now = [start_ms / 1000]
    slept, judged = [], []

    def sleep(s):
        slept.append(s)
        now[0] += s

    def pass_close(root, *, now_ms, **kw):
        judged.append(now_ms / 1000 - start_ms / 1000)
        return {"close_ms": now_ms, "status": "done", "issued": 0, "strategies": []}
    monkeypatch.setattr(engine, "pass_close", pass_close)
    assert se.main([], {"OI_MOMENTUM_DIR": str(root), "OI_WAIT_DETECTION_S": str(wait_s)}, clock=lambda: now[0],
                   sleep=sleep, pacer=object(), read=None, contexts=None) == 0
    return sum(slept), judged


def test_the_engine_judges_at_once_without_momentum_s_detection(tmp_path, monkeypatch):
    """Timeframe mandate §5, lot 6: the detection retired, nothing waits for its record — at a 4h close, the pass
    judges at the attempt's start, whatever the environment still names; the script imports no detection."""
    from datetime import datetime, timezone
    close = int(datetime(2026, 10, 9, 12, tzinfo=timezone.utc).timestamp() * 1000)
    assert _attempt(tmp_path, monkeypatch, close + 120_000, wait_s=900) == (0, [0])
    text = (ROOT / "scripts" / "machine" / "strategies_engine.py").read_text()
    assert "detect" not in text.replace("detection", "") and "OI_WAIT_DETECTION_S" not in text


def test_a_pass_and_its_retries_end_within_its_hour():
    """Timeframe mandate §4: three attempts at their timeout, two pauses between them, before the next hour's pass."""
    def seconds(key, unit=ENGINE):
        return int(next(x for x in _lines(unit) if x.startswith(key + "=")).split("=", 1)[1])
    assert seconds("StartLimitBurst") * seconds("TimeoutStartSec") + 2 * seconds("RestartSec") < 3600
    assert seconds("StartLimitIntervalSec") >= 3600
