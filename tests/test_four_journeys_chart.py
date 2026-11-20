"""THE CHART TELLS THE FOUR THINGS APART (review of the four journeys relayed by Vincent, 2026-10-29): the planned prices
(stop, Target), the awaited threshold (Trigger), the order really placed (« Limit », on the book) and the real fills —
an immediate entry's worst price never drawn as an order resting. On the prepared entry's path scene: Testnet doubles."""
from __future__ import annotations

import json
import re
from decimal import Decimal as D

import pytest

from openinterests.research import recommendations as recs
from openinterests.research.momentum_breakout import chart
from openinterests.app import pages
from tests.prepared_entry_scene import scene
from tests.test_wiring_frontier import sdk_types  # noqa: F401 - fixture


def _held(page: str) -> dict:
    """The page's chart lines by title, as its script carries them."""
    m = re.search(r'"held":(\[.*?\])', page)
    assert m, "no held lines"
    return {l["title"]: l for l in json.loads(m.group(1))}


def _site(s):
    sc = s.tn.sc
    return pages.render_live(sc.root, pages.load_fiches(sc.root), rendered_ms=sc.t * 1000,
                             marks={"COINA": D("3.45"), "COINB": D("3.45"), "COINC": D("3.45")}, approval_dir=sc.approval)


def _page(files, coin):
    return next(v for k, v in files.items() if k.endswith(".html") and f'data-coin="{coin}"' in v and '"held":[' in v
                and ("/wait/" in k or k.startswith("wait/") or k.startswith("trade/")))


def test_a_limit_is_named_limit_and_an_immediate_bound_is_never_drawn_as_it(tmp_path, sdk_types):
    s, a, b, c = scene(tmp_path)
    s.propose()
    files = _site(s)
    pg = {k: v for k, v in files.items() if k.startswith(("trade/", "wait/")) and k.endswith("index.html")}
    by_coin = {re.search(r'data-plan="[^"]*--(COIN[A-Z])', v).group(1): v for v in pg.values() if 'data-plan="' in v}
    a_, b_, c_ = (_held(by_coin[x])["Entry"] for x in ("COINB", "COINA", "COINC"))
    assert (a_["role"], a_["name"]) == ("limit", "Limit")                       # A: a limit planned, not yet on the book
    assert (c_["role"], c_["name"]) == ("limit", "Limit")                       # C: its limit, placed at its trigger
    assert (b_["role"], b_["name"]) == ("bound", "Max buy")                     # B: its cap, tried at once — a bound
    assert _held(by_coin["COINB"])["Stop"].get("role", "plan") == "plan"
    js = chart.DRAW_JS if hasattr(chart, "DRAW_JS") else next(v for v in pg.values())
    styles = json.loads(re.search(r"var OI_ROLE_STYLE = (\{.*?\});", js).group(1).replace("plan", '"plan"')
                        .replace("bound", '"bound"').replace("limit", '"limit"').replace("placed", '"placed"'))
    #: a limit, planned or on the book, drawn as the stop and the Target — dashed, their width (Vincent's test,
    #: 2026-11-08: « la ligne d'Entry […] dans le même style que Stop et Target […] en pointillé, avec la même largeur »;
    #: before, on the book solid and thicker); a bound stays its own
    assert styles["limit"] == styles["plan"] == styles["placed"] and styles["bound"] != styles["plan"]


def test_a_limit_on_the_book_is_drawn_placed_and_the_desk_says_so(tmp_path, sdk_types):
    s, a, b, c = scene(tmp_path)
    s.propose()
    d = s.desk()
    assert d.press(a["id"], "approve")["ok"]
    assert d.press(a["id"], "confirm", quote_at=d.state(a["id"])["quote"]["id"])["ok"]
    for _ in range(2):
        s.tn.cycle()
    assert d.state(a["id"])["on_book"] is True
    page = next(v for k, v in _site(s).items() if k.startswith("trade/") and 'data-coin="COINB"' in v and '"held":[' in v)
    assert _held(page)["Entry"]["role"] == "placed"


