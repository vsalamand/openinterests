"""MARKETS BY OPEN INTEREST (Vincent, 2026-10-13, reviews 17-designer-review, Markets v1 « by OI level »):
the rows ordered by Hyperliquid's open interest in dollars, largest first, a Long before a Short at equal
level — never by RR; on a desktop the columns Open interest · OI 24h (in base units, from the capture 24 hours
before) · Funding · 24h vol · Last price · Target · RR, no Status; on a phone the strategy and « OI $82.3M » under
the name, the price and the RR at the right. The RR stays, live; a figure not read is « — », never a zero."""
from __future__ import annotations

import re
from decimal import Decimal as D

from openinterests.research.momentum_breakout import ui
from tests.test_momentum_markets_sides import screener, short_plan
from tests.test_momentum_ui import SUN_0601, a_plan, rows


def cap(**coins):
    """`coin=(mark, 24h volume, open interest in base units, funding)`."""
    return {"t_ms": SUN_0601, "ctx": {c: [str(oi), str(m), str(m), str(f), str(v)]
                                      for c, (m, v, oi, f) in coins.items()}}


def plans():
    return [a_plan("AAVE", stop="170", target="200", price="180"),          # RR high, OI small
            a_plan("SUI", stop="0.9", target="1.4", price="1"),
            a_plan("ZRO", stop="1.9727", target="2.575", price="2.0248")]


def test_rows_are_ordered_by_open_interest_in_dollars_never_by_rr():
    c = cap(AAVE=("180", 1e7, "1000000", "0.00001"), SUI=("1", 2e7, "9500000", "-0.000099"),
            ZRO=("2.0248", 4.3e7, "40645000", "-0.000016"))
    #: by RR it would be ZRO (10.6), SUI (4.0), AAVE (2.0)
    assert rows(screener(plans(), c, now_ms=SUN_0601)) == ["AAVE", "ZRO", "SUI"]


def test_at_equal_open_interest_a_long_comes_before_a_short():
    long_, short = a_plan("AVAX", stop="10", target="13", price="11.18"), short_plan("AVAX")
    c = cap(AVAX=("11.18", 1e7, "1000", "0"))
    body = screener([short, long_], c, now_ms=SUN_0601)
    assert body.index('data-side="long"') < body.index('data-side="short"')


def test_the_desktop_columns_and_the_phone_line():
    c = cap(ZRO=("2.0248", 4.32e7, "40645000", "-0.000016"))
    before = {"ZRO": D("42604000")}
    body = ui.screener_body([plans()[2]], scan=None, capture=c, testnet_marks={"ZRO": D("2.02")}, now_ms=SUN_0601,
                            oi_before=before)
    head, row = body.split('class="lh d"')[1].split("</div>", 1)
    assert re.findall(r"<span[^>]*>([^<]*)</span>", head) == [
        "Asset", "Open interest", "OI 24h", "Funding", "24h vol", "Last price", "Target", "RR"]
    assert "Status" not in body and "Asset · Open interest" in body and "Last price · RR" in body
    cells = re.findall(r'<span class="col[^"]*"[^>]*>([^<]*)</span>', row)
    assert cells == ["$82.3M", "−4.6 %", "−0.0016 %", "$43.2M", "$2.0248", "$2.5750", "RR 10.6"]
    assert '<div class="sub oi">OI $82.3M</div>' in body and "RR 10.6" in body
    #: the strategy on its own line under the market, the RR coloured (Vincent, 2026-10-14)
    assert '<div class="sub named"><span class="by">Momentum Breakout Swing</span></div>' in body
    assert '<div class="fig pos" data-fig>RR 10.6</div>' in body


def test_a_figure_not_read_is_a_dash_and_the_row_comes_last():
    c = cap(SUI=("1", 2e7, "9500000", "0"))
    c["ctx"]["AAVE"] = None
    del c["ctx"]["AAVE"]
    body = screener([plans()[0], plans()[1]], c, now_ms=SUN_0601)
    assert rows(body) == ["SUI", "AAVE"]
    aave = body.split('data-coin="AAVE"')[1]
    assert '<div class="sub oi">OI —</div>' in aave
    assert '<span class="col n">—</span>' in body.split('data-coin="SUI"')[1]       # no capture 24 h before


def test_the_open_interests_24_hours_before_come_from_the_nearest_capture(tmp_path):
    from openinterests.research.momentum_breakout import capture
    for t, oi in ((SUN_0601 - 86_400_000 - 300_000, "10"), (SUN_0601 - 86_400_000 + 60_000, "11")):
        capture.append(tmp_path, {"t_ms": t, "ctx": {"ZRO": [oi, "2", "2", "0", "1"]}})
    assert capture.open_interests_at(tmp_path, SUN_0601 - 86_400_000) == {"ZRO": D("11")}
    assert capture.open_interests_at(tmp_path, SUN_0601) == {}                       # none within ten minutes
