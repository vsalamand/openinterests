"""THE ALERT'S TEXTS AGAINST THE COPYWRITER'S (ux-epic-spotting-notifications, copy/COPY.md, section 1, compact form
validated by Vincent on 2026-12-16): one event, a 13-event hour, a 52-event hour split between events; no direction
word in any of them (AD-20)."""
from __future__ import annotations

from datetime import datetime, timezone

from openinterests.spotting import detect as dt
from openinterests.spotting import texts as tx

CLOSE = int(datetime(2026, 12, 16, 15, 0, tzinfo=timezone.utc).timestamp() * 1000)
BASE = "https://app.openinterests.trade"


def _level(coin, kind, names, price, close, **kw):
    e = {"id": dt.event_id(coin, kind, names, CLOSE), "coin": coin, "kind": kind,
         "levels": [{"name": n, "price": price} for n in names], "close_ms": CLOSE, "close": close,
         "mean_rate": None, "move": "up"}
    e.update(kw)
    return e


def _flip(coin, mean):
    return {"id": dt.event_id(coin, dt.FUNDING_FLIP, [], CLOSE), "coin": coin, "kind": dt.FUNDING_FLIP, "levels": [],
            "close_ms": CLOSE, "close": "10", "mean_rate": mean, "move": None}


def test_one_event_is_the_copy_s_sp_uj_1_message():
    line = {"event": _level("SOL", dt.RECLAIM, ["PDL"], "181.98", "183.10"),
            "readings": ["Heavy volume", "Spot buying", "Perps selling", "Short covering"]}
    [m] = tx.messages(CLOSE, [line], BASE)
    assert m["text"] == ("<b>1h close · 15:00 UTC</b>\n\n"
                         "🧹 <b>SOL</b> swept PDL $181.98\n"
                         "Close $183.10 · Heavy volume\n"
                         "Spot buying · Perps selling\n"
                         "Short covering")
    assert m["buttons"] == [("Open SOL", f"{BASE}/asset/sol/?spot={line['event']['id']}")]
    assert m["events"] == [line["event"]["id"]]


def test_every_reading_usual_leaves_the_figure_alone_and_two_levels_are_named_in_one_line():
    line = {"event": _level("BTC", dt.RECLAIM, ["PDL", "PWL"], "92100", "92480"), "readings": []}
    [m] = tx.messages(CLOSE, [line], BASE)
    assert m["text"].endswith("🧹 <b>BTC</b> swept PDL · PWL $92,100\nClose $92,480")


def test_a_funding_flip_states_its_sign_and_its_24_hour_mean():
    """S5 (framing 99-pre-order-review-s5, Vincent 2026-12-20): the validated « 24h mean x » reads « 24h: mean x », its
    readings after it on that line, under the one « 24h: » label, whatever the style."""
    for window in (None, "24h"):
        [m] = tx.messages(CLOSE, [{"event": _flip("AVAX", "-0.000012"), "readings": ["Heavy volume"],
                                   "window": window}], BASE)
        assert "🔄 <b>AVAX</b> funding flipped negative\n24h: mean −0.0012%/h · Heavy volume" in m["text"]
    [m] = tx.messages(CLOSE, [{"event": _flip("AVAX", "-0.000012"), "readings": []}], BASE)
    assert m["text"].endswith("funding flipped negative\n24h: mean −0.0012%/h")
    from openinterests.spotting import facts as sf
    assert tx.FUNDING_WINDOW == sf.WINDOW[dt.FUNDING_FLIP] == sf.readings_window(dt.FUNDING_FLIP, "intraday")


# -- S5: the readings on 24h, the swing's window (PO-OQ-3; framing 99-pre-order-review-s5, Vincent 2026-12-20) ---------

def test_on_24h_close_stands_alone_and_24h_leads_the_readings_once_sp_uj_1():
    line = {"event": _level("SOL", dt.RECLAIM, ["PDL"], "181.98", "183.10"),
            "readings": ["Heavy volume", "Perps selling", "New shorts"], "window": "24h"}
    [m] = tx.messages(CLOSE, [line], BASE)
    assert m["text"] == ("<b>1h close · 15:00 UTC</b>\n\n"
                         "🧹 <b>SOL</b> swept PDL $181.98\n"
                         "Close $183.10\n"
                         "24h: Heavy volume · Perps selling\n"
                         "New shorts")
    assert m["buttons"] == [("Open SOL", f"{BASE}/asset/sol/?spot={line['event']['id']}")]


def test_the_busy_hour_on_24h_as_the_mock_up_draws_it():
    """The mock-up's busy hour (Dec 15, 03:00 UTC close): ETH's readings break the line under one label, HYPE's flip adds
    no line, BTC's close alone; no detail line passes 36 characters."""
    hour = CLOSE - 12 * 3_600_000
    eth = _level("ETH", dt.BREAK_HOLD, ["PDL"], "3312.4", "3296.1", close_ms=hour)
    hype = dict(_flip("HYPE", "0.0000110"), close_ms=hour)
    btc = _level("BTC", dt.RECLAIM, ["PDL", "PWL"], "99420", "99640", close_ms=hour)
    lines = [{"event": eth, "readings": ["Heavy volume", "Spot selling", "Perps selling", "New shorts"], "window": "24h"},
             {"event": hype, "readings": ["Heavy volume"]},
             {"event": btc, "readings": ["Positions closing"], "window": "24h"}]
    [m] = tx.messages(hour, lines, BASE)
    assert ("💥 <b>ETH</b> broke and held PDL $3,312.4\nClose $3,296.1\n24h: Heavy volume · Spot selling\n"
            "Perps selling · New shorts\n\n"
            "🔄 <b>HYPE</b> funding flipped positive\n24h: mean 0.0011%/h · Heavy volume\n\n"
            "🧹 <b>BTC</b> swept PDL · PWL $99,420\nClose $99,640\n24h: Positions closing") in m["text"]
    for line in lines:
        assert all(len(x) <= tx.LINE_CHARS for x in tx.detail(line["event"], line["readings"], line.get("window")))


