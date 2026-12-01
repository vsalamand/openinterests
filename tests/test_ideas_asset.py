"""TRADE IDEAS, LOT D (`docs/machine/IDEAS-MANDATE.md` §5.1, §5.2, §5.5): an asset's ideas above its trade block, the card
that starts with the decision, the open idea on the chart; Data's questions, its moving averages, rolling VWAPs and
the volatility against its history — each only with its whole history."""
from __future__ import annotations

import re
from decimal import Decimal as D

import pytest

from openinterests.app import asset_page
from openinterests.app import idea_card
from openinterests.ideas.strategies import evaluate as ev
from openinterests.market import markets_facts as mf

H, DAY = 3_600_000, 86_400_000
C = 1_762_948_800_000                                   # a 4h close, 12:00 UTC (13:00 Paris)


def _idea(direction="short", **k):
    long = direction == "long"
    i = {"id": f"x-GOLD-{C}", "coin": "xyz:GOLD", "strategy": "short-build-up-breakdown", "name": "Short build-up · Breakdown",
         "version": 1, "sha256": "a" * 64,
         "direction": direction, "unit": "4h", "close_ms": C, "valid_until_ms": C + 6 * 4 * H,
         "trigger": {"n": "20", "level": "3971.3", "close": "3967.2", "high": "3990", "low": "3960", "open": "3985", "t": C - 4 * H},
         "plan": ({"entry": "3927.6", "stop": "3990.1", "target": "3802.6", "r": "2"} if not long else
                  {"entry": "104.23", "stop": "99.79", "target": "113.11", "r": "2"}),
         "values": [{"element": "m.reading", "params": {"reading": "Short build-up", "window": "24h"}, "comparison": "holds",
                     "values": [], "role": "context", "value": "Short build-up",
                     "measures": [{"metric": "price_change", "window": "24h", "value": "-1.2"},
                                  {"metric": "oi_change", "window": "24h", "value": "3.4"}]},
                    {"element": "m.data", "params": {"metric": "price_change", "window": "7d"}, "comparison": "below",
                     "values": ["0"], "role": "precondition", "value": "-2.5"},
                    {"element": "m.breakdown_low", "params": {"n": "20", "window": "4h"}, "comparison": "closes_below",
                     "values": [], "role": "setup", "value": "3967.2"}]}
    i.update(k)
    return i


ROW = {"price_change": {"24h": D("-0.8"), "7d": D("-3.1")}, "oi_change": {"24h": D("2.0")}}


@pytest.mark.parametrize("mark,want", [("3955.0", ("4.3", True)), ("3900", ("2.0", False)), (None, None),
                                       ("3995", None)])
def test_the_card_s_rr_is_the_order_s_at_the_price_now(mark, want):
    """Inside the bound the order fills at the price now (« ≈ »); past it, at the bound; beyond the stop, none."""
    assert idea_card.rr_now(_idea(), mark) == want


def test_no_idea_on_the_asset_leaves_today_s_page():
    assert idea_card.block("BTC", [_idea()], ROW, mark="1", chosen=None, use=True) == ""


def test_the_card_starts_with_the_decision_its_why_folded_with_its_trigger_in_view():
    html = idea_card.block("xyz:GOLD", [_idea()], ROW, mark="3955.0", chosen=None, use=True)
    text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))
    assert "Short build-up · Breakdown Short" in text
    #: the bound said by its row's name, the estimate behind its ⓘ (review 85: never « ≥ » nor « ≈ » before a figure)
    assert text.index("Min sell $3,927.6") < text.index("Stop $3,990.1") < text.index("Target $3,802.6") \
        < text.index("RR · gross 4.3") < text.index("Time left Thu 13:00") < text.index("Copy trade") \
        < text.index("Why 4H close 13:00 · below $3,971.3")
    assert '<details class="iwhy">' in html and "<details class=\"iwhy\" open" not in html
    #: ONE INDICATOR A LINE, its value at the trigger and now
    assert "Price % 24h · &lt; 0" not in html and "Price %" in html
    #: SIGNED, NEVER AN ARROW (Vincent, 2026-11-14: « les variations signées partout (« −3.2% », « +3.2% »), plutôt que les flèches »)
    assert re.search(r"Price %<small>24h · &lt; 0</small></span><b>−1.2%<small>now −0.8%</small>", html)
    assert re.search(r"Open interest %<small>24h · &gt; 0</small></span><b>\+3.4%<small>now \+2.0%</small>", html)
    #: A MEASURE'S CONDITION IN THE LIBRARY'S AND THE PAGE'S WORDS (lot 4 review, round 5), then its values
    assert re.search("<span class=\"cw\">Price % · 7d &lt; 0</span></span><b>−2.5%<small>now −3.1%</small>", html)
    assert "$3,967.2<small>&lt; $3,971.3</small>" in html


def test_one_idea_open_the_chosen_one_and_use_this_plan_only_while_the_block_prepares():
    other = _idea("long", id="y", name="Spot bid · Breakout")
    html = idea_card.block("xyz:GOLD", [_idea(), other], ROW, mark="3955", chosen="y", use=False)
    assert html.count('<div class="idea shut">') == 1 and html.count('aria-expanded="true" ') == 0
    assert 'data-idea="y" aria-expanded="true"' in html and "Copy trade" not in html


