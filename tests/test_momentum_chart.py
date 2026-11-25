"""THE MOMENTUM CHART (Vincent, 2026-10-04): TradingView Lightweight Charts on
the detection's own 4h candles; before the trade only what was known when the
chart is sent, after it the position from its fill (ChatGPT's review)."""
from __future__ import annotations

import copy
import json
from decimal import Decimal as D
from pathlib import Path

import pytest

from openinterests.market import chart
from openinterests.orders import record as rec

HERE = Path(__file__).parent / "fixtures" / "momentum"
H4 = chart.H4_MS
PLAN = json.loads((HERE / "btc_plan.json").read_text())
#: the BTC plan's detection: the 4h candle opened at 00:00 UTC closed at 04:00
CLOSE = rec.ms("2026-10-03T04:00:00.000Z")


def candles(last_open, n=60, price=84000):
    return [{"t": last_open - (n - 1 - i) * H4, "o": D(price), "h": D(price + 300),
             "l": D(price - 300), "c": D(price + 50)} for i in range(n)]


def test_the_detection_s_candles_are_kept_and_read_back(tmp_path):
    cs = candles(CLOSE - H4)
    chart.save_candles(tmp_path, {"BTC": cs, "xyz:BRENTOIL": cs[:3]}, close_ms=CLOSE)
    assert chart.load_candles(tmp_path, "BTC") == cs
    assert len(chart.load_candles(tmp_path, "xyz:BRENTOIL")) == 3
    assert chart.load_candles(tmp_path, "ETH") == []


def test_before_the_trade_nothing_after_the_moment_it_is_sent():
    """The 06:00 card shows the candles closed by 06:00, the plan price and the
    buy limit — no candle still forming, no fill even when one exists later."""
    later = copy.deepcopy(PLAN)
    later["execution"]["declared"] = {"entry_price": "85000", "at": "2026-10-03T06:04:38.468Z",
                                      "size": "0.001", "venue": "Hyperliquid Testnet"}
    cs = candles(CLOSE + 2 * H4)                 # two candles after the detection's close
    p = chart.payload(later, cs, mode="pre", until_ms=CLOSE)
    assert p["bars"][-1]["time"] * 1000 + H4 == CLOSE
    assert (p["entry"], p["entry_label"]) == (float(PLAN["execution"]["suggested"]["entry_price"]),
                                              "Plan price")
    assert p["limit"] == float(PLAN["entry_window"]["max_price"])
    assert p["from"] * 1000 == CLOSE - H4
    with pytest.raises(ValueError):
        chart.payload(PLAN, cs, mode="pre")


def test_after_the_fill_the_position_starts_at_the_fill():
    f = copy.deepcopy(PLAN)
    f["execution"]["declared"] = {"entry_price": "85000", "at": "2026-10-03T06:04:38.468Z",
                                  "size": "0.001", "venue": "Hyperliquid Testnet"}
    p = chart.payload(f, candles(CLOSE + 2 * H4), mode="post")
    assert (p["entry"], p["entry_label"], p["limit"]) == (85000.0, "Entry", None)
    assert p["from"] * 1000 == CLOSE                       # the 04:00 UTC candle holds the fill
    assert [m["name"] for m in p["abc"]] == ["A", "B", "C"]
    with pytest.raises(ValueError):
        chart.payload(PLAN, candles(CLOSE), mode="post")


def test_the_page_script_inlines_the_library_and_reaches_no_host():
    s = chart.script("c", chart.payload(PLAN, candles(CLOSE - H4), mode="pre", until_ms=CLOSE))
    assert s.count("<script") == 1 and " src=" not in s
    assert "TradingView Lightweight Charts" in s and "oiDrawChart(document.getElementById(\"c\")" in s
    assert "</script>" not in s[:-len("</script>")]


def _awaiting(tmp_path, f=None):
    store = rec.Store(tmp_path)
    store.save(f or copy.deepcopy(PLAN))
    return store


def test_the_cards_pictures_follow_the_plans_awaiting_a_decision(tmp_path):
    _awaiting(tmp_path)
    chart.save_candles(tmp_path, {"BTC": candles(CLOSE - H4)}, close_ms=CLOSE)
    drawn = []

    def render(p, path):
        drawn.append(p)
        Path(path).write_bytes(b"png")
    out = chart.refresh_pictures(tmp_path, now_ms=CLOSE + 60_000, render=render)
    assert out["rendered"] == [PLAN["plan_id"]] and drawn[0]["mode"] == "pre"
    assert drawn[0]["bars"][-1]["time"] * 1000 + H4 == CLOSE
    #: the same close: kept; a newer close: drawn again
    assert chart.refresh_pictures(tmp_path, now_ms=CLOSE + 120_000, render=render)["kept"] \
        == [PLAN["plan_id"]]
    chart.save_candles(tmp_path, {"BTC": candles(CLOSE)}, close_ms=CLOSE + H4)
    assert chart.refresh_pictures(tmp_path, now_ms=CLOSE + H4 + 1, render=render)["rendered"] \
        == [PLAN["plan_id"]]
    #: decided: removed
    f = rec.Store(tmp_path).load(PLAN["plan_id"])
    f["status"] = "closed"
    rec.Store(tmp_path).save(f)
    out = chart.refresh_pictures(tmp_path, now_ms=CLOSE + H4 + 2, render=render)
    assert out["removed"] == [PLAN["plan_id"]]
    assert not chart.picture_path(tmp_path, PLAN["plan_id"]).exists()


