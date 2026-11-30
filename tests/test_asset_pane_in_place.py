"""AN ASSET'S LEFT PANE STAYS CURRENT WHILE ITS PAGE IS OPEN (Vincent, 2026-11-27: « sur une page d'asset (ex. BTC),
au bout d'un moment la colonne de gauche se vide et affiche « data delayed » »). An asset's page is never written again
(its ticket: `ui`'s minute reload skips a page with `#oiprep`), while its pane's own clock judges the capture it was
drawn from (D4, `late_at`): fifteen minutes after that capture, the column emptied and said « Data delayed », whatever
the captures taken since. The rule, Markets' own: the minute's figures drawn in place — the pane reads Markets' facts
again each minute, with the capture's time, and judges that one."""
from __future__ import annotations

import re

import pytest

from openinterests.market import capture
from tests.test_asset_chart_in_place import _candles
from tests.test_asset_page import Served, browser, scene  # noqa: F401 — the fixture
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam

pytestmark = [pytest.mark.render, pytest.mark.journey]
ROWS = "() => document.querySelectorAll('aside.lp .rd .row[data-coin]').length"
LATE = "() => { const l = document.getElementById('oilate'); return !!l && !l.hidden; }"


def _scene(tmp_path):
    """The scene, its column « Open interest $ » — a level every capture reads, never a change needing a base."""
    from openinterests.app import columns
    s = scene(tmp_path)
    columns.save(s.root, {"columns": [dict(c) for c in columns.DEFAULT], "phone": 0}, at_ms=1)
    columns.save_scope(s.root, {"tf": "24h", "types": [], "where": []}, at_ms=1)
    _candles(s)
    return s


def _later_capture(s, minutes):
    """The captures go on, server side: the scene's clock `minutes` later, a capture taken then."""
    s.tn.sc.t += minutes * 60
    t = s.now_ms()
    capture.append(s.root, {"t_ms": t - 30_000, "ctx": {"AVAX": ["2000000", "10.6", "10.6", "-0.00001", "50000000"],
                                                         "BTC": ["30000", "100500", "100500", "0.00001", "3e9"]},
                            "prev_day": {"AVAX": "10", "BTC": "98000"}})


def _minutes(p, n):
    """`n` minutes of the page's time, a quarter of a minute at a jump (`clock.fast_forward`: each timer then due fired
    once — the pane's minute read of Markets' facts, its check of its capture's age every 15 s), then a real moment for
    the read to be answered. `run_for` fired every second's timers of the page, 1.5 s of real time a minute."""
    for _ in range(n):
        for _ in range(4):
            p.clock.fast_forward(15_000)
        p.wait_for_timeout(250)


@pytest.mark.parametrize("width", [1280, 400])
def test_the_left_pane_keeps_its_rows_past_its_first_capture_s_quarter_hour(tmp_path, sdk_types, browser, width):
    s = _scene(tmp_path)
    srv = Served(s, tmp_path)
    p = browser.new_page(viewport={"width": width, "height": 900})
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    p.clock.install(time=s.now_ms() / 1000)
    p.goto(srv.url())
    p.wait_for_function(ROWS + " >= 2", timeout=15000)
    assert not p.evaluate(LATE)
    #: the captures go on: one every few minutes, the last ten minutes after the page opened
    for _ in range(5):
        _later_capture(s, 2)
        _minutes(p, 2)
        p.wait_for_timeout(300)
    #: sixteen minutes after the page opened: past its first capture's quarter hour, never past the latest's
    _minutes(p, 6)
    p.wait_for_timeout(1500)
    p.clock.run_for(20_000)
    assert not p.evaluate(LATE), "the pane said « Data delayed » over current captures"
    assert p.evaluate(ROWS) >= 2, "the pane emptied"
    srv.server.shutdown()


def test_a_capture_really_late_still_empties_the_pane_and_says_it(tmp_path, sdk_types, browser):
    """D4 kept (validated 2026-11-09): no capture since, the pane past fifteen minutes says « Data delayed »."""
    s = _scene(tmp_path)
    srv = Served(s, tmp_path)
    p = browser.new_page(viewport={"width": 1280, "height": 900})
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    p.clock.install(time=s.now_ms() / 1000)
    p.goto(srv.url())
    p.wait_for_function(ROWS + " >= 2", timeout=15000)
    s.tn.sc.t += 16 * 60                                    # the server's minute too: its capture late
    _minutes(p, 16)
    p.wait_for_timeout(1500)
    p.clock.run_for(20_000)
    p.wait_for_function(LATE, timeout=5000)
    assert p.evaluate(ROWS) == 0
    srv.server.shutdown()
