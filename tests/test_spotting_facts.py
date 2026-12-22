"""THE CLOSED HOUR'S READINGS (epic-spotting-notifications, S1; technical design AD-3, AD-15): spotting's merged row is
the asset page's for one coin at one instant, the alert's readings are the page's not-usual pills in the tiles' order
then Volatility and the RSI divergence by their own rules, and the page shows spotting's row when it is the newer."""
from __future__ import annotations

import json
import re
from decimal import Decimal as D

import pytest

from openinterests.app import columns, market_data, web_decide
from openinterests.market import capture, readings
from openinterests.spotting import detect as dt
from openinterests.spotting import facts as sf

H = 3_600_000
NOW = 1_765_897_500_000  # 2026-12-16 15:05 UTC
COIN = "ZZZ"


def _capture(t=NOW - 3 * 60_000):
    return {"t_ms": t, "ctx": {COIN: ["2000000", "10.5", "10.5", "0.0000125", "50000000"]}, "prev_day": {},
            "categories": {}}


def _got(**over):
    g = {"volume_x": {"1h": "3.2", "24h": "1.1"}, "volume_change": {"1h": "220"}, "price_change": {"1h": "1.5"},
         "spot_cvd": {"1h": "60000"}, "spot_cvd_volume": {"1h": "2000000"}, "spot_cvd_pct": {"1h": "3"},
         "spot_cvd_source": {"1h": "Binance spot + Coinbase"}, "cvd_perps": {"1h": "-90000"},
         "cvd_perps_pct": {"1h": "-4"}, "cvd_perps_volume": {"1h": "3000000"},
         "volatility": {"1D": "4.1"}, "volatility_x": {"90d": "1.0"}, "rsi": {"1h": "55"}, "rsi_div": {"1h": "0"}}
    g.update(over)
    return g


def _page_row(root, cap, now):
    """The asset page's own path (`_left_table_kept`): the facts document as the page reads it, its bases, its row."""
    return columns.facts(cap, columns.bases(root, cap), web_decide._facts_doc(root), now_ms=now)[COIN]


def test_spotting_s_row_is_the_asset_page_s_row_at_one_instant(tmp_path):
    cap, got = _capture(), _got()
    spotting = columns.facts(cap, columns.bases(tmp_path, cap), {"markets": {COIN: got}, "at": {COIN: NOW}},
                             now_ms=NOW)[COIN]
    sf.keep(tmp_path, {COIN: (got, NOW)}, now_ms=NOW)
    assert _page_row(tmp_path, cap, NOW) == spotting


def test_an_alert_s_readings_follow_the_change_of_the_price_shown(tmp_path):
    """The row an alert reads and the page's take the price's change from the capture (defect of 2026-12-21), never the
    closed hour's +1.5 % beside a price that has since fallen."""
    capture.append(tmp_path, dict(_capture(NOW - 3 * 60_000 - H), ctx={COIN: ["2000000", "10.7", "10.7", "0", "1"]}))
    cap = dict(_capture(), prev_day={COIN: "10"})
    row = columns.facts(cap, columns.bases(tmp_path, cap), {"markets": {COIN: _got()}, "at": {COIN: NOW}},
                        now_ms=NOW)[COIN]
    assert row["price_change"]["1h"] == (D("10.5") / D("10.7") - 1) * 100 and row["price_change"]["24h"] == D(5)
    sf.keep(tmp_path, {COIN: (_got(), NOW)}, now_ms=NOW)
    assert _page_row(tmp_path, cap, NOW) == row


def test_the_page_shows_the_newer_of_spotting_s_row_and_markets_row(tmp_path):
    cap = _capture()
    (tmp_path / "markets-facts.json").write_text(json.dumps(
        {"t_ms": NOW - H, "markets": {COIN: _got(volume_x={"1h": "0.9"})}, "at": {COIN: NOW - 40 * 60_000}}))
    assert _page_row(tmp_path, cap, NOW)["volume_x"]["1h"] == D("0.9")
    sf.keep(tmp_path, {COIN: (_got(), NOW - 60_000)}, now_ms=NOW)
    assert _page_row(tmp_path, cap, NOW)["volume_x"]["1h"] == D("3.2")
    #: MARKETS' PASS VALUING THE COIN LATER: its row again
    (tmp_path / "markets-facts.json").write_text(json.dumps(
        {"t_ms": NOW, "markets": {COIN: _got(volume_x={"1h": "1.0"})}, "at": {COIN: NOW}}))
    assert _page_row(tmp_path, cap, NOW)["volume_x"]["1h"] == D("1.0")


