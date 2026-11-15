"""THE PAPER PILOT'S START TIMEOUT HOLDS THE DAY'S CHANGE (incident openinterests-paper.service, 2026-11-08 and once more
by 2026-11-15: the 00:00:10 run wrote its page at 00:00:59 and was killed at 00:01:00 by its 50 s timeout, waiting on the
midnight reads of the 1-vCPU VPS). Ratified by Vincent on 2026-11-15 (« go pour 2 »): a margin, never a second run at
once — a oneshot still running is not started again by its timer, so a slow midnight run only delays the next minute."""
from __future__ import annotations

import re
from pathlib import Path

UNIT = Path(__file__).resolve().parents[1] / "deploy" / "openinterests-paper.service"
TIMER = UNIT.with_suffix(".timer")


def _value(text: str, key: str) -> str:
    return re.search(rf"^{key}=(.+)$", text, re.M).group(1).strip()


def test_a_midnight_run_has_the_margin_of_a_second_minute_never_a_second_run():
    unit = UNIT.read_text()
    assert _value(unit, "Type") == "oneshot"                  # a run still going is never started a second time
    assert 100 <= int(_value(unit, "TimeoutStartSec")) <= 115   # the day's change, under two minutes
    assert _value(TIMER.read_text(), "OnCalendar") == "*:*:10"