def test_a_picture_that_fails_is_named_and_a_plan_without_candles_is_skipped(tmp_path):
    _awaiting(tmp_path)
    assert chart.refresh_pictures(tmp_path, now_ms=CLOSE, render=None)["skipped"] \
        == [PLAN["plan_id"]]
    chart.save_candles(tmp_path, {"BTC": candles(CLOSE - H4)}, close_ms=CLOSE)

    def broken(p, path):
        raise RuntimeError("no browser")
    out = chart.refresh_pictures(tmp_path, now_ms=CLOSE + 1, render=broken)
    assert out["failed"] == {PLAN["plan_id"]: "RuntimeError: no browser"}


@pytest.mark.render
def test_the_picture_is_really_drawn_by_a_headless_browser(tmp_path):
    """Launched by hand where a Chromium exists (the VPS, this Mac with
    PLAYWRIGHT_BROWSERS_PATH): a skip would be a failure."""
    png = chart.render_png(chart.payload(PLAN, candles(CLOSE - H4), mode="pre", until_ms=CLOSE),
                           tmp_path / "card.png")
    data = png.read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n" and len(data) > 10_000


def test_the_pictures_run_after_each_pass_without_key_and_bounded_in_memory():
    """Started after each pass of the engine and of « Scan now » — the detection that started them is retired
    (timeframe mandate §5, lot 6) —, installed with the engine's units."""
    import re
    deploy = Path(__file__).resolve().parents[1] / "deploy"
    unit = (deploy / "openinterests-momentum-charts.service").read_text()
    keys = dict(re.findall(r"^(\w+)=(.*)$", unit, re.M))
    assert "EnvironmentFile" not in keys and "testnet.env" not in unit
    assert keys["MemoryMax"] == "600M" and keys["Type"] == "oneshot"
    assert "scripts/machine/momentum_charts.py" in keys["ExecStart"]
    for name in ("openinterests-strategies-engine.service", "openinterests-strategies-scan.service"):
        assert "ExecStartPost=/bin/systemctl start --no-block openinterests-momentum-charts.service" in \
            (deploy / name).read_text().splitlines(), name
    assert "openinterests-momentum-charts.service" in (deploy / "install-strategies-engine.sh").read_text()
    assert "openinterests-momentum-charts.service" in (deploy / "install-momentum.sh").read_text()


def test_the_script_refuses_a_key_and_says_a_failed_picture(tmp_path, capsys):
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "momentum_charts", Path(__file__).resolve().parents[1] / "scripts" / "machine" / "momentum_charts.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    assert m.main({"OI_MOMENTUM_DIR": str(tmp_path), "HL_AGENT_KEY": "x"}) == 2
    _awaiting(tmp_path)
    chart.save_candles(tmp_path, {"BTC": candles(CLOSE - H4)}, close_ms=CLOSE)

    def broken(p, path):
        raise RuntimeError("no browser")
    assert m.main({"OI_MOMENTUM_DIR": str(tmp_path)}, clock=lambda: CLOSE / 1000 + 1,
                  render=broken) == 1
    assert "picture failed: " + PLAN["plan_id"] in capsys.readouterr().err


# -- the web chart of the frozen UX (Vincent, 2026-10-05; 09-screener-home, UX-FIGEE) --------

@pytest.mark.parametrize("price, dec", [(84409, 0), (179.28, 2), (102.59, 2), (1.9596, 4),
                                        (0.38157, 5), (0.006413, 6), (0.00004, 6)])
def test_the_price_axis_has_the_market_s_own_precision(price, dec):
    """Five significant figures, six decimals at most — Hyperliquid's own rule.
    Two fixed decimals showed every CRV level as « 0.40 »."""
    assert chart.price_decimals(price) == dec


def test_the_payload_carries_its_precision_and_the_picture_ignores_it():
    p = chart.payload(PLAN, candles(CLOSE - H4), mode="pre", until_ms=CLOSE)
    assert p["dec"] == 0                                    # BTC, about 84,050
    assert "precision: p.dec" in chart.DRAW_JS and "o.web" in chart.DRAW_JS


def test_the_web_switch_offers_15m_first_and_opens_on_4h():
    bar = chart.switch_bar("tf")
    assert [label for label, _tf, _s in chart.TIMEFRAMES] == ["15M", "1H", "4H", "1D", "1W"]
    assert bar.index(">15M<") < bar.index(">4H<") and 'data-tf="4h" data-s="14400" class="on"' in bar


