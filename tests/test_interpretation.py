"""THE INTERPRETATION OF THE MARKET — the brick of framing 84 (`openinterests-reviews/84-interpretation-marche/
CADRAGE.md`, §4.2 and §4.6) and Vincent's « Market Outlook, GO » (`81-trading-intelligence/DECISIONS-2026-11-30.md`,
2026-12-01): a market's state, a class's word and Overall's, the fixed market of a small class, the broken series, the
file the hourly pass writes for the Home.

Hand cases: each word from facts written here; the framing's measure tests (`mesure/test_sentence.py`) that do not
concern the sentence (V1 has none: « pas de phrase »); one test per decision — four classes (« quelle différence entre
indices et stocks ? C'est la même chose »), O75 (Range, Topping, Bottoming), O76 (the ⓘ's perimeter and instant), O77
(each word's facts)."""
from __future__ import annotations

import json
from decimal import Decimal as D

import pytest

from openinterests.market import daily_cache
from openinterests.market import interpretation as it

H, DAY = 3_600_000, 86_400_000
MON = 1_764_547_200_000          #: Monday 2025-12-01 00:00 UTC


def candles(rows, start=MON, step=DAY):
    """`[(high, low, close)]` → candles opening every `step` from `start`, each opening at its close."""
    return [{"t": start + i * step, "o": D(c), "h": D(h), "l": D(lo), "c": D(c), "v": D(1)}
            for i, (h, lo, c) in enumerate(rows)]


def piece(value, close, e20, e50, adx, atr="4", plus="25", minus="15"):
    """A trend piece as `market_reading.trend` gives it."""
    return {"value": value, "why": None,
            "inputs": {"close": D(close), "ema_20": D(e20), "ema_50": D(e50), "adx": D(adx), "atr": D(atr),
                       "di_plus": D(plus), "di_minus": D(minus)}}


def flat(close, n=30):
    """`n` Daily candles from 95 to 105, the last closing at `close`: H20 105, B20 95, no strong pivot."""
    return candles([("105", "95", "100")] * (n - 1) + [("105", "95", close)])


def word(cs, p, *, vol="1.0", sessions=False):
    return it.state(cs, DAY, p, sessions=sessions, vol=None if vol is None else D(vol))["state"]


# -- each word, by hand ---------------------------------------------------------------------------------------------

@pytest.mark.parametrize("expected, cs, p, vol", [
    ("Uptrend", flat("103"), piece("up", "103", "100", "98", "25"), "1.0"),
    ("Uptrend · stretched", flat("104"), piece("up", "104", "95", "90", "25"), "1.0"),
    ("Uptrend · accelerating", flat("110"), piece("up", "110", "100", "98", "25"), "1.6"),
    ("Downtrend", flat("97"), piece("down", "97", "100", "102", "25", plus="15", minus="25"), "1.0"),
    ("Downtrend · stretched", flat("96"), piece("down", "96", "105", "110", "25", plus="15", minus="25"), "1.0"),
    ("Breakout", flat("106"), piece("none", "106", "100", "98", "15"), "1.0"),
    ("Breakdown", flat("94"), piece("none", "94", "100", "98", "15"), "1.0"),
    ("No trend", flat("100"), piece("none", "100", "100", "99", "15"), "1.0"),
    ("Compression", flat("100"), piece("none", "100", "100", "99", "15"), "0.7"),
    ("Choppy", flat("100"), piece("none", "100", "100", "99", "15"), "1.5"),
    ("No trend", flat("100"), piece("none", "100", "100", "99", "15"), None),
    ("Uptrend pausing", flat("100"), piece("none", "100", "99", "97", "22"), "1.0"),
    ("Pullback", flat("100"), piece("none", "100", "101", "99", "22"), "1.0"),
    ("Downtrend pausing", flat("100"), piece("none", "100", "101", "103", "22"), "1.0"),
    ("Rebound", flat("100"), piece("none", "100", "99", "101", "22"), "1.0"),
])
def test_each_word_from_its_facts(expected, cs, p, vol):
    assert word(cs, p, vol=vol) == expected


def test_downtrend_accelerating_below_its_channel():
    p = piece("down", "90", "100", "102", "25", plus="15", minus="25")
    assert word(flat("90"), p, vol="1.6") == "Downtrend · accelerating"
    assert word(flat("90"), p, vol="1.4") == "Downtrend · stretched"         # 2.5 ATR under its EMA 20


