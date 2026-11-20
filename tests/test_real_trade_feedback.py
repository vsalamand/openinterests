"""VINCENT'S FIRST MARKET ORDER FROM THE DESKTOP (Testnet, 2026-11-10), what he saw and what is fixed: the top bar left
when scrolling; a tab made the page jump to its top; the panel was empty while the order was sent; « +$0.00 » in red;
the chart shaded its whole pane under the candles; « To the stop » useless."""
from __future__ import annotations

from openinterests.app import asset_page, ui
from openinterests.research.momentum_breakout import chart


def test_the_top_bar_stays_on_a_desktop_while_the_page_scrolls():
    css = ui.assets()["oi.css"]
    assert ".top{padding:14px 24px 12px;border-bottom:1px solid rgba(255,255,255,.06);position:sticky;top:0;z-index:40;" in css


def test_a_tab_never_shortens_the_page_under_the_reader():
    assert 'box.style.minHeight=Math.max(box.offsetHeight,parseFloat(box.style.minHeight)||0)+"px"' in asset_page.SCRIPT


def test_an_order_sent_shows_what_it_sends_its_button_busy():
    state = {"coin": "BTC", "panel": "approved", "trade": {"direction": "long", "stop": "58250", "target": "126217"},
             "quote": {"qty": "0.00061", "leverage": 4}}
    html = asset_page.side_summary(state)
    html = html if isinstance(html, str) else "".join(x for x in html if isinstance(x, str))
    assert "Long · sending" in html and "$58,250" in html and "$126,217" in html and "0.00061 BTC" in html
    assert "4× isolated" in html and '<button type="button" class="go" aria-busy="true" disabled>Sending…</button>' in html


def test_a_p_and_l_s_sign_and_colour_are_its_cents():
    js = ui.assets()["oi.js"]
    assert 'var ct=Math.round(pnl*100);' in js and 'tn.classList.toggle("neg",ct<0)' in js and 'b.classList.toggle("loss",ct<0)' in js


def test_a_box_is_drawn_between_two_known_prices_only():
    js = chart.CHART_JS if hasattr(chart, "CHART_JS") else open(chart.__file__).read()
    assert "known(p.stop) && known(e0) ? new Box(p.stop, e0" in js and "known(p.target) && known(e0)" in js


def test_to_the_stop_left_the_panel_and_the_position_tab():
    assert "To the stop" not in asset_page.SUMMARY_ROWS and "To the stop" not in asset_page.POSITION_COLS