def test_the_web_chart_draws_with_the_web_options_and_the_card_picture_without():
    p = chart.payload(PLAN, candles(CLOSE - H4), mode="pre", until_ms=CLOSE)
    #: on its block's surface (Vincent, 2026-10-16), price and CVD panes alike
    assert "oiDrawChart(el, q, {web: true, bg: OI_SURFACE})" in chart.web_script("c", "tf", p)
    assert f'var OI_SURFACE = "{chart.SURFACE}";' in chart.library() and "background: {color: OI_SURFACE}" in chart.CVD_JS
    assert "{web: true}" not in chart.script("c", p)


def test_a_closed_trade_is_framed_on_its_period():
    """The trade's chart stops its zones at the exit's candle and frames the
    trade: sixteen candles before the entry, six after the exit."""
    f = copy.deepcopy(PLAN)
    f["execution"]["declared"] = {"entry_price": "85000", "at": "2026-10-03T06:04:38.468Z",
                                  "size": "0.001", "venue": "Hyperliquid Testnet"}
    cs = candles(CLOSE + 10 * H4)
    p = chart.closed(chart.payload(f, cs, mode="post"), exit_ms=CLOSE + 3 * H4 + 1234)
    times = [b["time"] for b in p["bars"]]
    assert p["to"] * 1000 == CLOSE + 3 * H4
    assert p["frame"] == {"from": times.index(p["from"]) - 16, "to": times.index(p["to"]) + 6}



def test_a_trade_closed_in_the_candle_still_open_is_framed_on_the_last_kept_one():
    """DOGE #15, 2026-10-06 18:38 UTC: stopped inside the 16:00 candle, not kept until it
    closes. Its page must render — framed on the last kept candle — never stop every
    live page with « … is not in list »."""
    f = copy.deepcopy(PLAN)
    f["execution"]["declared"] = {"entry_price": "85000", "at": "2026-10-03T06:04:38.468Z",
                                  "size": "0.001", "venue": "Hyperliquid Testnet"}
    cs = candles(CLOSE + 2 * H4)
    p = chart.closed(chart.payload(f, cs, mode="post"), exit_ms=CLOSE + 3 * H4 + 1234)
    times = [b["time"] for b in p["bars"]]
    assert p["to"] * 1000 == CLOSE + 3 * H4
    assert p["frame"] == {"from": times.index(p["from"]) - 16, "to": len(times) - 1 + 6}
    #: entered and stopped in the same open candle: framed on the last kept one too
    f["execution"]["declared"]["at"] = "2026-10-03T17:00:00.000Z"
    p = chart.closed(chart.payload(f, cs, mode="post"), exit_ms=CLOSE + 3 * H4 + 1234)
    assert p["frame"]["to"] == len(times) - 1 + 6 and p["frame"]["from"] <= len(times) - 1 - 16

@pytest.mark.render
def test_the_web_chart_shows_the_important_levels_above_the_target(tmp_path):
    """Drawn in a real browser: on the web, the entry, stop, Target and buy limit
    have no line of the plan's own (the zones say the trade, the page adds the held
    lines); the important levels above the Target keep their line and their value on
    the axis (Vincent, 2026-10-06), never their name since 2026-10-13 (the price
    column holds prices only), the nearest obstacle no longer; the price now keeps
    its line and value."""
    from playwright.sync_api import sync_playwright
    f = copy.deepcopy(PLAN)
    f["target"]["obstacles"] = [{"price": "84900"}]
    p = chart.payload(f, candles(CLOSE - H4), mode="pre", until_ms=CLOSE)
    html = ('<!doctype html><html><body><div id="c" style="width:390px;height:300px"></div><script>'
            + chart.VENDOR.read_text() + chart.DRAW_JS
            + f'window.__c = oiDrawChart(document.getElementById("c"), {json.dumps(p)}, {{web: true}});'
            + '</script></body></html>')
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        page = b.new_page()
        page.set_content(html)
        lines = page.evaluate("window.__c.oiLines")
        last = page.evaluate("window.__c.oiLast")
        b.close()
    assert lines == [{"price": k["price"], "axis": True, "title": ""} for k in p["keys"]]
    assert p["keys"] and all(k["price"] > float(f["target"]["price"]) for k in p["keys"])
    assert last is True


def test_the_web_chart_completes_its_kept_candles_with_hyperliquid_s_latest():
    """The price line is the price now: the browser reads the 4h candles since the
    last kept one — and all the history before them within the chart's share of the
    minute (2026-11-25) — not on a closed trade's chart, framed on its period."""
    js = chart.SWITCH_JS
    assert 'interval: "4h", startTime: from' in js and "if (p.to) return;" in js
    assert "from = wide ? oiCandleStart(now, 14400, OI_CANDLES_ALL) : last" in js