def test_the_real_fill_is_a_mark_and_a_part_filled_keeps_its_limit_resting(tmp_path, sdk_types):
    s, a, b, c = scene(tmp_path)
    s.propose()
    d = s.desk()
    assert d.press(a["id"], "approve")["ok"]
    assert d.press(a["id"], "confirm", quote_at=d.state(a["id"])["quote"]["id"])["ok"]
    for _ in range(2):
        s.tn.cycle()
    s.tn.book.fill_part(s.proposal(a["id"])["cloid"], 100)
    s.tn.cycle()
    page = next(v for k, v in _site(s).items() if k.startswith("trade/") and 'data-coin="COINB"' in v and '"held":[' in v)
    held = _held(page)
    assert held["Limit"]["role"] == "placed" and held["Limit"]["price"] == 3.4
    fills = json.loads(re.search(r'"fills":(\[.*?\])', page).group(1))
    assert len(fills) == 1 and fills[0]["price"] == 3.4


def test_the_card_s_picture_names_a_limit_at_its_own_price(tmp_path, sdk_types):
    s, a, b, c = scene(tmp_path)
    [f] = [x for x in pages.rec_fiches(s.tn.sc.root, s.tn.sc.approval, s.tn.sc.t * 1000) if x["instrument"] == "COINB"] or \
        [recs.as_fiche(a, events=[], attempt=None, number=None, now_ms=s.tn.sc.t * 1000)]
    bars = [{"t": s.tn.sc.t * 1000 - (40 - i) * 14_400_000, "o": "3.3", "h": "3.5", "l": "3.2", "c": "3.4"} for i in range(40)]
    p = chart.card_payload(f, bars, now_ms=s.tn.sc.t * 1000)
    assert (p["limit"], p["limit_label"], p.get("limit_role")) == (3.4, "Limit", "limit")


def test_an_immediate_entry_s_worst_price_is_a_bound_named_by_its_side(tmp_path, sdk_types):
    from tests.test_parcours_common import Path_
    s = Path_(tmp_path)
    s.propose()
    page = next(v for k, v in s.site().items() if k.startswith("trade/") and 'data-coin="COINB"' in v and '"held":[' in v)
    entry = _held(page)["Entry"]
    assert (entry["role"], entry["name"]) == ("bound", "Max buy")


def _c_after_trigger(s, c, d):
    from openinterests.research import recommendations as recs
    sc = s.tn.sc
    sc.t += 120
    s.tn.book.marks["COINC"] = D("3.58")
    s.tn.main.mids["COINC"] = "3.58"
    [w] = [y for y in recs.waiting(sc.root) if y["id"] == c["id"]]
    w["events"].append({"at": "t", "kind": "triggered", "close_ms": sc.t * 1000 - 60_000})
    w["waiting"] = dict(w["waiting"], words="1H close > B", level="3.50", sealed=True, kind="b", name="B", index=1,
                        origin_ms=sc.t * 1000 - 5 * 86_400_000)
    recs.write_waiting(sc.root, w)
    for _ in range(3):
        s.tn.cycle()


