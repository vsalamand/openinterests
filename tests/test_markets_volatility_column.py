"""VOLATILITY IN MARKETS AND DATA (Portfolio mandate rev. 3 §1.7, §7.9; the v9 mockups): a column and a criterion as RSI
14 and ADX 14 — ALWAYS ON 14 DAILY CANDLES, whatever the bar: the order size's measure —, under its title « Daily price
swing, 14 days », no unit; its value a % with one decimal and no tone; on the asset page Data's « Volatility · 1D »,
after the flows and before RSI 14 · 4H, the order size's own number (`chart.volatility_1d`); a market without it never
shown with a value."""
from __future__ import annotations

import re
from decimal import Decimal as D

from openinterests.app import asset_page
from openinterests.market import chart
from openinterests.app import columns, markets_filters
from openinterests.market import daily_cache
from openinterests.market import markets_facts as mf

from tests.test_markets_columns import BASES, CAP, FACTS, text
from tests.test_markets_facts import NOW, Reader, perps_rows, spot_rows

#: THE FACTS PASS'S VOLATILITY: BTC and WIF read, SUI too young (under 50 candles: unknown, nothing written)
VOL = {"BTC": {"1D": "2.96"}, "WIF": {"1D": "8.96"}}
EXTRA = {**FACTS, "markets": {c: {**v, **({"volatility": VOL[c]} if c in VOL else {})}
                              for c, v in FACTS["markets"].items()}}
COL = {"metric": "volatility", "order": "highest", "window": "1D"}


def board(scope=None):
    cfg = {"columns": [COL], "phone": 0, **({"scope": scope} if scope else {})}
    return columns.board(CAP, bases=BASES, extra=EXTRA, config=cfg).split('<script id="oidata"')[0]


def test_a_metric_always_on_the_daily_candles_its_three_words():
    m = columns.METRICS["volatility"]
    assert (m["name"], m["windows"], m["default"], m["source"], m["desc"]) == (
        "Volatility", ("1D",), "1D", "Hyperliquid", "Daily price swing, 14 days")
    assert "volatility" in columns.FROM_FACTS
    assert [columns.tf_window("volatility", tf) for tf in columns.TIMEFRAMES] == ["1D", "1D", "1D", "1D"]
    #: three or four words, each; a venue other than Hyperliquid said after them (metrics mandate §1.2: « Binance »)
    assert all(len(x["desc"].split(" · ")[0].split()) <= 5 for x in columns.METRICS.values())
    #: THE CVD SPOT'S VENUES ARE BEHIND ITS ⓘ ONLY (Vincent, 2026-12-01: « cache les toujours derrière des i »)
    assert all(x["desc"].endswith(" · Binance") == (x["source"] == "Binance" and m not in columns.VENUES_SAID)
               for m, x in columns.METRICS.items())
    assert all("Binance" not in columns.METRICS[m]["desc"] for m in columns.VENUES_SAID)


def test_its_value_a_percent_with_one_decimal_never_toned():
    assert columns.value_text("volatility", D("8.96")) == "9.0%"
    assert columns.value_text("volatility", D("0.41")) == "0.4%"
    assert columns.tone("volatility", D("8.96")) == ""


def test_the_column_ranks_the_markets_read_its_header_without_unit():
    page = board()
    assert re.findall(r'data-coin="([^"]+)"', page) == ["WIF", "BTC"]           # SUI not read: never shown
    assert '<div class="px cv">9.0%</div>' in page and '<div class="px cv">3.0%</div>' in page
    head = page.split('class="chd"')[1].split('class="row')[0]
    assert "> Volatility Daily price swing" in text(head) and "cmeta" not in head and "1D" not in text(head)
    assert '<div class="cdsc">Daily price swing, 14 days</div>' in head
    assert "2 markets · Hyperliquid" in text(page)
    #: WHATEVER THE BAR: 4h and 7d read the Daily too
    for tf in ("4h", "7d"):
        assert '<div class="px cv">9.0%</div>' in board({"tf": tf, "types": [], "where": []}), tf


