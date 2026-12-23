"""THE CHART'S ORDER TAGS OF FRAMING 106, LOT 6b (`openinterests-reviews/106-asset-page`, mock-ups validated by Vincent on
2026-12-21: « j'adore, bravo. Je valide ! »; BUILD-NOTES « The rules of the axis »). Every figure here is the mock-up's own,
computed as served (`level_pnl`: size × distance from the entry, no fee):

- `ticket-review-1280`: 0.050 BTC long at Mark $45,143, stop $44,400, Target $46,800: « Stop −$37.15 », « Target
  +$82.85 », the box « RR 2.2 », the ticket's Liq. price tagged « Liq. price » and kept out of the frame;
- `limit-1280`: the same at a Limit of $44,800: « Stop −$20.00 », « Target +$100.00 », « RR 5.0 », its entry white,
  untagged, its P&L counted from the entry line as it is dragged (`follow`);
- `position-open-1280`: long 0.050 from $44,907: « Stop −$25.35 », « Target +$94.65 », the box « Long 0.05 », its Liq.
  price; a position's P&L signed (a stop past the entry is a gain);
- `order-resting-1280`: the Limit resting: « Stop −$20.00 », « Target +$100.00 », « RR 5.0 »;
- each line in the page's palette (rule 5): the stop and Liq. price red, the Target green, the entry white;
- the chart's library carries the tags' code, and every indicator series stays off the axis (rule 1, third tier)."""
from __future__ import annotations

import json
import re
from decimal import Decimal as D

from openinterests.app import asset_page
from openinterests.market import chart

RED, GREEN, WHITE = "#F0616D", "#3DD68C", "#ECEDEF"
FIG = {"qty": "0.05", "at": "45143", "lev": 10, "value": "$2,257", "rr": "2.2", "liq": "$41,143", "szd": 5, "stop": "44400"}


def _prep(kind="market", **fig):
    d = {"direction": "long", "kind": kind, "stop": "44400", "target": "46800"}
    if kind == "limit":
        d["entry"] = "44800"
    return asset_page.chart_payload("BTC", {"coin": "BTC", "panel": "prepare", "draft": d, "now": "45143",
                                            "figures": dict(FIG, **fig)}, [], now_ms=1_766_000_000_000, net="main")


def _by(p):
    return {x["title"]: x for x in p["held"]}


def test_a_market_ticket_s_lines_carry_the_ticket_s_risk_and_gain():
    p = _prep()
    by = _by(p)
    assert by["Stop"]["tag"] == "Stop −$37.15" and by["Target"]["tag"] == "Target +$82.85", by
    assert p["boxlab"] == "RR 2.2" and p["tags"] is True
    assert p["pnl"] == {"qty": 0.05, "at": 45143.0, "short": False, "abs": True, "follow": False}
    #: THE TICKET'S LIQ. PRICE, TAGGED, NEVER WEIGHED BY THE FRAME
    assert by["Liquidation"] == {"price": 41143.0, "title": "Liquidation", "name": "Liquidation", "frame": False,
                                 "color": RED, "tag": "Liq. price"}
    assert (by["Stop"]["color"], by["Target"]["color"]) == (RED, GREEN)
    #: A MARKET'S ENTRY IS THE LAST PRICE: no entry line, one tag (rule 3)
    assert "Entry" not in by


def test_a_limit_s_entry_is_white_untagged_and_its_figures_follow_its_line():
    p = _prep("limit", at="44800", rr="5.0", liq="$40,830")
    by = _by(p)
    assert by["Stop"]["tag"] == "Stop −$20.00" and by["Target"]["tag"] == "Target +$100.00", by
    assert by["Entry"]["tag"] == "" and by["Entry"]["color"] == WHITE and by["Entry"]["price"] == 44800.0
    assert by["Liquidation"]["price"] == 40830.0 and p["boxlab"] == "RR 5.0"
    assert p["pnl"]["follow"] is True and p["pnl"]["at"] == 44800.0