def test_the_open_idea_on_the_chart():
    got = idea_card.lines(_idea())
    assert [(x["title"], x["price"], x["name"]) for x in got] == [("Level", 3971.3, "20-candle low"),
                                                                 ("Idea entry", 3927.6, "Idea min sell"),
                                                                 ("Idea stop", 3990.1, "Idea stop"),
                                                                 ("Idea target", 3802.6, "Idea target")]


def _k(t, c, v="10"):
    c = D(c)
    return {"t": t, "o": c, "h": c + 1, "l": c - 1, "c": c, "v": D(v)}


def _reading(days=420, hours=730, gap=None):
    end = C // DAY * DAY
    day = [_k(end - (days - i) * DAY, 100 + i % 7) for i in range(days)]
    hr = [_k(end - (hours - i) * H, 100) for i in range(hours) if end - (hours - i) * H != gap]
    return ev.Reading(coin="X", signal_candle_ms=end - 4 * H, at_ms=end + 20 * 60_000, daily=day,
                      candles={"1h": hr}, closed_at_ms=end)


def test_a_level_exists_only_with_its_whole_history():
    got, why = mf.levels_of(_reading())
    assert set(got["levels"]) == {"EMA 20 · 1D", "EMA 50 · 1D", "SMA 200 · 1D", "SMA 50 · 1W", "VWAP 1D", "VWAP 7D",
                                  "VWAP 30D"}
    assert "levels|EMA 200 · 1W" in why                                  # 59 weeks: no line, never a shorter window
    assert "levels|EMA 200 · 1W" not in mf.levels_of(_reading(days=1500))[1]
    assert D(got["levels"]["VWAP 1D"]) == D(100)
    got, why = mf.levels_of(_reading(days=199))
    assert "SMA 200 · 1D" not in got["levels"]