def test_on_24h_with_no_reading_hot_the_close_alone_and_no_label():
    line = {"event": _level("BTC", dt.RECLAIM, ["PDL"], "92100", "92480"), "readings": [], "window": "24h"}
    [m] = tx.messages(CLOSE, [line], BASE)
    assert m["text"].endswith("$92,100\nClose $92,480")


def _hour(n):
    kinds = [dt.BREAK_HOLD, dt.BREAK_HOLD, dt.RECLAIM] + [dt.RECLAIM] * (n - 3)
    out = []
    for i, kind in enumerate(kinds):
        coin = ["ETH", "HYPE", "BTC"][i] if i < 3 else f"C{i:02d}"
        e = _flip(coin, "-0.000012") if i == 4 else _level(coin, kind, ["PDL"], "3180.40", "3152.60")
        out.append({"event": e, "readings": ["Heavy volume"] if i % 2 else []})
    return out


def test_thirteen_events_show_three_blocks_fold_ten_with_their_links_and_give_three_buttons():
    lines = _hour(13)
    [m] = tx.messages(CLOSE, lines, BASE)
    head, rest = m["text"].split("\n\n", 1)
    assert head == "<b>1h close · 15:00 UTC · 🧹10 💥2 🔄1</b>"
    shown, folded = rest.split("<blockquote expandable>")
    assert shown.count("<a href") == 0 and shown.startswith("💥 <b>ETH</b> broke and held PDL $3,180.4")
    assert folded.endswith("</blockquote>") and folded.count("<a href") == 10
    assert '🧹 <a href="https://app.openinterests.trade/asset/c03/?spot=' in folded
    assert [b[0] for b in m["buttons"]] == ["Open ETH", "Open HYPE", "Open BTC"]
    assert m["events"] == [x["event"]["id"] for x in lines]


def test_four_events_show_every_block_unfolded():
    [m] = tx.messages(CLOSE, _hour(4), BASE)
    assert "<blockquote" not in m["text"] and len(m["buttons"]) == 3
    #: the fourth market, without a button, keeps its coin's link
    assert m["text"].count("<a href") == 1


def test_fifty_two_events_split_between_events_the_first_message_counting_the_whole_close():
    lines = _hour(52)
    ms = tx.messages(CLOSE, lines, BASE)
    assert len(ms) == 2
    first, second = ms
    n = sum(1 for x in lines if x["event"]["kind"] == dt.RECLAIM)
    assert first["text"].startswith(f"<b>1h close · 15:00 UTC · 🧹{n} 💥2 🔄1</b>\n\n")
    assert second["text"].startswith("<b>1h close · 15:00 UTC · continued</b>\n\n<blockquote expandable>")
    assert second["text"].endswith("</blockquote>") and second["buttons"] == []
    assert len(first["buttons"]) == 3
    #: NOTHING DROPPED, IN SORT ORDER, NEVER INSIDE A BLOCK
    assert first["events"] + second["events"] == [x["event"]["id"] for x in lines]
    for m in ms:
        assert len(m["text"]) <= 4096
        assert m["text"].count("<blockquote") == m["text"].count("</blockquote>") == 1


def test_no_rendered_message_holds_a_direction_word():
    lines = _hour(52) + [{"event": _level("SOL", dt.RECLAIM, ["PDL"], "1", "1"),
                          "readings": ["Spot buying", "Perps selling", "New longs", "Long liquidation",
                                       "Shorts pay · 12.0% APR", "Bullish RSI div 1h", "Volatility expanding"]},
                       {"event": _level("ETH", dt.RECLAIM, ["PDH"], "1", "1"),
                        "readings": ["Bearish RSI div 1D", "Bearish RSI div 4h"]}]
    for m in tx.messages(CLOSE, lines, BASE):
        assert tx.direction_words(m["text"]) == []
        assert "≈" not in m["text"] and "≤" not in m["text"] and "—" not in m["text"]
    #: SP-REQ-14 EXEMPTS THE TWO EXACT NAMES ONLY (round 29, Vincent's « ok » of 2026-12-22): any other side word stays
    assert tx.direction_words("Bullish divergence") == ["bullish"]
    for words in ("Bullish RSI divergence", "bullish RSI div 1h", "Bearish RSI div 2h", "Bearish RSI div 4hx",
                  "Bullish RSI div 1h · bullish"):
        assert tx.direction_words(words) in (["bullish"], ["bearish"]), words


def test_the_link_carries_the_market_and_the_event_id_only():
    #: THE PAGE'S OWN ADDRESS, NEVER A REDIRECT (Vincent, 2026-12-20: an xyz market's alert opened « Not found »)
    assert tx.asset_url(BASE + "/", "xyz:TSLA", "ab12") == f"{BASE}/asset/xyz-tsla/?spot=ab12"
    from openinterests.app import ui
    for coin in ("SOL", "kPEPE", "xyz:GOLD", "xyz:BRENTOIL"):
        assert tx.asset_url(BASE, coin, "e1") == f"{BASE}{ui.asset_href(coin)}?spot=e1"
    assert tx.plain('<b>1h</b> <a href="x">S&amp;P</a>') == "1h S&P"