def test_a_ticket_without_a_size_says_its_words_alone():
    p = _prep(qty=None, liq=None, rr="—")
    by = _by(p)
    assert by["Stop"]["tag"] == "Stop" and by["Target"]["tag"] == "Target" and "pnl" not in p
    assert "Liquidation" not in by and p["boxlab"] is None


def _held(stop=44400.0, direction="long", size="0.05", shown=None):
    lines = [{"price": 44907.0, "title": "Entry", "color": "#58a6ff", "name": "Filled"},
             {"price": stop, "title": "Stop", "color": "#FB7185"},
             {"price": 46800.0, "title": "Target", "color": "#4ADE80"},
             {"price": 40928.0, "title": "Liquidation", "color": "#F0A93B", "name": "Liquidation"}]
    state = {"coin": "BTC", "panel": "filled", "now": "45143",
             "trade": {"direction": direction, "kind": "limit", "limit": "44907", "stop": "44400", "target": "46800"},
             "held": {"lines": lines, "held": {"entry": "44907", "size": size if direction == "long" else "-" + size,
                                               "liq": "40928"}, "block": {"shown": shown or {}}}}
    return asset_page.chart_payload("BTC", state, [], now_ms=1_766_000_000_000, net="main")


def test_a_position_s_lines_say_the_block_s_p_and_l_and_its_size_held():
    p = _held()
    by = _by(p)
    assert by["Stop"]["tag"] == "Stop −$25.35" and by["Target"]["tag"] == "Target +$94.65", by
    assert by["Liquidation"]["tag"] == "Liq. price" and by["Liquidation"]["color"] == RED
    assert by["Entry"]["tag"] == "" and by["Entry"]["color"] == WHITE
    assert p["boxlab"] == "Long 0.05" and p["quiet"] is True
    assert p["pnl"] == {"qty": 0.05, "at": 44907.0, "short": False, "abs": False, "follow": False}
    #: THE SAME FIGURE AS THE BLOCK'S (`level_hat`)
    assert asset_page.level_hat("0.05", "44907", "44400", short=False).endswith(">−$25.35</em>")
    #: ITS BOX TO THE STOP AND THE TARGET IN FORCE
    assert (p["stop"], p["target"], p["entry"]) == (44400.0, 46800.0, 44907.0)


def test_a_position_s_level_of_a_fixed_size_says_the_p_and_l_of_that_size():
    """The order the block names (`block.shown`) covers part of the position: its tag, drawn and dragged, counts that
    size, the block's own figure; one over what is held, the size held."""
    state = lambda sz: _held(shown={"stop": {"oid": 7, "px": "44400", "sz": sz}, "target": None})       # noqa: E731
    p = state("0.02")
    assert _by(p)["Stop"]["tag"] == "Stop \u2212$10.14" and _by(p)["Target"]["tag"] == "Target +$94.65"
    assert p["pnl"]["qty"] == 0.05 and p["pnl"]["of"] == {"Stop": 0.02}
    assert _by(state("0.09"))["Stop"]["tag"] == "Stop \u2212$25.35" and "of" not in state("0.09")["pnl"]
    assert "of" not in state("0")["pnl"]                       # the position's own TP/SL: its whole size


def test_a_position_s_stop_past_its_entry_is_a_gain_and_a_short_counts_the_other_way():
    assert _by(_held(stop=45100.0))["Stop"]["tag"] == "Stop +$9.65"
    p = _held(direction="short")
    assert p["boxlab"] == "Short 0.05" and p["pnl"]["short"] is True
    assert _by(p)["Stop"]["tag"] == "Stop +$25.35"        # a short's stop under its entry: in profit


