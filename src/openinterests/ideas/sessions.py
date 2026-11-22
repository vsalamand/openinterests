"""THE THREE OPENINGS — Momentum Breakout Swing, mandate §2 and §7.

Asia at 09:00 Tokyo time and London at 08:00 London time, Monday to
Friday; the United States at 09:30 New York time, every day. Local time
zones and their daylight-saving changes apply. A scan is labelled with its
market's local time, then the Paris time the dashboard uses.
"""
from __future__ import annotations

from datetime import date, datetime, time, timezone
from zoneinfo import ZoneInfo

PARIS = ZoneInfo("Europe/Paris")
#: name → (label, city, zone, local time, days of the week it runs, Monday = 0)
SESSIONS = {
    "asia": ("Asia open", "Tokyo", ZoneInfo("Asia/Tokyo"), time(9, 0), range(5)),
    "london": ("London open", "London", ZoneInfo("Europe/London"), time(8, 0), range(5)),
    "us": ("US open", "New York", ZoneInfo("America/New_York"), time(9, 30), range(7)),
}


def runs_on(session: str, day: date) -> bool:
    return day.weekday() in SESSIONS[session][4]


def scan_instant(session: str, day: date) -> int:
    _, _, zone, at, _ = SESSIONS[session]
    return int(datetime.combine(day, at, tzinfo=zone).timestamp() * 1000)


def label(session: str, t_ms: int) -> str:
    name, city, zone, _, _ = SESSIONS[session]
    when = datetime.fromtimestamp(t_ms / 1000, timezone.utc)
    local, paris = when.astimezone(zone), when.astimezone(PARIS)
    return (f"{name} · {local:%a} {local.day} {local:%b}, {local:%H:%M} {city} "
            f"({paris:%H:%M} Paris)")