def _hot_pills(html: str, period: str) -> list:
    """The words of the column's pills shown hot at `period`, in the page's order."""
    return [w for p, w in re.findall(r'<span class="mdp[^"]*\bhot\b[^"]*"(?: data-p="([^"]+)")?[^>]*>([^<]*)</span>', html)
            if p in ("", period)]


def test_the_alert_s_readings_are_the_page_s_not_usual_pills_in_the_tiles_order(tmp_path):
    cap = _capture()
    row = columns.facts(cap, {}, {"markets": {COIN: _got(rsi_div={"1h": "1"}, volatility_x={"90d": "3"})},
                                  "at": {COIN: NOW}}, now_ms=NOW)[COIN]
    words = sf.readings(row, "reclaim")
    #: THE TWO READINGS THE ALERT KEEPS BEYOND THE PAGE'S ROWS (framing 95, validated 2026-12-16; Vincent, 2026-12-22:
    #: « Le rsi divergence est important »), LAST, IN THEIR ORDER, BY THEIR OWN RULES
    assert words[-2:] == [readings.volatility(row)["words"], market_data.alert_divergence(1, "1h")] == \
        ["Volatility expanding", "Bullish RSI div 1h"]
    #: THE REST, EACH AS THE COLUMN'S ONE STATUS WORD SAYS IT (framing 106, `market_data.status`): the page's hot pills
    said = [market_data.status(w) for w in words[:-2]]
    page = _hot_pills(market_data.column(COIN, row, period="1h"), "1h")
    assert said and said == [w for w in page if w in said]
    assert words[0] == "Heavy volume"
    #: Vol Spot is no alert reading; every hot pill of the other tiles is in the line, and nothing else
    assert set(page) - set(said) <= {market_data.status(w) for w in ("Heavy spot volume", readings.THIN_SPOT)}


def test_an_alert_says_rsi_divergence_on_a_regular_divergence_only_and_volatility_when_hot():
    """Framing 95 (Vincent, 2026-12-16), restored after the asset page's lot 1 dropped them (Vincent, 2026-12-22: « Le rsi
    divergence est important. Et c'est quelque chose que je regarde pour confirmer un trade »): a regular divergence of
    RSI 14 at the period's unit is said by its side and unit as the ticket says it, « Bullish RSI div 1h » (round 29,
    Vincent's « ok » of 2026-12-22, in place of « RSI divergence »); its zone alone says nothing; Volatility its rule's
    words when hot."""
    assert market_data.alert_readings({"rsi": {"1h": D("75")}}, "1h") == []
    assert market_data.alert_readings({"rsi": {"1h": D("25")}}, "1h") == []
    assert market_data.alert_readings({"rsi": {"1h": D("55")}, "rsi_div": {"1h": "1"}}, "1h") == ["Bullish RSI div 1h"]
    assert market_data.alert_readings({"rsi": {"1h": D("75")}, "rsi_div": {"1h": "-1"}}, "1h") == ["Bearish RSI div 1h"]
    assert market_data.alert_readings({"rsi": {"1h": D("55")}, "rsi_div": {"1h": "0"}}, "1h") == []
    assert market_data.alert_readings({"volatility_x": {"90d": D("3")}}, "1h") == ["Volatility expanding"]
    assert market_data.alert_readings({"volatility_x": {"90d": D("0.5")}}, "1h") == ["Volatility compressed"]
    assert market_data.alert_readings({"volatility_x": {"90d": D("1")}}, "1h") == []


def _bearish_divergence(n=200):
    """Closes whose last two confirmed highs make a regular bearish divergence: a steep rise to 130, a pullback, a choppy
    grind to a higher high near 132 on a lower RSI 14, then a fall that confirms it."""
    c = [100 + (i % 3) * 0.5 for i in range(n - 48)] + [100 + 3 * i for i in range(1, 11)]
    c += [130 - 1.25 * i for i in range(1, 9)]
    for i in range(20):
        c.append(round(c[-1] + (2.0 if i % 2 == 0 else -0.9), 2))
    return c + [c[-1] - 1.6 * i for i in range(1, 11)]


def _steady(n=400):
    """Closes that rise a little every candle: no pivot, so no divergence."""
    return [100 + i * 0.05 for i in range(n)]


