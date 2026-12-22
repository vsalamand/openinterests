"""THE MARKET DATA COLUMN'S TILES (framing 88, lot 2): each figure is Markets' own for the asset, each pill the words of
its rule in `readings`, neutral in colour when the word is."""
from __future__ import annotations

import re
from decimal import Decimal as D
from html import unescape

from openinterests.app import asset_page, columns, market_data
from openinterests.ideas.strategies import divergence
from openinterests.market import readings


def _facts(**over) -> dict:
    f = {"type": "Crypto", "mark": D("10.5"), "oi": D("21000000"), "funding": D("0.0000125"),
         "volume_usd": {"24h": D("50000000")}, "volume_change": {"24h": D("12.5")},
         "volume_spot": {"24h": D("8000000")}, "spot_volume_change": {"24h": D("-20")},
         "spot_cvd": {"24h": D("-1500000")}, "spot_cvd_pct": {"24h": D("-18.75")},
         "cvd_perps": {"24h": D("3000000")}, "cvd_perps_pct": {"24h": D("6")}, "cvd_perps_volume": {"24h": D("50000000")},
         "oi_change": {"24h": D("3.2")}, "volatility": {"1D": D("4.1")}, "volatility_x": {"90d": D("1.6")},
         "rsi": {"1h": D("55"), "4h": D("61"), "1D": D("48"), "1W": D("52")}, "rsi_div": {"1h": 0}}
    f.update(over)
    return f


def _tile(html: str, tile: str) -> str:
    m = re.search(r'<div class="mdc[^"]*" data-t="' + tile + r'">(.*?)</div></div>(?=<div class="mdc|</div></aside>)',
                  html, re.S)
    assert m, tile
    return m.group(1)


def _shown(fragment: str, period: str = "24h") -> str:
    """The text a reader sees at `period`: the other periods' parts dropped, the tags stripped."""
    fragment = re.sub(r'<(\w+)[^>]*data-p="(?!' + period + r'")[^"]*"[^>]*>.*?</\1>', "", fragment, flags=re.S)
    return unescape(re.sub(r"<[^>]+>", " ", fragment))


def test_each_tile_shows_markets_figure_for_the_asset():
    f = _facts()
    html = market_data.column("AVAX", f, period="24h", pair="AVAXUSDT", books="binance:AVAXUSDT", series="/s?coin=avax")
    for tile, metric, window in (("svol", "volume_spot", "24h"), ("act", "volume_usd", "24h"),
                                 ("cvs", "spot_cvd", "24h"), ("cvs", "spot_cvd_pct", "24h"),
                                 ("prs", "cvd_perps", "24h"), ("prs", "cvd_perps_pct", "24h"),
                                 ("pos", "oi_change", "24h")):
        markets = columns.value_text(metric, columns.value(f, metric, window), window)
        assert markets in _shown(_tile(html, tile)), (tile, metric, markets)
    #: THE FUNDING AS THE HEADER WRITES IT, ITS APR BESIDE IT (framing 106: one funding string everywhere); the open
    #: interest's total is the header's, its row the period's change (framing 106)
    rate, apr = asset_page.funding_text(f["funding"])
    assert f"{rate} {apr} APR" in " ".join(_shown(_tile(html, "fund")).split())
    assert columns.value_text("oi", columns.value(f, "oi", None), None) not in _shown(_tile(html, "pos"))


def test_a_figure_not_read_says_not_available():
    f = _facts(volume_spot={}, oi_change={})
    html = market_data.column("AVAX", f, period="24h")
    assert "Not available" in _shown(_tile(html, "svol"))
    assert "Not available" in _shown(_tile(html, "pos"))


def test_each_pill_is_its_rules_words_neutral_when_the_word_is():
    f = _facts()
    html = market_data.column("AVAX", f, period="24h", pair="AVAXUSDT", series="/s?coin=avax")
    for tile, r in (("svol", readings.spot_activity(f, "24h")), ("act", readings.perps_activity(f, "24h")),
                    ("cvs", readings.spot_pressure(f, "24h")), ("prs", readings.perps_pressure(f, "24h")),
                    ("pos", readings.oi_quadrant(f, "24h")), ("fund", readings.funding(f))):
        pill = re.search(r'<span class="(mdp[^"]*)"(?: data-p="24h")?>([^<]*)</span>', _shown_pills(_tile(html, tile)))
        #: ONE STATUS WORD GROUP (framing 106): the rule's words, a usual volume silent, the funding's side alone
        assert pill and unescape(pill.group(2)) == market_data.status(r["words"]), (tile, r["words"])
        sided = r["tone"] == readings.HOT and (r["words"].startswith(market_data.POS + market_data.NEG) or bool(r.get("side")))
        assert (" pos" in pill.group(1) or " neg" in pill.group(1)) == sided, (tile, pill.group(1))
    #: OPEN INTEREST'S PILL: Coinglass's quadrant (C9, `test_c9_…` below)


