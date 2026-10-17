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
    assert "OnCalendar=*-*-* *:02:00 UTC" in _lines(TIMER)                          # one hourly timer (§4)
    assert "Environment=OI_WAIT_DETECTION_S=300" in lines                           # at a 4h close, Momentum's record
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
    assert sum(slept) == 480                                               # until 10 min after the close, then went on


def _script():
    import importlib.util
    spec = importlib.util.spec_from_file_location("se3", ROOT / "scripts" / "machine" / "strategies_engine.py")
    se = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(se)
    return se


def _attempt(tmp_path, monkeypatch, start_ms, wait_s=300):
    """One attempt of the unit with no record of Momentum's detection: a clock that the sleeps move on; returns the
    seconds slept and the seconds from the attempt's start to the judgment."""
    from openinterests.research.strategies import engine, momentum, store
    se = _script()
    root = tmp_path / str(start_ms)
    store.seed(root)
    store.deactivate(root, momentum.ID, now="2026-10-09T12:00:00.000Z")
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


def test_without_momentum_s_record_the_judgment_runs_within_the_attempt_and_a_retry_waits_no_more(tmp_path, monkeypatch):
    """Objection on #1008 (Vincent, 2026-10-18): a wait as long as the unit's timeout left the pass no time to judge,
    and each retry waited as long again. The wait ends at a deadline counted from the close: the first attempt
    judges within its budget, a retry judges at once, an hour that is not a 4h close never waits."""
    from datetime import datetime, timezone
    close = int(datetime(2026, 10, 9, 12, tzinfo=timezone.utc).timestamp() * 1000)
    timeout = 900
    waited, judged = _attempt(tmp_path, monkeypatch, close + 120_000)            # the timer, at :02
    assert waited == 180 and judged == [180] and judged[0] <= timeout - 600     # ten minutes left to judge
    retry = close + 120_000 + (timeout + 120) * 1000                              # after a timeout and its pause
    assert _attempt(tmp_path, monkeypatch, retry) == (0, [0])
    hour = close + 3_600_000 + 120_000                                            # 13:02: the 12:00 record still missing
    assert _attempt(tmp_path, monkeypatch, hour) == (0, [0])
def test_a_pass_and_its_retries_end_within_its_hour():
    """Timeframe mandate §4: three attempts at their timeout, two pauses between them, before the next hour's pass."""
    def seconds(key, unit=ENGINE):
        return int(next(x for x in _lines(unit) if x.startswith(key + "=")).split("=", 1)[1])
    assert seconds("StartLimitBurst") * seconds("TimeoutStartSec") + 2 * seconds("RestartSec") < 3600
    assert seconds("StartLimitIntervalSec") >= 3600


def _seconds(key, unit=ENGINE):
    return int(next(x for x in _lines(unit) if x.startswith(key + "=")).split("=", 1)[1].split()[0])


def test_the_unit_s_wait_leaves_its_first_attempt_ten_minutes_to_judge(tmp_path, monkeypatch):
    """Objection on #1008 (Vincent, 2026-10-18), on the unit's own figures: without Momentum's record, the first
    attempt judges after its wait with at least ten minutes of its timeout left; a retry judges at once."""
    from datetime import datetime, timezone
    close = int(datetime(2026, 10, 9, 12, tzinfo=timezone.utc).timestamp() * 1000)
    offset = int(next(x for x in _lines(TIMER) if x.startswith("OnCalendar=")).split(":")[1]) * 60
    wait_s, timeout = int(next(x for x in _lines(ENGINE) if "OI_WAIT_DETECTION_S=" in x).rsplit("=", 1)[1]), _seconds("TimeoutStartSec")
    waited, judged = _attempt(tmp_path, monkeypatch, close + offset * 1000, wait_s=wait_s)
    assert judged == [waited] and timeout - waited >= 600
    retry = close + (offset + timeout + _seconds("RestartSec")) * 1000
    assert _attempt(tmp_path, monkeypatch, retry, wait_s=wait_s) == (0, [0])
