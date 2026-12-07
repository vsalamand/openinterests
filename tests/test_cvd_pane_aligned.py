"""THE CVD PANE ON THE PRICE CHART'S BARS (Vincent, 2026-10-15, on #975): the same instants at the same horizontal
positions — the pane's points are the price chart's bar times, a value where the CVD is known and a whitespace bar
where it is not (a venue's gap, a candle Coinbase lacks, the forming candle), never interpolated nor collapsed —; zoom
and pan synchronised both ways on the logical range, both price scales of one width; each segment green when the CVD
rises, red when it falls, whatever its side of zero. One rule for every page that carries the pane (`chart.CVD_JS`)."""
from __future__ import annotations



from openinterests.market import chart

UP, DOWN, FLAT = "#4ADE80", "#FB7185", "#9A9A96"         # the candles' palette; the pane's neutral line


def test_the_pane_scrolls_and_scales_and_links_both_ways():
    js = chart.CVD_JS
    assert "subscribeVisibleLogicalRangeChange" in js and "minimumWidth" in js and "oiCvdSeries(" in js
    assert "handleScroll: true" in js and "handleScale: true" in js
