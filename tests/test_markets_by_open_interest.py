"""MARKETS BY OPEN INTEREST (Vincent, 2026-10-13, reviews 17-designer-review, Markets v1 « by OI level »; every market
since the manual trade process' lot 0): the rows ordered by Hyperliquid's open interest in dollars, largest first —
never by volume —; on a desktop the columns Open interest · OI 24h (in base units, from the capture 24 hours before) ·
Funding · 24h vol · Last price, no Status; on a phone « OI $82.3M » under the name, the price at the right. A figure
not read is « — », never a zero."""
from __future__ import annotations

import re
from decimal import Decimal as D

from openinterests.research.momentum_breakout import ui
from tests.test_momentum_ui import SUN_0601, rows


def cap(**coins):
    """`coin=(mark, 24h volume, open interest in base units, funding)`."""
    return {"t_ms": SUN_0601, "ctx": {c: [str(oi), str(m), str(m), str(f), str(v)]
                                      for c, (m, v, oi, f) in coins.items()}}


def test_rows_are_ordered_by_open_interest_in_dollars_never_by_volume():
    c = cap(AAVE=("180", 9e7, "1000000", "0.00001"), SUI=("1", 2e7, "9500000", "-0.000099"),
            ZRO=("2.0248", 4.3e7, "40645000", "-0.000016"))
    #: by volume it would be AAVE, ZRO, SUI
    assert rows(ui.markets_body([], capture=c)) == ["AAVE", "ZRO", "SUI"]


def test_the_desktop_columns_and_the_phone_line():
    c = cap(ZRO=("2.0248", 4.32e7, "40645000", "-0.000016"))
    before = {"ZRO": D("42604000")}
    body = ui.markets_body([], capture=c, oi_before=before)
    head, row = body.split('class="lh d"')[1].split("</div>", 1)
    assert re.findall(r"<span[^>]*>([^<]*)</span>", head) == [
        "Asset", "Open interest", "OI 24h", "Funding", "24h vol", "Last price"]
    assert "Status" not in body and "Asset · Open interest" in body and "RR" not in body
    cells = re.findall(r'<span class="col[^"]*"[^>]*>([^<]*)</span>', row)
    assert cells == ["$82.3M", "−4.6 %", "−0.0016 %", "$43.2M", "$2.0248"]
    assert '<div class="sub oi">OI $82.3M</div>' in body and '<div class="px" data-px>$2.0248</div>' in body


def test_a_figure_not_read_is_a_dash_and_the_row_comes_last():
    c = cap(SUI=("1", 2e7, "9500000", "0"))
    body = ui.markets_body([], capture=c, held={"AAVE": {"size": D("1")}})
    assert rows(body) == ["SUI", "AAVE"]
    aave = body.split('data-coin="AAVE"')[1]
    assert '<div class="sub oi">OI —</div>' in aave and "$0" not in aave
    assert '<span class="col n">—</span>' in body.split('data-coin="SUI"')[1]       # no capture 24 h before


def test_the_open_interests_24_hours_before_come_from_the_nearest_capture(tmp_path):
    from openinterests.research.momentum_breakout import capture
    for t, oi in ((SUN_0601 - 86_400_000 - 300_000, "10"), (SUN_0601 - 86_400_000 + 60_000, "11")):
        capture.append(tmp_path, {"t_ms": t, "ctx": {"ZRO": [oi, "2", "2", "0", "1"]}})
    assert capture.open_interests_at(tmp_path, SUN_0601 - 86_400_000) == {"ZRO": D("11")}
    assert capture.open_interests_at(tmp_path, SUN_0601) == {}                       # none within ten minutes