@pytest.mark.parametrize("trend, side, expected", [
    ("up", "bearish", "Uptrend · momentum fading"), ("up", "bullish", "Uptrend"),
    ("down", "bullish", "Downtrend · momentum fading"), ("down", "bearish", "Downtrend")])
def test_momentum_fading_is_a_live_divergence_against_the_trend(monkeypatch, trend, side, expected):
    """The product's own alert (`divergence.alerts`) live at the last close, on the trend's opposite side only."""
    monkeypatch.setattr(it, "live_alerts", lambda cs: [{"side": side, "ended_ms": None}])
    p = piece("up", "103", "100", "98", "25") if trend == "up" else \
        piece("down", "97", "100", "102", "25", plus="15", minus="25")
    assert word(flat(p["inputs"]["close"]), p) == expected


def test_a_trend_not_read_is_never_a_state():
    p = piece("none", "100", "100", "99", "15")
    p["value"], p["why"] = None, "EMA 50 · 1D: 30 closed candles, 50 needed"
    got = it.state(flat("100"), DAY, p, vol=D("1"))
    assert got["state"] == it.NOT_READ and got["family"] == it.NOT_READ and "EMA 50" in got["why"]
    # fewer candles than a channel and its previous close: not read, never « No trend »
    assert word(flat("100", n=21), piece("none", "100", "100", "99", "15")) == it.NOT_READ


def test_volatility_is_never_read_on_4h():
    four = candles([("105", "95", "100")] * 30, step=4 * H)
    got = it.state(four, 4 * H, piece("none", "100", "100", "99", "15"), vol=D("0.5"))
    assert got["state"] == "No trend" and got["obs"]["vol_x"] is None


# -- O75: Range, Topping, Bottoming ----------------------------------------------------------------------------------

def test_o75_no_trend_is_said_never_range():
    """« L'absence de tendance ne démontre pas un range » (Vincent, O75): ADX under 20 and a close inside its 20-day
    channel say Wilder's « no trend », not two bounds the price returns from — the word says what is observed."""
    got = it.state(flat("100"), DAY, piece("none", "100", "100", "99", "15"), vol=D("1"))
    assert (got["state"], got["family"]) == ("No trend", "No trend")
    assert "Range" not in it.WORDS and "Range" not in it.CLASS_WORDS
    # a class whose majority has no trend says « No trend »
    states = [{"state": "No trend", "family": "No trend", "obs": {"above_50": False}}] * 3 + \
             [{"state": "Rebound", "family": "Transition", "obs": {"above_50": False}}] * 2
    assert it.class_reading(states)["word"] == "No trend"


def lower_high(after_high="100"):
    """40 Daily candles (high 100, low 90, close 95); strong pivot highs at 15 (110) then 30 (105): a lower high, the
    candles after it at `after_high`."""
    rows = [("100", "90", "95")] * 40
    rows[15], rows[30] = ("110", "90", "95"), ("105", "90", "95")
    for i in range(31, 40):
        rows[i] = (after_high, "90", "95")
    return candles(rows)


def test_o75_lower_high_is_said_never_topping():
    """« Un creux plus haut ne démontre pas un retournement » (O75), nor a lower high a top: in a rising structure
    (EMA 20 above EMA 50, ADX 20 or more) with the close under its EMA 20, the last strong pivot high under the one before
    it — dated within the channel's 20 candles, not passed since — is said « Lower high », the fact itself."""
    p = piece("none", "95", "97", "96", "22")
    assert word(lower_high(), p) == "Lower high"
    assert "Topping" not in it.WORDS
    # the lower high passed since — past its five confirming candles, the pivot itself kept —: a pullback
    passed = lower_high()
    passed[37] = {**passed[37], "h": D("106")}
    assert [x[0] for x in it.divergence.pivots(passed, it.STRONG) if x[2] == "H"][-1] == 30
    assert word(passed, p) == "Pullback"
    # the lower high older than the channel's 20 candles: the previous structure's — a pullback
    rows = [("100", "90", "95")] * 40
    rows[5], rows[15] = ("110", "90", "95"), ("105", "90", "95")
    assert word(candles(rows), p) == "Pullback"