def _shown_pills(fragment: str) -> str:
    return re.sub(r'<span class="mdp[^"]*" data-p="(?!24h)[^"]*">[^<]*</span>', "", fragment)


def test_a_side_word_is_green_or_red_a_neutral_word_never():
    assert market_data.side({"tone": readings.HOT, "words": "Spot selling · −18.8% of volume"}) == "neg"
    assert market_data.side({"tone": readings.HOT, "words": "Bullish divergence"}) == "pos"
    assert market_data.side({"tone": readings.HOT, "words": "Overbought"}) == ""
    assert market_data.side({"tone": readings.USUAL, "words": "No clear pressure"}) == ""


def test_the_rsi_pill_says_the_divergence_first():
    assert readings.rsi(_facts(rsi_div={"1h": 1}))["words"] == "Bullish divergence"
    assert readings.rsi(_facts(rsi_div={"1h": -1}))["words"] == "Bearish divergence"
    assert readings.rsi(_facts(rsi={"1h": D("75")}))["words"] == "Overbought"
    assert readings.rsi(_facts())["words"] == "Neutral"


# -- the divergence, pure (`divergence.last_regular`, five bars each side) ----------------------------------------------

def _bars(closes) -> list:
    return [{"t": i, "o": x, "h": x, "l": x, "c": x} for i, x in ((i, D(f"{c:.6f}")) for i, c in enumerate(closes))]


def _walk(points) -> list:
    """Closes joining `points` (index, price) by straight lines."""
    out = []
    for (i0, p0), (i1, p1) in zip(points, points[1:]):
        out += [p0 + (p1 - p0) * k / (i1 - i0) for k in range(i1 - i0)]
    return out + [points[-1][1]]


def test_a_higher_high_on_a_weaker_rsi_is_a_bearish_divergence():
    # a strong climb to 120, a pull back, then a slow grind to a marginally higher 121: RSI lower on the second high
    closes = _walk([(0, 100), (20, 120), (30, 110), (60, 121), (70, 112)])
    assert divergence.last_regular(_bars(closes), n=5) == "bearish"


def test_a_divergence_older_than_sixty_candles_is_no_longer_said():
    # the bearish divergence above, then 70 candles of a steady fall: its newer pivot confirmed too long ago
    closes = _walk([(0, 100), (20, 120), (30, 110), (60, 121), (70, 112), (140, 98)])
    assert divergence.last_regular(_bars(closes), n=5) is None


def test_a_lower_low_on_a_stronger_rsi_is_a_bullish_divergence():
    closes = _walk([(0, 120), (20, 100), (30, 110), (60, 99), (70, 108)])
    assert divergence.last_regular(_bars(closes), n=5) == "bullish"


def test_a_divergence_ended_by_a_close_beyond_its_second_pivot_is_no_longer_said():
    """AD-123's end rule (PRD 4.6, PO-REQ-114): the bullish divergence above, then a close under its second low."""
    closes = _walk([(0, 120), (20, 100), (30, 110), (60, 99), (70, 108), (80, 95)])
    assert divergence.last_regular(_bars(closes), n=5) is None


def test_no_divergence_when_price_and_rsi_agree():
    closes = _walk([(0, 110), (15, 100), (30, 110), (40, 105), (55, 125), (65, 118)])
    assert divergence.last_regular(_bars(closes), n=5) is None


# -- framing 88, C9, C11, C13 (2026-12-08, validated by Vincent: « ok je valide »; v8c-lecture-combinee.md §2) -------------

def _pill(html: str, tile: str, period: str = "24h"):
    m = re.search(r'<span class="(mdp[^"]*)" data-p="' + period + r'">([^<]*)</span>', _tile(html, tile))
    return m.group(2), m.group(1).split()[2:]


def test_c9_the_oi_pill_says_coinglass_s_quadrant_its_side_never_the_price_s_alone():
    """Vincent, 2026-12-08: « OI falling as price rises » green while the OI falls. The word says the side: New longs
    and New shorts in full green and red; Short covering and Long liquidation, money leaving, softened — each with CVD
    Perps on its side (C19)."""
    for oi, px, perps, words, colour in (("3.2", "1.5", "6", "New longs", ["pos"]),
                                         ("-3.2", "1.5", "6", "Short covering", ["pos", "soft"]),
                                         ("3.2", "-1.5", "-6", "New shorts", ["neg"]),
                                         ("-3.2", "-1.5", "-6", "Long liquidation", ["neg", "soft"]),
                                         ("1.9", "1.5", "6", "Positioning steady", []),
                                         ("3.2", "0", "6", "New positions", [])):
        html = market_data.column("AVAX", _facts(oi_change={"24h": D(oi)}, price_change={"24h": D(px)},
                                                 cvd_perps_pct={"24h": D(perps)}))
        assert _pill(html, "pos") == (words, colour), (oi, px)