def _ended_divergence():
    """`_bearish_divergence`'s closes, then a rise whose closes pass its second high: the divergence has ended (design
    2.9.0, AD-123: the first close beyond the second pivot), its last 200 candles read."""
    c = _bearish_divergence()
    return (c + [c[-1] + 3 * i for i in range(1, 8)])[-200:]


def _merged_from_candles(root, divergent: set, ended: frozenset = frozenset()):
    """Spotting's own row (`merged`: Markets' reading, its facts, the asset page's row) from real candles: the
    intervals in `divergent` (« 4h », « 1d ») end on a regular bearish divergence, those in `ended` on one a close
    has since passed, the other 4h and Daily candles have none, the 1h candles are the facts pass tests' own."""
    from openinterests.market import candles as cd
    from tests.test_markets_facts import NOW as AT, Reader, perps_rows, spot_rows

    class Candles(Reader):
        def __call__(self, coin, interval, start, now, **_k):
            if interval not in ("4h", "1d"):
                return super().__call__(coin, interval, start, now)
            closes = (_bearish_divergence() if interval in divergent else _ended_divergence() if interval in ended
                      else _steady())
            step = cd.INTERVAL_MS[interval]
            last = now // step * step - step
            ks = [{"t": last - (len(closes) - 1 - i) * step, "o": D(str(x)), "h": D(str(x)) + 1, "l": D(str(x)) - 1,
                   "c": D(str(x)), "v": D(10)} for i, x in enumerate(closes)]
            return [k for k in ks if k["t"] >= start]
    read = Candles()
    return sf.merged(root, COIN, now_ms=AT, capture=_capture(AT - 3 * 60_000), read=read, daily_read=read,
                     spot_rows=spot_rows, perps_rows=perps_rows, markets_spot_rows=spot_rows, coinbase_rows=lambda c: {})


@pytest.mark.parametrize("divergent, said", [({"4h"}, True), ({"1d"}, True), ({"4h", "1d"}, True), (set(), False)])
def test_a_4h_or_daily_regular_divergence_through_the_facts_pass_is_in_a_24h_alert(tmp_path, divergent, said):
    """Review of #1819: the facts pass wrote the divergence on the hour alone, so a 24-hour alert (Swing, the default
    style; a funding flip) could never say « RSI divergence ». Vincent, 2026-12-22, « Et la divergence sur les bougies
    4h ? »: from real candles, a regular divergence on the 4h or on the Daily is said, once, by its side and the Daily
    first, then the 4h (round 29); neither, nothing."""
    got, row = _merged_from_candles(tmp_path, divergent)
    assert got["rsi_div"]["4h"] == ("-1" if "4h" in divergent else "0")
    assert got["rsi_div"]["1D"] == ("-1" if "1d" in divergent else "0")
    assert row["rsi_div"]["4h"] == D(got["rsi_div"]["4h"]) and row["rsi_div"]["1D"] == D(got["rsi_div"]["1D"])
    want = ["Bearish RSI div 1D"] if "1d" in divergent else ["Bearish RSI div 4h"] if divergent else []
    for words in (sf.readings(row, "reclaim", "24h"), sf.readings(row, "funding_flip")):
        assert [w for w in words if "RSI" in w] == want, words
    #: THE CLOSED HOUR READS ITS 1H ALONE: neither the 4h nor the Daily
    assert any("RSI" in w for w in sf.readings(row, "reclaim")) == (row["rsi_div"]["1h"] != 0)


@pytest.mark.parametrize("ended", [frozenset({"4h"}), frozenset({"1d"})])
def test_at64_an_ended_4h_or_daily_divergence_is_in_no_alert(tmp_path, ended):
    """Design 2.9.0, AD-123 (AT-64): the end rule lives in the one detection that writes `rsi_div`, so a 4h or Daily
    divergence a close has passed since its second high is 0 in the row and in no 24-hour alert."""
    got, row = _merged_from_candles(tmp_path, set(), ended)
    assert got["rsi_div"]["4h"] == got["rsi_div"]["1D"] == "0"
    for words in (sf.readings(row, "reclaim", "24h"), sf.readings(row, "funding_flip")):
        assert not any("RSI" in w for w in words), words