def test_o75_higher_low_is_said_never_bottoming():
    rows = [("110", "100", "105")] * 40
    rows[15], rows[30] = ("110", "90", "105"), ("110", "95", "105")
    cs = candles(rows)
    p = piece("none", "105", "104", "106", "22")
    assert word(cs, p) == "Higher low"
    assert "Bottoming" not in it.WORDS
    rows[37] = ("110", "94", "105")                  # a low under it since, past its confirming candles
    assert [x[0] for x in it.divergence.pivots(candles(rows), it.STRONG) if x[2] == "L"][-1] == 30
    assert word(candles(rows), p) == "Rebound"
    rows = [("110", "100", "105")] * 40              # the higher low older than the channel's 20 candles
    rows[5], rows[15] = ("110", "90", "105"), ("110", "95", "105")
    assert word(candles(rows), p) == "Rebound"


# -- the channel, the split (framing 84's measure tests) -----------------------------------------------------------

def test_a_stock_channel_counts_sessions_not_calendar_days():
    """TSLA, O2 revision 20: its calendar 20-day high (404.78) was a Sunday's; on 20 sessions it is 414.13."""
    rows = [("400", "390", "395")] * 36
    rows[10] = ("414.13", "390", "400")            # Thursday, inside the last 20 sessions, not the last 20 days
    rows[34] = ("404.78", "390", "400")            # Sunday
    rows[35] = ("413", "400", "412.58")            # Monday close 412.58
    cs = candles(rows)
    assert it.channel(cs, sessions=True)[0] == D("414.13")
    assert it.channel(cs, sessions=False)[0] == D("404.78")
    p = piece("none", "412.58", "400", "399", "15")
    assert word(cs, p, sessions=True) == "No trend"
    assert word(cs, p, sessions=False) == "Breakout"


def at_close(cs):
    """The instant the Outlook judges `cs` at: 05:00 UTC the day after its last candle."""
    return cs[-1]["t"] + DAY + 5 * H


def test_a_split_is_read_from_the_candle_after_it():
    """xyz:SNDK (framing 84, W2; `markets_facts.broken`, the product's own rule): an open eight times lower is a split,
    never a move — the series is read from the candle after it, too short then: not read, the break said."""
    cs = candles([("760", "740", "753.69")] * 300 + [("95", "88", "92.583")] * 10)
    got = it.market_state("xyz:SNDK", cs, at_ms=at_close(cs), sessions=True)
    assert got["state"] == it.NOT_READ and "broken" in got["why"]
    # sixty candles after the break: read again, on its own scale
    cs = candles([("760", "740", "753.69")] * 300 + [("95", "88", "92.583")] * 60)
    got = it.market_state("xyz:SNDK", cs, at_ms=at_close(cs), sessions=True)
    assert got["state"] != it.NOT_READ and got["obs"]["close"] == "92.583" and "broken" in got["series"]


def test_a_day_not_closed_in_the_kept_series_is_not_read():
    cs = candles([("105", "95", "100")] * 80)
    got = it.market_state("BTC", cs, at_ms=at_close(cs) + DAY, sessions=False)
    assert got["state"] == it.NOT_READ and "not kept" in got["why"]


# -- a class -------------------------------------------------------------------------------------------------------

def read(state, family, above):
    return {"state": state, "family": family, "obs": {"above_50": above}}


def test_no_breadth_under_five_markets_the_threshold_itself():
    four = [read("Rebound", "Transition", False), read("No trend", "No trend", False),
            read("Pullback", "Transition", True), read("Choppy", "No trend", False)]
    coins, vols = ["xyz:SP500", "xyz:XYZ100", "xyz:TSLA", "xyz:NVDA"], [403, 352, 6, 5]
    got = it.class_reading(four, coins=coins, volumes=vols, lead="xyz:SP500")
    assert (got["word"], got["lead"], got["case"]) == ("Rebound", "xyz:SP500", "lead")
    five = four + [read("Rebound", "Transition", False)]
    got = it.class_reading(five, coins=coins + ["xyz:AMD"], volumes=vols + [5], lead="xyz:SP500")
    assert (got["word"], got["case"], got["above_50"]) == ("Broad weakness", "breadth", 1)


def test_the_lead_is_fixed_not_the_day_volume():
    two = [read("Choppy", "No trend", False), read("Rebound", "Transition", False)]
    got = it.class_reading(two, coins=["xyz:SP500", "xyz:XYZ100"], volumes=[300, 450], lead="xyz:SP500")
    assert (got["word"], got["lead"]) == ("Choppy", "xyz:SP500")
    gone = it.class_reading([read(it.NOT_READ, it.NOT_READ, False), read("Rebound", "Transition", False)],
                            coins=["xyz:SP500", "xyz:XYZ100"], volumes=[300, 450], lead="xyz:SP500")
    assert (gone["word"], gone["lead"]) == ("Rebound", "xyz:XYZ100")
    one = it.class_reading([read("Downtrend · stretched", "Downtrend", False)], coins=["xyz:EUR"], volumes=[10],
                           lead="xyz:EUR")
    assert (one["word"], one["lead"]) == ("Downtrend", "xyz:EUR")