#: THE OI BADGE'S TABLE (framing 88, C19): OI %, price %, CVD Perps %, its Binance volume → the words, the side
C19 = ((("7.8", "2.1", "-4", "50000000"), ("New positions", None)),        # META xyz, 2026-12-08: perps selling
       (("7.8", "2.1", "4", "50000000"), ("New longs", "pos")),
       (("7.8", "-2.1", "-4", "50000000"), ("New shorts", "neg")),
       (("7.8", "-2.1", "4", "50000000"), ("New positions", None)),
       (("7.8", "2.1", "1", "50000000"), ("New positions", None)),          # no clear pressure
       (("7.8", "2.1", "4", "900000"), ("New positions", None)),            # a thin contract: under the spot's floor
       (("7.8", "2.1", "4", None), ("New positions", None)),                # its volume not read
       (("7.8", "0", "4", "50000000"), ("New positions", None)),            # the price flat
       (("7.8", None, "4", "50000000"), ("New positions", None)),           # the price not read
       (("-7.8", "-2.1", "-4", "50000000"), ("Long liquidation", "neg soft")),
       (("-7.8", "2.1", "4", "50000000"), ("Short covering", "pos soft")),
       (("-7.8", "2.1", "-4", "50000000"), ("Positions closing", None)),
       (("-7.8", "0", "-4", "50000000"), ("Positions closing", None)),
       (("1.9", "2.1", "4", "50000000"), ("Positioning steady", None)))


def test_c19_the_oi_badge_names_a_side_only_with_the_perps_flow_on_it():
    for (oi, px, perps, vol), (words, side) in C19:
        f = _facts(oi_change={"24h": D(oi)}, price_change={} if px is None else {"24h": D(px)},
                   cvd_perps_pct={"24h": D(perps)}, cvd_perps_volume={} if vol is None else {"24h": D(vol)})
        got = readings.oi_quadrant(f, "24h")
        assert (got["words"], got.get("side")) == (words, side), (oi, px, perps, vol)
    #: THE CVD PERPS TILE UNDER THE FLOOR: the spot tile's words for its own, the perps named, not read
    got = readings.perps_pressure(_facts(cvd_perps_volume={"24h": D("900000")}), "24h")
    assert (got["words"], got["read"]) == ("Perps volume too thin to read", False)
    assert readings.spot_pressure(_facts(volume_spot={"24h": D("900000")}), "24h")["words"] == readings.THIN_SPOT
    #: THE PRICE CHANGE NO LONGER REPEATED IN THE OPEN INTEREST'S ROW (framing 106, DIRECTION §4.1): the header says it
    html = market_data.column("AVAX", _facts(oi_change={"24h": D("3.2")}, price_change={"24h": D("1.5")}))
    assert "Price" not in _shown(_tile(html, "pos"))


def test_c13_each_volume_tile_one_reference_its_usual_the_figure_and_the_pill_alike():
    """Vincent, 2026-12-08, on Vol Perps 24h: « Usual volume » beside « +273.6% », « clairement un heavy volume »."""
    f = _facts(volume_x={"24h": D("17.12")}, spot_volume_x={"24h": D("0.42")}, volume_change={"24h": D("273.6")})
    html = market_data.column("AVAX", f, pair="AVAXUSDT")
    act, svol = _shown(_tile(html, "act")), _shown(_tile(html, "svol"))
    assert "17.1× usual" in act and "273.6" not in act and _pill(html, "act") == ("Heavy volume", [])
    assert "0.4× usual" in svol and "−20" not in svol and _pill(html, "svol") == ("Thin volume", [])
    #: NO USUAL READ: the volume alone, its pill « Not available », never the period before
    html = market_data.column("AVAX", _facts(), pair="AVAXUSDT")
    assert "usual" not in _shown(_tile(html, "svol")) and _pill(html, "svol") == ("Not available", [])