def test_a_criterion_in_percent_on_the_daily_candles_whatever_the_bar():
    crit = {"metric": "volatility", "op": "at_least", "v": ["3"]}
    assert markets_filters.chip_text(crit) == "Volatility · 1D ≥ 3%"
    assert markets_filters.label(crit) == "Volatility · 1D"
    t = columns.facts(CAP, BASES, EXTRA)
    scope = {"tf": "24h", "types": [], "where": [crit]}
    #: JUDGED AS SHOWN (lot 2, fifth review): BTC's 2.96 reads « 3.0% » and holds ≥ 3; at 3.5 % only WIF
    assert [c for c in t if columns.admit(t[c], scope) == "in"] == ["BTC", "WIF"]
    high = dict(scope, where=[dict(crit, v=["3.5"])])
    assert [c for c in t if columns.admit(t[c], high) == "in"] == ["WIF"]                    # 8.96 ≥ 3.5; 2.96 not
    assert columns.admit(t["BTC"], high) == "failed" and columns.admit(t["SUI"], high) == "unknown"
    assert columns.admit(t["BTC"], dict(high, tf="7d")) == "failed"                         # the Daily's 2.96, at 7d too
    assert columns.clean({"columns": [COL], "scope": scope})["scope"]["where"] == [crit]


def _data(f):
    return text(asset_page.data_tab("WIF", f, oi_total=None, capture=CAP, cvd_pair=None, books=None))


def test_data_says_volatility_on_the_day_after_the_flows_before_rsi():
    t = columns.facts(CAP, BASES, {**EXTRA, "markets": {"WIF": {**EXTRA["markets"]["WIF"], "rsi": {"4h": "61.25"}}}})
    data = _data(t["WIF"])
    assert "Volatility · 1D 9.0%" in data
    #: UNDER THEIR QUESTIONS, in their fixed order (framing 61, §2): Price's RSI, Volatility, then Book & funding's Funding
    assert data.index("RSI 14") < data.index("Volatility · 1D") < data.index("Funding")
    assert "Volatility · 1D" not in _data(columns.facts(CAP, BASES, FACTS)["WIF"])           # not read: nothing said


def test_markets_and_data_say_the_order_size_s_number(tmp_path):
    """The facts pass to the screens, end to end: Markets' 1D value and Data's line are `chart.volatility_1d`, the
    measure the order size reads, on the same kept Daily candles."""
    read = Reader()
    mf.run(tmp_path, ["WIF"], now_ms=NOW, read=read, daily_read=daily_cache.reader(tmp_path, read),
           spot_rows=spot_rows, perps_rows=perps_rows)
    cap = {"t_ms": NOW, "ctx": {"WIF": CAP["ctx"]["WIF"]}, "prev_day": {}}
    f = columns.facts(cap, {}, mf.load(tmp_path), now_ms=NOW)["WIF"]
    size = chart.volatility_1d(tmp_path, "WIF", now_ms=NOW) * 100
    assert columns.value(f, "volatility", "1D") == size
    #: its value, after its history's ratio when 90 valid days precede it (Trade Ideas mandate §5.5)
    assert "Volatility · 1D " + columns.pct(size) in _data(f)



# -- in a real browser: the script draws what the server wrote, at every timeframe --------------------------------

def test_the_script_draws_the_column_as_the_server_at_each_timeframe(tmp_path):
    """The page's own script (`tfw`, its tone) against the server's render: every bar reads the Daily — and no colour,
    as RSI 14."""
    import os

    import pytest
    pw = pytest.importorskip("playwright.sync_api")
    from openinterests.app import ui
    from tests.test_markets_columns_browser import Scene, _board, _open

    class Vol(Scene):
        def render(self):
            files = ui.pages([], capture=CAP, now_ms=CAP["t_ms"], held={}, bases=BASES, config=columns.load(self.root),
                             extra=EXTRA)
            for k, v in files.items():
                (self.site / k).parent.mkdir(parents=True, exist_ok=True)
                (self.site / k).write_text(v)
            return files["markets/index.html"]

    with pw.sync_playwright() as play:
        b = play.chromium.launch(**({"executable_path": os.environ["OI_CHROMIUM"]} if os.environ.get("OI_CHROMIUM")
                                    else {}))
        for tf, want in (("24h", "9.0%"), ("4h", "9.0%"), ("7d", "9.0%")):
            (tmp_path / tf).mkdir()
            scene = Vol(tmp_path / tf)
            #: over the scene's own setting, built on its version (`Scene.keep_columns`, `keep_scope`)
            scene.keep_columns([COL], at_ms=CAP["t_ms"])
            scene.keep_scope({"tf": tf, "types": [], "where": []}, at_ms=CAP["t_ms"])
            scene.render()
            p = _open(b, scene.serve())
            before = _board(p)
            p.evaluate("oiColumns.draw()")
            assert _board(p) == before and f'<div class="px cv">{want}</div>' in before, tf
            scene.server.shutdown()
        b.close()
