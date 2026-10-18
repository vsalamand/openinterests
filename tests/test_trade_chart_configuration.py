"""THE TRADE PAGE AND THE CARD OF A 1H ENTRY ON A DAILY CONFIGURATION, LOT 7a (timeframe mandate §2, D1, proof 6): the
record of the hand-derived scene (`test_strategies_hourly_engine`: AVAX's Daily A–B–C, its 1h breakout at 05:00) —

- carries what the chart draws: its letters on the configuration's unit, its B and C named on a shorter one, the
  trigger's level named on its own;
- on the 1H chart, « B · Daily », « C · Daily » and « 6-candle high » are named in the chart, never in the price
  column, and no letter is drawn; on the Daily chart, no name;
- its Telegram card's picture is on 1H: the engine keeps the 1h candles of a live 1H entry at each pass."""
from __future__ import annotations

import json

import pytest

from openinterests.research import recommendations as recs
from openinterests.research.momentum_breakout import chart
from openinterests.research.strategies import engine
from tests.test_strategies_arming import BREAK, CONF, H, daily
from tests.test_strategies_hourly_engine import hours, pass_at, put_in_service, root  # noqa: F401 — the fixture

DAY = engine.DAY


@pytest.fixture
def issued(root):
    put_in_service(root)
    pass_at(root, CONF)
    pass_at(root, BREAK)
    [r] = engine.recommendations(root)
    return root, r


def test_the_record_carries_its_configuration_s_unit_and_its_named_levels(issued):
    _root, r = issued
    t = r["trigger"]
    assert (t["timeframe"], t["abc_timeframe"]) == ("1h", "Daily")
    assert [(x["title"], x["price"], x["timeframe"], x["kind"]) for x in t["named"]] == [
        ("B · Daily", 12.0, "Daily", "configuration"), ("C · Daily", 9.0, "Daily", "configuration"),
        ("6-candle high", 11.1, "1h", "trigger")]


def test_the_chart_s_payload_puts_the_letters_on_their_unit(issued):
    _root, r = issued
    p = chart.trigger_payload(r["trigger"], short=False)
    assert p["abc_tf_s"] == 86400 and all(x["time"] % 86400 == 0 for x in p["abc"])
    assert [(x["title"], x["tf_s"], x["kind"]) for x in p["named"]] == [
        ("B · Daily", 86400, "configuration"), ("C · Daily", 86400, "configuration"), ("6-candle high", 3600, "trigger")]
    #: a record written before: its A·B·C on the 4h, nothing named
    old = chart.trigger_payload({"timeframe": "4h", "signal_close_ms": BREAK, "abc": r["trigger"]["abc"]}, short=False)
    assert "abc_tf_s" not in old and "named" not in old and all(x["time"] % 14400 == 0 for x in old["abc"])


def _drawn(r, candles, tf, tf_s) -> list:
    from playwright.sync_api import sync_playwright
    f = recs.as_fiche(r, events=[], now_ms=BREAK + H)
    trig = chart.trigger_payload(r["trigger"], short=False)
    p = chart.payload(f, candles, mode="pre", until_ms=BREAK + H, step_ms=tf_s * 1000)
    p.update(tf=tf, tf_s=tf_s, trigger=trig, abc=trig["abc"], abc_tf_s=trig["abc_tf_s"])
    html = ('<!doctype html><html><body style="background:#000"><div id="c" style="width:390px;height:300px"></div>'
            '<script>' + chart.VENDOR.read_text() + chart.DRAW_JS
            + f'window.__c = oiDrawChart(document.getElementById("c"), {json.dumps(p)}, {{web: true}});</script></body></html>')
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        page = b.new_page()
        page.set_content(html)
        page.wait_for_timeout(600)
        got = page.evaluate("[].slice.call(document.querySelectorAll('.oinamed')).filter(function (n) { return !n.hidden; })"
                            ".map(function (n) { return n.textContent; })")
        b.close()
    return got


@pytest.mark.render
def test_on_the_1h_chart_the_configuration_is_named_in_the_chart_and_on_the_daily_nothing_is(issued):
    pytest.importorskip("playwright.sync_api")
    _root, r = issued
    hourly = [k for k in hours(BREAK) if k["t"] + H <= BREAK]
    assert _drawn(r, hourly, "1H", 3600) == ["B · Daily", "C · Daily", "6-candle high"]
    days = [k for k in daily() if k["t"] + DAY <= BREAK]
    assert _drawn(r, days, "1D", 86400) == []