@pytest.mark.parametrize("states, expected, case", [
    ([("Uptrend", "Uptrend", True)] * 3 + [("Rebound", "Transition", True)] * 2, "Uptrend", "majority"),
    ([("Downtrend · stretched", "Downtrend", False)] * 3 + [("Rebound", "Transition", True)] * 2, "Downtrend",
     "majority"),
    ([("Compression", "No trend", True)] * 3 + [("Rebound", "Transition", True)] * 2, "Compression", "majority"),
    ([("Choppy", "No trend", True)] * 3 + [("Rebound", "Transition", True)] * 2, "Choppy", "majority"),
    ([("Choppy", "No trend", True), ("Compression", "No trend", True), ("No trend", "No trend", True)]
     + [("Rebound", "Transition", True)] * 2, "No trend", "majority"),
    ([("Rebound", "Transition", True)] * 4 + [("Pullback", "Transition", False)], "Broad strength", "breadth"),
    ([("Rebound", "Transition", True)] * 3 + [("Pullback", "Transition", False)] * 2, "Mixed", "mixed"),
    ([("Rebound", "Transition", False)] * 4 + [("Pullback", "Transition", True)], "Broad weakness", "breadth"),
])
def test_a_class_word_from_five_markets(states, expected, case):
    """A majority — more than half of the read — of a family first, then the breadth at 30 % and 70 %, else Mixed."""
    got = it.class_reading([read(*s) for s in states])
    assert (got["word"], got["case"]) == (expected, case)


def test_more_unread_than_read_is_not_read():
    got = it.class_reading([read(it.NOT_READ, it.NOT_READ, False)] * 2 + [read("Rebound", "Transition", False)])
    assert (got["word"], got["read"], got["unread"]) == (it.NOT_READ, 1, 2)


def test_one_vote_per_underlying():
    ms = {"xyz:SNDK": {"volume": 30}, "io:SNDK": {"volume": 10}, "xyz:NVDA": {"volume": 200}}
    assert sorted(it.one_vote(ms)) == ["xyz:NVDA", "xyz:SNDK"]


# -- the Outlook -------------------------------------------------------------------------------------------------

def walk(n, drift):
    """`n` Daily candles from MON, the close moving `drift` a candle, a range of 2 around it."""
    out, c = [], D(100)
    for i in range(n):
        c += D(drift)
        out.append({"t": MON + i * DAY, "o": c, "h": c + 1, "l": c - 1, "c": c, "v": D(1)})
    return out


UP, DOWN = walk(200, "0.5"), walk(200, "-0.3")
AT = UP[-1]["t"] + DAY + 5 * H + 20 * 60_000          #: the 05:20 pass after the last close


def market(cat, volume, cs):
    return {"type": cat, "volume": D(volume), "daily": cs}


def universe():
    """Two stocks, an index, two cryptos, one commodity, one FX, one Pre-IPO; one market under the floor."""
    return {"BTC": market("Crypto", "4e9", DOWN), "ETH": market("Crypto", "8e8", DOWN),
            "DOGE": market("Crypto", "4e6", UP),
            "xyz:TSLA": market("Stocks", "6e7", UP), "xyz:NVDA": market("Stocks", "9e7", UP),
            "io:NVDA": market("Stocks", "8e6", UP), "xyz:SP500": market("Indices", "4e8", UP),
            "xyz:GOLD": market("Commodities", "8e7", DOWN), "xyz:EUR": market("FX", "1e7", DOWN),
            "xyz:SPACEX": market("Pre-IPO", "3e7", UP)}