def test_at64_a_closed_hour_alert_never_says_a_4h_divergence():
    """AT-64: a 1h window reads the 1h alone; a standing 4h divergence says nothing there."""
    row = {"rsi": {"1h": D("55"), "4h": D("55")}, "rsi_div": {"1h": D("0"), "4h": D("-1"), "1D": D("0")}}
    assert market_data.alert_readings(row, "1h") == []
    assert market_data.alert_readings(row, "24h") == ["Bearish RSI div 4h"]


def test_round_29_a_24h_alert_says_the_daily_first_then_the_4h_by_its_own_side():
    """Round 29 (PRD 4.7 rule 7): 24 hours read the Daily, then the 4h, the first standing said once, each by its own
    side; the 1h on the closed hour."""
    row = {"rsi": {"1h": D("55"), "4h": D("55"), "1D": D("55")},
           "rsi_div": {"1h": D("1"), "4h": D("-1"), "1D": D("1")}}
    assert market_data.RSI_UNITS["24h"] == ("1D", "4h")
    assert market_data.alert_readings(row, "24h") == ["Bullish RSI div 1D"]
    assert market_data.alert_readings(dict(row, rsi_div={"1h": D("1"), "4h": D("-1"), "1D": D("0")}), "24h") == [
        "Bearish RSI div 4h"]
    assert market_data.alert_readings(row, "1h") == ["Bullish RSI div 1h"]


def test_a_funding_flip_never_repeats_the_funding_reading():
    row = {"funding": D("0.0002"), "rsi": {}, "volatility_x": {}}
    assert any(w.startswith("Longs pay") for w in market_data.alert_readings(row, "24h"))
    assert not any(w.startswith("Longs pay") for w in sf.readings(row, "funding_flip"))


def test_a_reading_unread_is_left_out():
    assert market_data.alert_readings({}, "1h") == []


def test_s5_the_readings_window_is_the_style_s_the_spot_agreement_s_stays_the_hour():
    """PO-OQ-3 (framing 99-pre-order-review-s5, Vincent 2026-12-20): an alert's readings on the account's style's window,
    `horizon.WINDOWS[style]["move"]`: 24 hours on Swing and while not set, the closed hour on Intraday; a funding flip's
    24 hours whatever the style. Spot agreement keeps the event's own window (decision 7)."""
    from openinterests.market import horizon
    for style, want in ((None, "24h"), ("swing", "24h"), ("intraday", "1h"), ("scalp", "24h")):
        assert sf.readings_window("reclaim", style) == want
        assert sf.readings_window("funding_flip", style) == "24h"
    assert sf.readings_window("reclaim", "swing") == horizon.WINDOWS["swing"]["move"]
    assert sf.reading_windows("break_hold") == ["1h", "24h"] and sf.reading_windows("funding_flip") == ["24h"]
    assert sf.window("reclaim") == "1h"
    row = {"volume_x": {"1h": D("1.0"), "24h": D("3")}}
    assert sf.readings(row, "reclaim") == [] and sf.readings(row, "reclaim", "24h") == ["Heavy volume"]


def test_s5_the_account_s_style_is_read_from_its_folder(tmp_path):
    from openinterests.spotting import limits as lm
    assert lm.style(tmp_path) is None                                            # no profile: Swing by default
    for written, read in (("intraday", "intraday"), ("swing", "swing"), ("Intraday", None), (3, None)):
        (tmp_path / "profile.json").write_text(json.dumps({"style": written}))
        assert lm.style(tmp_path) == read
    (tmp_path / "profile.json").write_text("{")
    assert lm.style(tmp_path) is None


def test_the_event_window_s_spot_flow():
    s = sf.spot(_got(), "reclaim")
    assert s["volume_usd"] == "2000000" and D(s["share"]) == 3 and s["venues"] == "Binance spot + Coinbase"
    assert sf.spot(_got(), "funding_flip") is None


def _flow(delta, summed, binance, source="Binance spot + Coinbase"):
    out = {"spot_cvd": {"1h": delta}, "spot_cvd_volume": {"1h": summed}, "spot_cvd_source": {"1h": source},
           "spot_cvd_pct": {"1h": str(D(delta) / D(summed) * 100)}}
    if binance is not None:
        out["volume_spot"] = {"1h": binance}
    return out