def test_the_card_s_picture_is_on_1h_from_the_candles_the_engine_keeps(issued):
    root, r = issued
    f = recs.as_fiche(r, events=[], now_ms=BREAK + H)
    assert chart.card_timeframe(f) == "1h"
    tf, rows = chart.card_candles(root, f, now_ms=BREAK + H)
    assert tf == "1h" and rows[-1]["t"] + H == BREAK and len(rows) == 300
    other = recs.as_fiche(dict(r, trigger=dict(r["trigger"], timeframe="4h")), events=[], now_ms=BREAK + H)
    assert chart.card_timeframe(other) == "4h"


def test_the_page_s_4h_candles_are_kept_at_the_hour_it_is_issued(tmp_path, monkeypatch):
    """BREAK is 05:00, no 4h close: the trade page reads kept 4h candles — kept at that pass, never left without a
    chart until 08:00."""
    from tests.test_strategies_hourly_engine import put_in_service as pis
    from openinterests.research.strategies import momentum, store
    import json as _json
    monkeypatch.setattr(store, "cadence", lambda v: None)
    store.seed(tmp_path)
    (tmp_path / "capital.json").write_text(_json.dumps({"reference_usd": "500", "set_at": "2026-09-01T00:00:00.000Z"}))
    store.deactivate(tmp_path, momentum.ID, now="2026-09-01T00:00:00.000Z")
    pis(tmp_path)
    flat = [{"t": t, "o": 11, "h": 11.2, "l": 10.8, "c": 11} for t in range(CONF - 240 * engine.H4, BREAK, engine.H4)]

    def read(coin, interval, start, end, pacer=None):
        if interval == "4h":
            return flat
        return daily() if interval == "1d" else hours(end // H * H)

    def contexts(pacer=None, sizes=False):
        return {"t_ms": BREAK + 60_000, "ctx": {"AVAX": ("1", "11", "11", "0", "1000000000")}, "sizes": {"AVAX": 2}}
    for T in (CONF, BREAK):
        engine.pass_close(tmp_path, now_ms=T + 120_000, read=read, contexts=contexts, oi_at=lambda c, t: (None, None))
    assert chart.load_candles(tmp_path, "AVAX") and chart.kept_close(tmp_path, "AVAX") == BREAK // engine.H4 * engine.H4


@pytest.mark.render
def test_the_card_s_picture_names_b_c_and_the_trigger_as_the_page(issued):
    """Vincent, 2026-10-18: « Dans l'image Telegram, nommer B, C et le déclencheur comme sur la page »: the card's 1H
    picture names them in the chart, no letter drawn; a 4h picture of a record before names nothing."""
    pytest.importorskip("playwright.sync_api")
    from playwright.sync_api import sync_playwright
    root, r = issued
    f = recs.as_fiche(r, events=[], now_ms=BREAK + H)
    tf, rows = chart.card_candles(root, f, now_ms=BREAK + H)
    p = chart.card_payload(f, rows, now_ms=BREAK + H, tf=tf)
    assert p["trigger"]["named"] and p["abc_tf_s"] == 86400
    before = chart.card_payload(recs.as_fiche(dict(r, trigger={k: v for k, v in r["trigger"].items() if k != "named"}),
                                              events=[], now_ms=BREAK + H), rows, now_ms=BREAK + H, tf=tf)
    assert "trigger" not in before and "abc_tf_s" not in before
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        page = b.new_page(viewport={"width": 540, "height": 360})
        page.set_content(chart.standalone_html(p))
        page.wait_for_function("window.__drawn === true", timeout=20000)
        page.wait_for_timeout(500)
        got = page.evaluate("[].slice.call(document.querySelectorAll('.oinamed')).filter(function (n) { return !n.hidden; })"
                            ".map(function (n) { return n.textContent; })")
        #: in the chart's typeface, never the browser's serif default (seen on the retouched checkpoint B card)
        face = page.evaluate("getComputedStyle(document.querySelector('.oinamed')).fontFamily")
        b.close()
    assert got == ["B · Daily", "C · Daily", "6-candle high"] and face.endswith("sans-serif")