def test_a_vwap_needs_every_hour_of_its_window():
    got, why = mf.levels_of(_reading(gap=C // DAY * DAY - 30 * H))
    assert "VWAP 1D" in got["levels"] and "VWAP 7D" not in got["levels"] and "VWAP 30D" not in got["levels"]
    assert why["levels|VWAP 7D"] == "1 of 168 hours not read"


def test_the_weeks_are_hyperliquid_s_thursday_weeks_complete_and_closed():
    day = [_k(T, 100 + n) for n, T in enumerate(range(0, 21 * DAY, DAY))]         # the epoch is a Thursday
    got = mf.weeks(day, 20 * DAY)
    assert [w["t"] for w in got] == [0, 7 * DAY]                                   # the third, not closed by then
    assert got[0]["o"] == D(100) and got[0]["c"] == D(106) and got[0]["h"] == D(107) and got[0]["l"] == D(99)
    assert mf.weeks([k for k in day if k["t"] != 3 * DAY], 21 * DAY)[0]["t"] == 7 * DAY   # a day missing: no week


def test_the_volatility_against_its_history_needs_ninety_valid_days_before_today():
    got, _ = mf.levels_of(_reading())
    assert "90d" in got["volatility_x"]
    got, why = mf.levels_of(_reading(days=89 + 14))
    assert "volatility_x" not in got and "volatility_x|90d" in why


def _f(**k):
    f = {"type": "Crypto", "mark": D("100"), "volume_x": {}, "price_change": {}, "oi_change": {}, "rsi": {}, "adx": {}}
    f.update(k)
    return f


def test_data_asks_the_trader_s_questions_in_their_fixed_order():
    """Framing 61, §2 (ratified 2026-11-13): Price · Activity · Positioning change · Spot / perps pressure · Volatility ·
    Book & funding — collapsed, Price is one row like the others; Spot / perps pressure for a crypto alone (Binance)."""
    f = _f(volume_x={"24h": D("2.5")}, volume_usd={"24h": D("9e6")}, oi_change={"24h": D("3")}, rsi={"1D": D("50")},
           volatility={"1D": D("3")})
    html = asset_page.data_tab("BTC", f, oi_total=None, capture={}, cvd_pair="BTCUSDT", books=None)
    assert re.findall(r'<span class="q">([^<]+)', html) == [
        "Price", "Activity", "Positioning change", "Spot / perps pressure", "Volatility", "Book &amp; funding"]
    stock = asset_page.data_tab("xyz:GOLD", _f(type="Stocks"), oi_total=None, capture={}, cvd_pair=None, books=None)
    assert "Spot / perps pressure" not in stock and "CVD" not in stock


def test_data_says_price_over_its_band_and_each_level_with_the_price_s_distance():
    f = _f(levels={"EMA 20 · 1D": D("0.15061"), "SMA 200 · 1D": D("0.081881")}, close={"1D": D("0.12957")},
           volatility={"1D": D("33")}, volatility_x={"90d": D("4.92")})
    html = asset_page.data_tab("INIT", f, oi_total=D(1), capture={}, cvd_pair=None, books=None)
    assert '<div class="dbl">Price %</div>' in html
    assert 'EMA 20 · 1D</span><span class="mv"><i>1D close 14.0% below</i><b class="">$0.15061</b>' in html
    assert 'SMA 200 · 1D</span><span class="mv"><i>1D close 58.2% above</i><b class="">$0.081881</b>' in html
    #: EMA 50 missing: Price's rule not evaluated, said so — and its measure named, never dropped
    assert re.search(r'EMA 50 · 1D</span><span class="mv"><span class="na">Not available', html)
    assert '<span class="s na"><span class="w">Not available</span>' in html.split('data-q="activity"')[0]
    assert "Volatility vs 90 days</span><span class=\"mv\"><b class=\"\">4.9×</b>" in html and "Volatility expanding" in html


def test_the_hours_kept_longer_grow_by_their_tails_and_their_renewal_keeps_them(tmp_path):
    """VWAP 30D's 720 hours without a longer read: a renewal reads the `KEEP` last hours, as before, and keeps the older
    ones the series held (the heavy hour's weight unchanged)."""
    calls = []

    def read(coin, interval, start, now, **_kw):
        calls.append((start, now))
        first = -(-start // H) * H
        return [_k(t, 100) for t in range(first, now // H * H, H) if t + H <= now]
    t0 = C // H * H
    for t in range(t0, t0 + 501 * H, 24 * H):                          # a pass a day; a renewal each week
        got = mf.kept(tmp_path, "X", "1h", now_ms=t, read=read)
    assert len(got) == 721 and all(b["t"] - a["t"] == H for a, b in zip(got, got[1:]))
    assert any(c[0] == c[1] // H * H - (mf.KEEP + 2) * H for c in calls[1:])   # a renewal read as before: KEEP + 2 hours


def test_an_idea_says_its_age_and_its_instants_as_hyperliquid_and_pump_fun():
    """Vincent, UX-I2 (« fais comme sur Hyperliquid et pump.fun »): the close's age « 3h ago » with its exact time on
    hover; « valid until » in the device's time zone — Paris until the browser's script rewrites it."""
    from openinterests.app import ui
    assert ui.ago(1_762_948_800_000) == '<time data-ago="1762948800000">13:00</time>'
    assert ui.at(1_762_948_800_000, "dhm") == '<time data-at="1762948800000" data-f="dhm">Wed 13:00</time>'
    assert 'rel(t)' in ui.TIME_JS and "toLocaleString" in ui.TIME_JS and ui.TIME_JS in ui.assets()["oi.js"]
    import shutil, subprocess
    node = shutil.which("node")
    if node:
        js = ("var e={dataset:{ago:String(Date.now()-3*3600e3-60e3)},textContent:''};var document={readyState:'complete',"
              "querySelectorAll:function(q){return q.indexOf('ago')>0?[e]:[];}};var window={};setInterval=function(){};"
              + ui.TIME_JS + ";console.log(e.textContent)")
        assert subprocess.run([node, "-e", js], capture_output=True, text=True).stdout.strip() == "3h ago"


def test_an_idea_says_the_time_it_has_left_on_its_card_and_in_ideas():
    """Vincent, 2026-11-15, Strategies › Ideas: « ce serait mieux d'avoir un time left » — its validity's end as the
    time left, « 18h 25m left », its instant on hover; the card says it the same, « Time left 18h 25m ». Before the
    browser's script, its instant (Paris)."""
    import shutil, subprocess
    from openinterests.app import ui
    assert ui.left(1_762_948_800_000) == '<time data-left="1762948800000">Wed 13:00</time>'
    assert ui.left(1_762_948_800_000, bare=True) == '<time data-left="1762948800000" data-bare>Wed 13:00</time>'
    html = idea_card.block("xyz:GOLD", [_idea()], ROW, mark="3955.0", chosen=None, use=True)
    assert f'<span>Time left</span><b>{ui.left(_idea()["valid_until_ms"], bare=True)}</b>' in html
    assert "valid until" not in html
    node = shutil.which("node")
    if node:
        def said(ms, bare=False):
            js = ("var e={dataset:{left:String(Date.now()+" + str(ms) + ")" + (",bare:''" if bare else "") + "},"
                  "textContent:'',title:''};var document={readyState:'complete',querySelectorAll:function(q){"
                  "return q.indexOf('left')>0?[e]:[];}};var window={};setInterval=function(){};" + ui.TIME_JS
                  + ";console.log(e.textContent+'|'+(e.title?'t':''))")
            return subprocess.run([node, "-e", js], capture_output=True, text=True).stdout.strip()
        assert said((18 * 60 + 25) * 60_000 + 30_000) == "18h 25m left|t"
        assert said((18 * 60 + 25) * 60_000 + 30_000, bare=True) == "18h 25m|t"
        assert said(42 * 60_000 + 30_000) == "42m left|t"
        assert said(((4 * 24 + 23) * 60 + 59) * 60_000 + 30_000) == "4d 23h left|t"
        assert said(-60_000) == "<1m left|t" and said(30_000) == "<1m left|t"
