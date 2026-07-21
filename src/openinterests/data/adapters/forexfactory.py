from __future__ import annotations

from openinterests.data.http import get_json

FF_CAL = "https://nfs.faireconomy.media/ff_calendar_thisweek.json"
_UA = {"User-Agent": "Mozilla/5.0"}


def fetch_calendar(*, getter=get_json) -> list:
    return getter(FF_CAL, headers=_UA)