@pytest.mark.parametrize("facts, move, agrees", [
    #: 1.96 % SHOWN 2.0 %: the tile says « Spot buying », spotting agrees (coherence audit, incoherence 8)
    (_flow("49000", "2500000", "2000000"), "up", True),
    #: THE VENUES SUMMED OVER $1M, BINANCE'S VOLUME UNDER IT: « Spot volume too thin to read », no agreement
    (_flow("60000", "2000000", "800000"), "up", False),
    #: A MARKET COINBASE ALONE READS: its floor on Coinbase's volume
    (_flow("60000", "2000000", None, "Coinbase"), "up", True),
    #: BINANCE'S VOLUME NOT READ ON A MARKET IT LISTS: « Not available », no agreement
    (_flow("60000", "2000000", None), "up", False),
    #: BINANCE'S VOLUME SHOWN $1.0M: the floor judged as shown
    (_flow("-60000", "2000000", "999950"), "down", True),
    (_flow("-60000", "2000000", "2000000"), "up", False),
])
def test_spotting_agrees_exactly_when_the_cvd_spot_tile_reads_the_move(facts, move, agrees):
    """Technical design AD-69, AT-12: the alert's « spot agrees » and the CVD Spot tile beside it never disagree."""
    tile = readings.spot_pressure(facts, "1h")["words"]
    got = dt.agrees({"move": move, "kind": "reclaim"}, sf.spot(facts, "reclaim"))
    assert got is agrees and got == (tile == ("Spot buying" if move == "up" else "Spot selling"))


def test_spotting_reads_the_hour_through_markets_own_functions_their_signatures_held(tmp_path, monkeypatch):
    """Verification and intent reviews: `merged` calls Markets' reading, its spot daily, its row and its facts, under
    spotting's writer, never renewing a kept series; each call bound to the real function's signature."""
    import inspect
    from openinterests.market import markets_facts as mf
    calls, got = {}, _got()

    def stub(name, out):
        real = getattr(mf, name)

        def f(*a, **k):
            inspect.signature(real).bind(*a, **k)
            calls[name] = k
            return out
        monkeypatch.setattr(mf, name, f)
    stub("reading", ({"r": 1}, {"perps": 1}))
    stub("spot_daily_kept", {})
    stub("markets_reading", {"m": 1})
    stub("facts_of", (got, None))
    cap = _capture()
    facts, row = sf.merged(tmp_path, COIN, now_ms=NOW, capture=cap, read=lambda *a, **k: [],
                           daily_read=lambda *a, **k: [], coinbase_rows=lambda c: {})
    assert calls["reading"]["writer"] == "spotting" and calls["reading"]["renew"] is False
    assert facts is got
    assert row == columns.facts(cap, columns.bases(tmp_path, cap), {"markets": {COIN: got}, "at": {COIN: NOW}},
                                now_ms=NOW)[COIN]


def test_a_value_spotting_did_not_read_keeps_the_pass_s_never_a_hole(tmp_path):
    """Adversarial review: a Binance read timed out during spotting's run leaves the pass's values, not empty tiles."""
    cap = _capture()
    (tmp_path / "markets-facts.json").write_text(json.dumps(
        {"t_ms": NOW - H, "markets": {COIN: _got(spot_cvd={"1h": "50000", "24h": "70000"}, src={"bybit": {"oi": {"": "5"}}})},
         "at": {COIN: NOW - 40 * 60_000}}))
    partial = {k: v for k, v in _got().items() if k not in ("spot_cvd_volume", "spot_cvd_source")}
    partial["spot_cvd"] = {"1h": None}
    sf.keep(tmp_path, {COIN: (partial, NOW - 60_000)}, now_ms=NOW)
    doc = web_decide._facts_doc(tmp_path)
    #: THE PASS'S ROW WHOLE, DATED AS IT IS: never a hole, never an older value dated as the hour's
    assert doc["markets"][COIN]["spot_cvd"] == {"1h": "50000", "24h": "70000"} and doc["at"][COIN] == NOW - 40 * 60_000
    assert doc["markets"][COIN]["volume_x"] == {"1h": "3.2", "24h": "1.1"}
    #: SPOTTING'S WHOLE ROW: shown, the other sources' reads kept
    sf.keep(tmp_path, {COIN: (_got(spot_cvd={"1h": "60000", "24h": "1"}), NOW - 60_000)}, now_ms=NOW)
    doc = web_decide._facts_doc(tmp_path)
    assert doc["at"][COIN] == NOW - 60_000 and doc["markets"][COIN]["src"] == {"bybit": {"oi": {"": "5"}}}
