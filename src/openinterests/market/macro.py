"""THE MACRO RELEASES' CALENDAR (epic-pre-order-review, technical design 2.8.0, S7: AD-120; PRD 4.5 « Sources », 20:
« Scheduled events: earnings for stock perps, US macro releases »). A release jumps price past a stop: a stop does not
cap a gap. Three releases, as their publishers date them:
- the FOMC's decision, at 14:00 America/New_York on the meeting's second day (federalreserve.gov, « Meeting calendars »,
  2026 and 2027);
- the CPI and the Employment Situation (payrolls), at 08:30 America/New_York (bls.gov, « Schedule of releases »,
  2026 and 2027).

Read 2026-12-20. Outside those two years the calendar is not covered (`covered`): G8 is not read, never silent; the
list is written again each December beside the market hours' (`market.sessions`). Earnings are not in it: no free
source was proven (AD-120: on a stock perp G8 is never silent). Pure: no clock, no file, no network; every instant in
UTC milliseconds."""
from __future__ import annotations

from datetime import date, datetime, time, timezone
from functools import lru_cache
from zoneinfo import ZoneInfo

NY = ZoneInfo("America/New_York")
FOMC, CPI, PAYROLLS = "FOMC", "CPI", "Payrolls"
#: THE YEARS WRITTEN
YEARS = (2026, 2027)
#: THE FOMC'S DECISIONS: each meeting's second day (federalreserve.gov)
FOMC_DAYS = ("2026-01-28", "2026-03-18", "2026-04-29", "2026-06-17", "2026-07-29", "2026-09-16", "2026-10-28",
             "2026-12-09", "2027-01-27", "2027-03-17", "2027-04-28", "2027-06-09", "2027-07-28", "2027-09-15",
             "2027-10-27", "2027-11-17")
#: THE CONSUMER PRICE INDEX (bls.gov)
CPI_DAYS = ("2026-01-13", "2026-02-13", "2026-03-11", "2026-04-10", "2026-05-12", "2026-06-10", "2026-07-14",
            "2026-08-12", "2026-09-11", "2026-10-14", "2026-11-10", "2026-12-10", "2027-01-13", "2027-02-11",
            "2027-03-10", "2027-04-13", "2027-05-12", "2027-06-10", "2027-07-14", "2027-08-11", "2027-09-14",
            "2027-10-14", "2027-11-10", "2027-12-10")
#: THE EMPLOYMENT SITUATION (bls.gov)
PAYROLLS_DAYS = ("2026-01-09", "2026-02-11", "2026-03-06", "2026-04-03", "2026-05-08", "2026-06-05", "2026-07-02",
                 "2026-08-07", "2026-09-04", "2026-10-02", "2026-11-06", "2026-12-04", "2027-01-08", "2027-02-05",
                 "2027-03-05", "2027-04-02", "2027-05-07", "2027-06-04", "2027-07-02", "2027-08-06", "2027-09-03",
                 "2027-10-08", "2027-11-05", "2027-12-03")
AT = {FOMC: time(14, 0), CPI: time(8, 30), PAYROLLS: time(8, 30)}
DAYS = {FOMC: FOMC_DAYS, CPI: CPI_DAYS, PAYROLLS: PAYROLLS_DAYS}


def _ms(day: str, at: time) -> int:
    return int(datetime.combine(date.fromisoformat(day), at, NY).timestamp() * 1000)


@lru_cache(maxsize=1)
def releases() -> tuple:
    """Every release written, `(at_ms, name)`, in time order."""
    return tuple(sorted((_ms(d, AT[name]), name) for name, days in DAYS.items() for d in days))


def covered(at_ms: int) -> bool:
    """Whether the calendar holds the instant's year and the next one's first week (a swing window crossing a new year
    reads the next year's releases)."""
    y = datetime.fromtimestamp(at_ms / 1000, timezone.utc).year
    late = datetime.fromtimestamp((at_ms + 7 * 86_400_000) / 1000, timezone.utc).year
    return y in YEARS and late in YEARS


def next_within(at_ms: int, span_ms: int) -> "tuple[int, str] | None":
    """The first release strictly after `at_ms` and at most `span_ms` later, `(at_ms, name)`; None when there is none."""
    for t, name in releases():
        if t > at_ms:
            return (t, name) if t - at_ms <= span_ms else None
    return None


def in_text(name: str, delta_ms: int) -> str:
    """« CPI in 5h », « CPI in 25h » under 48 hours (whole hours, at least 1), else « FOMC in 3 days » (whole days)."""
    hours = delta_ms // 3_600_000
    if hours < 48:
        return f"{name} in {max(1, hours)}h"
    return f"{name} in {delta_ms // 86_400_000} days"