#: THE STRK SCENES OF v8c (08 Dec 04:00 UTC and 07 Dec 05:00 UTC, 4h): P, O, CVD Perps %, CVD Spot %, Vol Perps ×,
#: Vol Spot × — the line each gives, and its colour
SCENES = (((2.2, 2.4, -2.7, 3.0, 25.91, 100.52), ("Spot-backed rally, perps selling", "pos")),
          ((13.4, 18.4, 1.4, 6.9, 15.61, 37.43), ("Spot-backed rally", "pos")),
          ((11.3, 6.4, 0.1, -3.9, 17.12, 32.10), None),
          ((103.4, 294.2, -0.2, 0.2, 12.45, None), None),
          ((2.0, -2.6, 4.0, -1.8, 3.0, 2.0), ("Short covering rally: perps buying back, spot not following", "")),
          #: the mirrors and the other branches of §2's table
          ((2.0, 3.0, 4.0, -3.0, 1.0, 1.0), ("Leverage-led rally: perps buying, spot selling", "")),
          ((2.0, -3.0, 4.0, 3.0, 1.0, 1.5), ("Short covering rally: perps buying back, spot buying", "pos")),
          ((-2.0, 3.0, -4.0, -3.0, 1.0, 0.8), ("Spot-backed drop, perps selling too", "")),
          ((-2.0, 3.0, -4.0, 1.0, 1.0, 1.0), ("Leverage-led drop: perps selling, spot not following", "")),
          ((-2.0, -3.0, -4.0, -3.0, 0.4, 1.2), ("Long liquidation sell-off: perps selling out, spot selling, thin volume",
                                                 "neg")),
          ((-2.0, -3.0, 1.0, -3.0, 1.0, 1.2), None),
          ((2.0, 1.9, 4.0, 3.0, 1.0, 1.0), None))


def _scene(p, o, perps, spot, vx, svx, w="4h", **over) -> dict:
    f = _facts(price_change={w: D(str(p))}, oi_change={w: D(str(o))}, cvd_perps_pct={w: D(str(perps))},
               spot_cvd_pct={w: D(str(spot))}, volume_spot={w: D("13500000")}, volume_x={w: D(str(vx))},
               cvd_perps_volume={w: D("13500000")},
               spot_volume_x={} if svx is None else {w: D(str(svx))}, cvd_perps={w: D("1")}, spot_cvd={w: D("1")})
    f.update(over)
    return f


def test_c11_the_combined_line_reads_the_oi_quadrant_and_who_carries_it_never_against_a_tile():
    for figures, line in SCENES:
        got = readings.combined(_scene(*figures), "4h")
        assert (got and (got["words"], got["side"])) == (line or None), figures
    #: CROWDED: the funding at its hot rate against the spot
    hot = D(readings.FUNDING_HOT_RATE)
    assert readings.combined(_scene(2, 3, 0, -3, 1, 1, funding=hot), "4h")["words"] == \
        "Crowded longs: funding high, spot selling"
    assert readings.combined(_scene(-2, 3, 0, 3, 1, 1, funding=-hot), "4h")["words"] == \
        "Crowded shorts: funding negative, spot buying"
    #: NEVER AGAINST THE CVD PERPS TILE (framing 88, C19): crowded longs while the perps sell, crowded shorts while
    #: they buy — said not
    assert readings.combined(_scene(2, 3, -4, -3, 1, 1, funding=hot), "4h") is None
    assert readings.combined(_scene(-2, 3, 4, 3, 1, 1, funding=-hot), "4h") is None
    #: THE PERPS FLOW UNDER ITS FLOOR: no line read on it
    assert readings.combined(_scene(2, 3, 4, 3, 1, 1, cvd_perps_volume={"4h": D("900000")}), "4h") is None
    #: NO LINE WITHOUT ITS INPUTS: the spot under its floor, a CVD missing, the price flat
    assert readings.combined(_scene(2, 3, 0, 3, 1, 1, volume_spot={"4h": D("900000")}), "4h") is None
    assert readings.combined(_scene(2, 3, 0, 3, 1, 1, cvd_perps_pct={}), "4h") is None
    assert readings.combined(_scene(0, 3, 0, 3, 1, 1), "4h") is None


def test_c11_the_line_heads_the_column_at_its_period_and_is_absent_without_one():
    html = market_data.column("AVAX", _scene(13.4, 18.4, 1.4, 6.9, 15.61, 37.43), period="4h")
    head = re.search(r'<div class="mdcb pos" data-p="4h"[^>]*>([^<]*)</div>', html)
    assert head and head.group(1) == "Spot-backed rally"
    assert html.index('class="mdcb') < html.index('data-t="svol"')
    assert 'data-p="24h"' not in re.findall(r'<div class="mdcb[^>]*>', html)[0] and len(re.findall('class="mdcb', html)) == 1