def test_indices_and_stocks_are_one_class():
    """« Quelle différence entre indices et stocks ? C'est la même chose » (Vincent, 2026-12-01): four classes, an
    index votes in Stocks; Pre-IPO and Rates in none."""
    assert it.CLASSES == ("Crypto", "Stocks", "Commodities", "FX")
    doc = it.outlook(universe(), at_ms=AT)
    assert [c["cell"] for c in doc["cells"]] == ["Overall", "Crypto", "Stocks", "Commodities", "FX"]
    stocks = doc["classes"]["Stocks"]
    assert sorted(c for cs in stocks["states"].values() for c in cs) == ["xyz:NVDA", "xyz:SP500", "xyz:TSLA"]
    assert doc["markets"]["xyz:SP500"]["class"] == "Stocks"
    assert "xyz:SPACEX" not in doc["markets"] and "DOGE" not in doc["markets"]
    assert doc["not_voting"] == ["io:NVDA"]
    # three stocks, under five: read through the S&P 500, named in the cell
    assert stocks["lead"] == "xyz:SP500" and doc["cells"][2]["label"] == "Stocks · SP500"
    assert doc["overall"]["read"] == 7


def test_o76_the_info_says_its_perimeter_its_instant_and_what_it_is_not():
    doc = it.outlook(universe(), at_ms=AT)
    day = it._day(AT - DAY)
    # xyz:SPACEX (Pre-IPO, $30M) is above the floor and in no class: the text names the four classes it counts
    assert doc["info"] == (f"Overall reads the 7 crypto, stock, commodity and FX markets listed on Hyperliquid with "
                           f"more than $5M of 24h volume, one per instrument, on their Daily close of {day}. Computed "
                           f"{it._instant(AT)}. Our liquid universe, not the global macro context.")
    assert (doc["markets_read"], doc["markets_listed"]) == (7, 7)
    doc = it.outlook({**universe(), "SOL": market("Crypto", "1e8", DOWN[:20])}, at_ms=AT)
    assert doc["info"].startswith("Overall reads 7 of the 8 crypto, stock, commodity and FX markets listed on "
                                  "Hyperliquid with more than $5M")


def test_o77_each_word_carries_its_facts():
    """Markets can one day show why a cell says its word: the rule that decided, the counts, the markets by state, the
    thresholds — and each market its observations."""
    doc = it.outlook(universe(), at_ms=AT)
    crypto = doc["classes"]["Crypto"]
    assert crypto["word"] == "Downtrend" and crypto["case"] == "lead"
    assert crypto["states"] == {doc["markets"]["BTC"]["state"]: ["BTC", "ETH"]}
    assert set(doc["thresholds"]) >= {"liquidity_usd", "breadth_min", "breadth_weak_pct", "breadth_strong_pct",
                                      "trend_adx", "stretch_atr", "volatility_expanding", "volatility_compressed",
                                      "channel", "strong_pivot", "stale_hours"}
    btc = doc["markets"]["BTC"]
    assert btc["family"] == "Downtrend" and set(btc["obs"]) >= {"close", "ema20", "ema50", "adx", "hi20", "lo20",
                                                                "vol_x", "above_50"}
    json.dumps(doc)                                 # every fact serialisable as written


def test_a_stale_outlook_shows_dashes():
    doc = it.outlook(universe(), at_ms=AT)
    fresh = it.shown(doc, AT + 25 * H)
    assert fresh["cells"] == doc["cells"] and not fresh["stale"]
    late = it.shown(doc, AT + 25 * H + 1)
    assert {c["word"] for c in late["cells"]} == {"—"} and late["stale"] and late["info"] == doc["info"]


# -- the pass --------------------------------------------------------------------------------------------------------

def capture(markets, t_ms):
    return {"t_ms": t_ms, "ctx": {c: ["1", "1", "1", "0", str(m["volume"])] for c, m in markets.items()},
            "categories": {c: m["type"].lower().replace("-", "") for c, m in markets.items() if ":" in c}}