def test_an_order_resting_says_its_risk_and_gain_at_its_size():
    state = {"coin": "BTC", "panel": "prepared", "signed": True, "on_book": True, "now": "45143",
             "trade": {"direction": "long", "kind": "limit", "limit": "44800", "stop": "44400", "target": "46800",
                       "rr": "5.0"},
             "risk": "$20.00", "size": "0.05 BTC · $2,240"}
    p = asset_page.chart_payload("BTC", state, [], now_ms=1_766_000_000_000, net="main")
    by = _by(p)
    assert by["Stop"]["tag"] == "Stop −$20.00" and by["Target"]["tag"] == "Target +$100.00", by
    assert by["Entry"]["role"] == "placed" and by["Entry"]["tag"] == "" and p["boxlab"] == "RR 5.0"


def _tag_pnl(cases):
    """`oiTagPnl` of the chart's own code, run in node, on each `(qty, at, price, short, abs, key)`."""
    import shutil
    import subprocess

    import pytest

    from openinterests.market.chart_tags import TAGS_JS
    from tests.test_compact_money_boundary import _fn
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not on this machine")
    src = ";".join(_fn(TAGS_JS, f) for f in re.findall(r"^function (oi\w+)\(", TAGS_JS, re.M))
    body = ("var out = " + json.dumps(cases) + ".map(function (c) { return oiTagPnl({qty: c[0], at: c[1], short: c[3],"
            " abs: c[4]}, c[5], c[2]); });")
    out = subprocess.run([node], input=src + ";" + body + "console.log(JSON.stringify(out))", capture_output=True,
                         text=True, check=True).stdout
    return json.loads(out)


def test_a_tag_s_cents_are_the_block_s_half_even_ones():
    """Review of #1837: the block's P&L is the server's (`level_pnl`, `quantize`: half to even), the tag counted again in
    the browser while a line is dragged: 0.15 × 10.3 = 1.545 is « −$1.54 » in the block, so on the tag — never
    « −$1.55 »; every case below the server's figure to the cent, as `level_hat` says it, zero without a sign."""
    assert _tag_pnl([[0.15, 20, 9.7, False, False, "Stop"]]) == ["\u2212$1.54"]
    assert asset_page.level_hat(D("0.15"), D("20"), D("9.7"), short=False).endswith(">\u2212$1.54</em>")
    cases = [[0.15, 20, 9.7, False, False, "Stop"], [0.15, 20, 30.3, True, False, "Stop"],
             [0.5, 10.5, 10.53, False, False, "Target"], [0.5, 10.5, 10.51, False, False, "Target"],
             [1.91, 10.5, 10.4, False, False, "Stop"], [0.05, 44907, 44400, False, False, "Stop"],
             [0.05, 45143, 46800, False, True, "Target"], [0.05, 45143, 44400, False, True, "Stop"],
             [3, 1.005, 1.01, False, False, "Target"], [0.25, 100.02, 100, True, False, "Stop"],
             [12345.6, 0.004282, 0.004301, False, False, "Target"], [0.001, 101234.5, 99999.5, False, False, "Stop"]]
    want = []
    for qty, at, px, short, ab, key in cases:
        x = asset_page.level_pnl(D(str(qty)), D(str(at)), D(str(px)), short=short)
        neg = key == "Stop" if ab else x < 0
        want.append(("" if not x else "\u2212" if neg else "+") + f"${abs(x):,}")
    assert _tag_pnl(cases) == want


def test_the_chart_s_library_carries_the_tags_and_no_indicator_value_on_the_axis():
    lib = chart.library()
    assert "function oiTagsRun(" in lib and "function oiTagLay(" in lib and "OI_TG_H = 20" in lib
    #: RULE 1, THIRD TIER: every series the indicators add keeps its value off the axis, until he asks for it (lot 3, « Value
    #: on the scale », never on by default)
    for m in re.finditer(r"addSeries\((?:LightweightCharts|L)\.LineSeries, \{[^}]*", lib):
        assert "lastValueVisible: false" in m.group(0) or 'lastValueVisible: !y.off && oiFlag(x, x.k, "sc")' in m.group(0), m.group(0)
    #: THE TAGS ARE THE ASSET PAGE'S: no other chart is drawn with them
    assert json.loads(json.dumps(_prep()))["tags"] is True