def test_a_crossed_threshold_is_no_longer_awaited_and_never_doubles_its_limit(tmp_path, sdk_types):
    """Walkthrough gap (2026-10-29): after its trigger C's page still read « Trigger · B », laid over « Limit » at the
    same price. Crossed, the level is no longer awaited; at its limit's very price, no name of its own."""
    from openinterests.research import recommendations as recs
    s, a, b, c = scene(tmp_path)
    [w] = [y for y in recs.waiting(s.tn.sc.root) if y["id"] == c["id"]]
    w["waiting"] = dict(w["waiting"], words="1H close > B", level="3.50", sealed=True, kind="b", name="B", index=1,
                        origin_ms=s.tn.sc.t * 1000 - 5 * 86_400_000)
    recs.write_waiting(s.tn.sc.root, w)
    s.propose()
    d = s.desk()
    page = lambda: next(v for k, v in _site(s).items() if k.startswith("wait/fade-coinc") and k.endswith("index.html"))  # noqa: E731
    named = lambda pg: json.loads(m.group(1)) if (m := re.search(r'"named":(\[[^\]]*\])', pg)) else []  # noqa: E731
    assert [x for x in named(page()) if x.get("awaited")] == [{"price": 3.5, "title": "B", "tf_s": 3600,
                                                             "kind": "trigger", "awaited": True}]
    assert d.press(c["id"], "approve")["ok"]
    assert d.press(c["id"], "confirm", quote_at=d.state(c["id"])["quote"]["id"])["ok"]
    _c_after_trigger(s, c, d)
    assert [x for x in named(page()) if x["kind"] == "trigger"] == []                # its Limit at 3.50 says it


def test_a_fill_and_its_rest_at_one_price_show_one_price_label_and_the_fill_is_named_beside_its_line(tmp_path, sdk_types):
    """Walkthrough gap (2026-10-29): « 3.4000 » twice on the axis, « Filled » written over the candle."""
    s, a, b, c = scene(tmp_path)
    s.propose()
    d = s.desk()
    assert d.press(a["id"], "approve")["ok"]
    assert d.press(a["id"], "confirm", quote_at=d.state(a["id"])["quote"]["id"])["ok"]
    for _ in range(2):
        s.tn.cycle()
    s.tn.book.fill_part(s.proposal(a["id"])["cloid"], 100)
    s.tn.cycle()
    page = next(v for k, v in _site(s).items() if k.startswith("trade/") and 'data-coin="COINB"' in v and '"held":[' in v)
    held = _held(page)
    assert held["Entry"]["name"] == "Filled" and held["Limit"]["axis"] is False
    js = next(v for v in _site(s).values() if "function oiFillMarks" in v)
    fill = re.search(r"function oiFillMarks.*?\n\}", js, re.S).group(0)
    assert 'text: ""' in fill and "Filled" not in fill.split("return")[-1]


def _fill_marks(fills, bars, tfs=14400):
    """`oiFillMarks` itself, run in a real browser on `bars` (seconds)."""
    playwright = pytest.importorskip("playwright.sync_api")
    with playwright.sync_playwright() as pw:
        b = pw.chromium.launch()
        pg = b.new_page()
        pg.set_content("<html><body></body></html>")
        pg.add_script_tag(content=chart.DRAW_JS)
        got = pg.evaluate("([f, b, t]) => oiFillMarks(f, b, t)", [fills, bars, tfs])
        b.close()
    return got


def test_a_fill_whose_candle_is_not_drawn_is_never_marked_on_an_earlier_one():
    """Vincent's review (2026-10-29): a fill at 04:02, the last candle 00:00–04:00 — its mark fell on 00:00. No mark at
    any candle now; its price stays on its line (« Filled »)."""
    day = 1_790_000_000 // 86_400 * 86_400
    bars = [{"time": day - 14_400 * (5 - i), "open": 1, "high": 1, "low": 1, "close": 1} for i in range(6)]   # … 00:00
    assert bars[-1]["time"] == day
    assert _fill_marks([{"time": day + 4 * 3600 + 120, "price": 3.4}], bars) == []


def test_a_fill_on_a_drawn_candle_is_marked_on_that_candle_at_its_price():
    day = 1_790_000_000 // 86_400 * 86_400
    bars = [{"time": day - 14_400 * (5 - i), "open": 1, "high": 1, "low": 1, "close": 1} for i in range(6)]
    [m] = _fill_marks([{"time": day - 14_400 + 120, "price": 3.4}], bars)
    assert (m["time"], m["price"], m["position"]) == (day - 14_400, 3.4, "atPriceMiddle")