def test_the_pass_writes_the_outlook_once_a_day_from_05_utc(tmp_path):
    for coin, m in universe().items():
        daily_cache._save(tmp_path, coin, from_day=MON // DAY, to_day=AT // DAY, full_day=AT // DAY, rows=m["daily"])
    before = AT // DAY * DAY + 4 * H + 20 * 60_000
    assert not it.due(it.load(tmp_path), now_ms=before)
    assert it.due(it.load(tmp_path), now_ms=AT)
    doc = it.write(tmp_path, now_ms=AT, latest=capture(universe(), AT - 60_000))
    assert json.loads((tmp_path / it.FILE).read_text()) == json.loads(json.dumps(doc))
    assert it.load(tmp_path)["cells"] == doc["cells"] and doc["markets_read"] == 7
    assert not it.due(it.load(tmp_path), now_ms=AT + 18 * H)                 # the same day: written once
    assert it.due(it.load(tmp_path), now_ms=AT + DAY)                        # the next day's 05:20 pass


def test_the_pass_never_computes_on_a_stale_capture(tmp_path):
    with pytest.raises(it.NotComputed):
        it.write(tmp_path, now_ms=AT, latest=capture(universe(), AT - 20 * 60_000))
    assert not (tmp_path / it.FILE).exists()


def test_the_pass_writes_no_day_of_not_read(tmp_path):
    """The night's Daily candles not kept yet: Overall not read, nothing written — the next pass computes it."""
    with pytest.raises(it.NotComputed, match="Overall not read: 0 of 7"):
        it.write(tmp_path, now_ms=AT, latest=capture(universe(), AT - 60_000))
    assert not (tmp_path / it.FILE).exists() and it.due(it.load(tmp_path), now_ms=AT + H)


def _script():
    import importlib.util
    from pathlib import Path
    spec = importlib.util.spec_from_file_location(
        "markets_facts_script", Path(__file__).resolve().parents[1] / "scripts" / "machine" / "markets_facts.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_markets_hourly_pass_writes_the_outlook_and_never_fails_for_it(tmp_path, caplog):
    """Markets' hourly pass computes the day's Outlook at its start (`_outlook`); a failure is logged, the pass goes on."""
    script = _script()
    for coin, m in universe().items():
        daily_cache._save(tmp_path, coin, from_day=MON // DAY, to_day=AT // DAY, full_day=AT // DAY, rows=m["daily"])
    script._outlook(tmp_path, now_ms=AT, latest={"t_ms": AT, "ctx": None})          # nothing to read: logged
    script._outlook(tmp_path, now_ms=AT, latest=["not a capture"])                   # broken: logged, never raised
    assert "market outlook: not computed" in caplog.text and it.load(tmp_path) is None
    script._outlook(tmp_path, now_ms=AT, latest=capture(universe(), AT - 60_000))
    assert it.load(tmp_path)["markets_read"] == 7


def test_the_home_reads_the_file_the_brick_writes(tmp_path):
    """ONE FILE, TWO SIDES (coordinator, 2026-12-01): the brick writes it, the Home's own reader reads it — the name and
    the shape can never diverge. Active once the Home (`app/home_page.py`, branch `feat/home-h1`) is on main."""
    home_page = pytest.importorskip("openinterests.app.home_page")
    from openinterests.app import pages
    for coin, m in universe().items():
        daily_cache._save(tmp_path, coin, from_day=MON // DAY, to_day=AT // DAY, full_day=AT // DAY, rows=m["daily"])
    doc = it.write(tmp_path, now_ms=AT, latest=capture(universe(), AT - 60_000))
    read = pages.outlook_doc(tmp_path)
    assert read is not None and read["at_ms"] == AT
    html = home_page.outlook_section(read, now_ms=AT + H)
    for c in doc["cells"]:
        assert c["word"] in html, c
    assert "Not read" not in html
    assert "—" in home_page.outlook_section(read, now_ms=AT + it.STALE_MS + 1)


def test_the_pass_computes_the_outlook_before_its_markets(tmp_path, monkeypatch):
    """`_pass` calls `_outlook` on the capture it read, its time inside the pass's deadlines (after `t0`)."""
    import types
    script = _script()
    seen = []
    latest = capture(universe(), AT - 60_000)
    monkeypatch.setattr(script, "_outlook", lambda root, *, now_ms, latest: seen.append((root, latest)))
    monkeypatch.setattr(script, "_ideas", lambda *a, **k: None)
    monkeypatch.setattr(script, "_table", lambda *a, **k: None)

    def run(*a, **k):
        assert seen, "the Outlook comes before the markets"
        raise RuntimeError("stop here")
    mf = types.SimpleNamespace(yielding=lambda f, **k: f, engine_reading=lambda *a, **k: False, run=run,
                               asked=lambda cols: {}, composing=lambda root, f: f)
    cd = types.SimpleNamespace(pacer_for=lambda *a, **k: types.SimpleNamespace(total=0), PASS_SHARE=300)
    cap = types.SimpleNamespace(latest=lambda root, now_ms: latest)
    with pytest.raises(RuntimeError, match="stop here"):
        script._pass(tmp_path, cd, cap, mf, types.SimpleNamespace(reader=lambda root, read: read))
    assert seen == [(tmp_path, latest)]
