"""THE MARKET DATA COLUMN'S TILES (framing 88, lot 2): each figure is Markets' own for the asset, each pill the words of
its rule in `readings`, neutral in colour when the word is."""
from __future__ import annotations

import re
from decimal import Decimal as D
from html import unescape

from openinterests.app import columns, market_data
from openinterests.ideas.strategies import divergence
from openinterests.market import readings


def _facts(**over) -> dict:
    f = {"type": "Crypto", "mark": D("10.5"), "oi": D("21000000"), "funding": D("0.0000125"),
         "volume_usd": {"24h": D("50000000")}, "volume_change": {"24h": D("12.5")},
         "volume_spot": {"24h": D("8000000")}, "spot_volume_change": {"24h": D("-20")},
         "spot_cvd": {"24h": D("-1500000")}, "spot_cvd_pct": {"24h": D("-18.75")},
         "cvd_perps": {"24h": D("3000000")}, "cvd_perps_pct": {"24h": D("6")},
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
    for tile, metric, window in (("svol", "volume_spot", "24h"), ("svol", "spot_volume_change", "24h"),
                                 ("act", "volume_usd", "24h"), ("act", "volume_change", "24h"),
                                 ("cvs", "spot_cvd", "24h"), ("cvs", "spot_cvd_pct", "24h"),
                                 ("prs", "cvd_perps", "24h"), ("prs", "cvd_perps_pct", "24h"),
                                 ("pos", "oi_change", "24h"), ("pos", "oi", None),
                                 ("fund", "funding", "%/h"), ("vol", "volatility", "1D"), ("rsi", "rsi", "1h")):
        markets = columns.value_text(metric, columns.value(f, metric, window), window)
        assert markets in _shown(_tile(html, tile)), (tile, metric, markets)


def test_a_figure_not_read_says_not_available():
    f = _facts(volume_spot={}, oi_change={})
    html = market_data.column("AVAX", f, period="24h")
    assert "Not available" in _shown(_tile(html, "svol"))
    assert "Not available" in _shown(_tile(html, "pos"))


def test_each_pill_is_its_rules_words_neutral_when_the_word_is():
    f = _facts()
    html = market_data.column("AVAX", f, period="24h", pair="AVAXUSDT", series="/s?coin=avax")
    for tile, r in (("svol", readings.spot_activity(f, "24h")), ("act", readings.activity(f, "24h")),
                    ("cvs", readings.spot_pressure(f, "24h")), ("prs", readings.perps_pressure(f, "24h")),
                    ("pos", readings.positioning(f, "24h")), ("fund", readings.funding(f)),
                    ("vol", readings.volatility(f)), ("rsi", readings.rsi(f))):
        pill = re.search(r'<span class="(mdp[^"]*)"(?: data-p="24h")?>([^<]*)</span>', _shown_pills(_tile(html, tile)))
        assert pill and unescape(pill.group(2)) == r["words"], (tile, r["words"])
        sided = r["tone"] == readings.HOT and (r["words"].startswith(market_data.POS + market_data.NEG)
                                               or r["words"].endswith(market_data.OI_POS + market_data.OI_NEG))
        assert (" pos" in pill.group(1) or " neg" in pill.group(1)) == sided, (tile, pill.group(1))
    #: OPEN INTEREST'S PILL IN THE MARKET SIDE ITS WORD MEANS, the price's direction (review of 3de5a9d7)
    for oi, px, words, colour in (("3.2", "-1.5", "OI rising as price falls", "neg"),
                                  ("-3.2", "1.5", "OI falling as price rises", "pos"),
                                  ("3.2", "1.5", "OI rising as price rises", "pos"), ("3.2", "0", "OI rising", "")):
        g = _facts(oi_change={"24h": D(oi)}, price_change={"24h": D(px)})
        pill = re.search(r'<span class="(mdp[^"]*)" data-p="24h">([^<]*)</span>', _tile(market_data.column("AVAX", g), "pos"))
        assert pill.group(2) == words and pill.group(1).split()[2:] == ([colour] if colour else []), (words, pill.group(1))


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


def test_no_divergence_when_price_and_rsi_agree():
    closes = _walk([(0, 110), (15, 100), (30, 110), (40, 105), (55, 125), (65, 118)])
    assert divergence.last_regular(_bars(closes), n=5) is None
