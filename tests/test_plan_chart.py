"""Plan chart (reader ask 2026-08-02): deterministic HTML, screenshot seam,
Telegram wiring. The real-browser screenshot test runs only where a headless
Chromium exists (the dev container has one; it is skipped elsewhere)."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from openinterests.read import load_read
from openinterests.renderers.plan_chart import (
    plan_chart_html, plan_caption, screenshot_html, _find_chromium)

FIX = Path(__file__).resolve().parent / "fixtures"
REPO = Path(__file__).resolve().parent.parent


def _fixture_read():
    return load_read(REPO / "exemplars" / "BTC-swing-2026-07-16-1228Z.read.json")


def _fixture_state_with_candles():
    state = json.loads((FIX / "2026-07-16-1228Z-state.json").read_text(encoding="utf-8"))
    t0 = 1752350400
    state.setdefault("series", {})["candles_4h"] = [
        {"t": t0 + i * 14400, "o": 64000 + i, "h": 64400 + i,
         "l": 63800 + i, "c": 64200 + i, "v": 1.0} for i in range(20)]
    return state


def _chart_data(html: str) -> dict:
    import json as _json
    body = html.split("const D = ", 1)[1].split(";\n", 1)[0]
    return _json.loads(body)


def test_the_plan_is_drawn_as_tradingview_positions():
    """Vincent 2026-08-07: "un trade est affiché avec l'outil long ou
    short de TradingView." That tool is ONE object — an entry, a green
    box to the target, a red box to the stop, and the ratio — not three
    lines and three labels. Five rounds of reviewers could not tell a
    short's target from a short's stop, because colour and dash pattern
    were being asked to carry a distinction the standard carries with an
    AREA."""
    d = _chart_data(plan_chart_html(_fixture_state_with_candles(),
                                    _fixture_read()))
    by_side = {p["side"]: p for p in d["positions"]}
    assert set(by_side) == {"LONG", "SHORT"}
    lg, sh = by_side["LONG"], by_side["SHORT"]
    assert (lg["entry"], lg["target"], lg["stop"]) == (65450.0, 66000.0, 64100.0)
    assert (sh["entry"], sh["target"], sh["stop"]) == (63700.0, 60300.0, 64100.0)
    assert lg["entry_txt"] == "LONG 65,450" and sh["entry_txt"] == "SHORT 63,700"
    assert lg["target_txt"] == "66,000" and lg["stop_txt"] == "64,100"
    # The loose TP/SL price lines are gone: the boxes carry those roles,
    # by AREA, which is the whole point of the standard.
    assert not [l for l in d["lines"]
                if l["title"].startswith(("\u25ce TP", "\u2715 SL"))], d["lines"]


def test_the_chart_ratio_is_net_and_agrees_with_the_caption():
    """One trade, one ratio, across three surfaces. The chart used to
    print the geometric ratio while the Decision Box and the caption
    printed it net of friction."""
    read = _fixture_read()
    d = _chart_data(plan_chart_html(_fixture_state_with_candles(), read))
    cap = plan_caption(read)
    for p in d["positions"]:
        if not p["rr"]:
            continue
        assert f"net {p['rr'][:-1]}" in cap, (p["rr"], cap)


def test_html_carries_the_full_plan_geometry():
    html = plan_chart_html(_fixture_state_with_candles(), _fixture_read())
    assert html is not None
    assert "No-trade zone 63,700–65,450" in html   # named in the header
    # PLAN SPACE: the position tool is drawn to the RIGHT of price, where a
    # trader expects a trade not yet taken — which also gives the plan its
    # own real estate instead of competing with the candles.
    assert "const PLAN = 0.32" in html
    assert "setVisibleLogicalRange" in html
    # BTC axis precision: whole dollars.
    assert '"precision": 0' in html and '"minmove": 1' in html
    assert "daily candle close" in html  # swing cadence -> daily rule
    assert "LightweightCharts" in html   # vendored TradingView lib inlined


def test_html_none_without_candles_or_plan():
    read = _fixture_read()
    state = json.loads((FIX / "2026-07-16-1228Z-state.json").read_text(encoding="utf-8"))
    assert plan_chart_html(state, read) is None  # fixture has no candles
    read2 = _fixture_read()
    for lv in read2.levels:
        lv.first_target = None
    assert plan_chart_html(_fixture_state_with_candles(), read2) is None


def test_caption_breathes_and_agrees_with_the_brief():
    """Reader 2026-08-06: the caption was one run-on line of eleven values.
    One block per branch now, in the brief's words, with the NET ratio and
    the same observation-only verdict the Decision Box gives."""
    cap = plan_caption(_fixture_read())
    lines = cap.splitlines()
    assert lines[0] == "No-trade zone 63,700–65,450"
    assert "▲ Long > 65,450" in lines
    assert any("target 66,000 · stop 64,100" in l for l in lines)
    assert "▼ Short < 63,700" in lines
    assert any("target 60,300 · stop 64,100" in l for l in lines)
    # net of friction, and the untradable branch says so
    assert "net" in cap and "observation only" in cap
    assert "R:R" not in cap and "TP " not in cap  # brief vocabulary, not codes
    assert max(len(l) for l in lines) <= 60      # phone-width blocks


def _busy_state():
    """A chart with something to collide: 90 bars of real range, plus the
    weekly value area and an AVWAP near the plan levels. The flat fixture
    series never put four structure labels in the same band, which is why
    every collision reached the reader instead of a test."""
    import math
    state = json.loads((FIX / "2026-07-16-1228Z-state.json").read_text(encoding="utf-8"))
    t0, px, rows = 1752350400, 64800.0, []
    for i in range(90):
        px += math.sin(i / 6.0) * 380 + math.cos(i / 2.3) * 120 - 8
        o, c = px, px + math.sin(i) * 90
        rows.append({"t": t0 + i * 14400, "o": o, "c": c,
                     "h": max(o, c) + 130, "l": min(o, c) - 130, "v": 1.0})
    state.setdefault("series", {})["candles_4h"] = rows
    state["structure"]["spot_usd"] = rows[-1]["c"]
    state["structure"]["vp_week"] = {"val": 63300.0, "vah": 64900.0,
                                     "poc": 64100.0}
    state["structure"]["avwap_low_usd"] = 64150.0
    state["structure"]["avwap_high_usd"] = 65100.0
    return state


@pytest.mark.skipif(_find_chromium() is None, reason="no headless chromium")
def test_no_two_chart_labels_overlap(tmp_path):
    """The reader's standing complaint, finally under test: labels piled on
    each other. Three independent placement systems each de-collided only
    against their own kind, so "spot", "AVWAP", "weekly value area" and
    "no-trade zone" landed on the same pixels — and every existing test
    passed, because they all assert TEXT. This one measures the PIXELS."""
    pytest.importorskip("playwright")
    from playwright.sync_api import sync_playwright
    # BOTH variants, and the agent one with two entries a few dollars
    # apart: that is where a pill too wide for its cell lands on its
    # neighbour, and the brief fixture cannot produce it.
    for html in (plan_chart_html(_busy_state(), _fixture_read()),
                 plan_chart_html(
                     _busy_state(), _fixture_read(), variant="agent",
                     filled=[{"direction": "long", "entry": 64200.0,
                              "target": 65000.0, "stop": 63800.0},
                             {"direction": "short", "entry": 64205.0,
                              "target": 63000.0, "stop": 64600.0,
                              "waiting": True}])):
        _assert_no_two_labels_overlap(html)


def _assert_no_two_labels_overlap(html):
    """BOTH sources, one plane. The market context is DOM and the plan is
    a canvas primitive since 2026-08-08 — a reader sees one picture, so
    the overlap check has to see one picture too. The plan's boxes are its
    TRUE painted extents (measured text), which is stricter than the cells
    the divs used to occupy."""
    boxes, plot, _ = _label_boxes(html)
    assert len(boxes) >= 4, boxes          # the labels must exist at all
    plan = _plan(html)
    for i, a in enumerate(boxes):
        assert a["y"] >= -1 and a["y"] + a["h"] <= plan["h"] + 1, a
        for b in boxes[i + 1:]:
            overlap = (a["x"] < b["x"] + b["w"] and b["x"] < a["x"] + a["w"]
                       and a["y"] < b["y"] + b["h"] and b["y"] < a["y"] + a["h"])
            assert not overlap, (a["t"], b["t"])


@pytest.mark.skipif(_find_chromium() is None, reason="no headless chromium")
def test_screenshot_produces_a_png(tmp_path):
    pytest.importorskip("playwright")
    html = plan_chart_html(_fixture_state_with_candles(), _fixture_read())
    out = tmp_path / "plan.png"
    assert screenshot_html(html, out) is True
    assert out.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"


def test_chart_wiring_sends_photo_with_caption(tmp_path, monkeypatch):
    """daily_brief._send_plan_chart: renders, screenshots (seamed), sends —
    and swallows every failure."""
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "db_chart", REPO / "scripts" / "daily_brief.py")
    db = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(db)
    import openinterests.renderers.plan_chart as pc

    def fake_shot(html, png_path, **kw):
        Path(png_path).write_bytes(b"\x89PNG fake")
        return True

    monkeypatch.setattr(pc, "screenshot_html", fake_shot)
    sent = []
    db._send_plan_chart(_fixture_state_with_candles(), _fixture_read(),
                        "tok", "42", lambda t, c, p, caption: sent.append(
                            (c, str(p), caption)) or {"ok": True},
                        tmp_path / "2026-08-02-BTC.md")
    assert len(sent) == 1
    chat, png, caption = sent[0]
    assert chat == "42" and png.endswith("2026-08-02-BTC.png")
    assert caption.startswith("No-trade zone")
    # A crashing sender never raises out.
    def boom(t, c, p, caption):
        raise RuntimeError("down")
    db._send_plan_chart(_fixture_state_with_candles(), _fixture_read(),
                        "tok", "42", boom, tmp_path / "x.md")
    # send_photo=None -> silently skipped.
    db._send_plan_chart(_fixture_state_with_candles(), _fixture_read(),
                        "tok", "42", None, tmp_path / "y.md")




# --- Per-product: the charts do not answer the same question -------------
def test_the_brief_chart_carries_market_structure_and_the_plan():
    """Vincent 2026-08-07: "les charts n'ont pas les mêmes objectifs en
    fonction du produit." The READER's question is *where are we and what
    would make me act* — so the candles, the volume profile, the anchored
    VWAP, and the two conditional branches as positions. No book."""
    state = _fixture_state_with_candles()
    state["structure"]["avwap_low_usd"] = 64050.0
    d = _chart_data(plan_chart_html(
        state, _fixture_read(),
        filled=[{"direction": "long", "entry": 64200.0,
                 "target": 65000.0, "stop": 63800.0}], variant="brief"))
    assert d["vp"] and d["vp"]["poc_txt"].startswith("POC")
    assert any(l["title"].startswith("AVWAP") for l in d["lines"])
    # the book belongs to the other product
    assert [p["side"] for p in d["positions"]] == ["LONG", "SHORT"]
    assert not any("IN " in p["entry_txt"] for p in d["positions"])


def test_the_agent_chart_carries_the_book_and_no_market_structure():
    """The AGENT's question is *what am I carrying*. The weekly value area
    is the reader's furniture, not the portfolio's."""
    state = _fixture_state_with_candles()
    state["structure"]["avwap_low_usd"] = 64050.0
    d = _chart_data(plan_chart_html(
        state, _fixture_read(), variant="agent",
        filled=[{"direction": "long", "entry": 64200.0,
                 "target": 65000.0, "stop": 63800.0},
                {"direction": "short", "entry": 63000.0, "target": 62000.0,
                 "stop": 63400.0, "waiting": True}]))
    assert d["vp"] is None and d["lines"] == []
    # THE STATE, AND ONLY THE STATE (Vincent, 2026-08-08, arbitrating a
    # finding on its fourth recurrence). The side has two carriers already
    # — the pill's colour and the AREA the standard is built on; the state
    # has this word and nothing else, so the word is the state's.
    # STATE AND SIDE, both words (Vincent, 2026-08-08 soir, reversing his
    # morning state-only call once one-chart-per-card removed the width
    # constraint that forced the choice).
    assert [p["entry_txt"] for p in d["positions"]] == [
        "IN LONG 64,200", "WAITING SHORT 63,000"]
    # a pending order is drawn as pending, not as a position held
    assert [p["pending"] for p in d["positions"]] == [False, True]
    assert d["zone"] is None          # the no-trade zone is a brief fact


def test_the_volume_profile_is_rendered_the_standard_way():
    """Vincent 2026-08-07: "le volume profile affiche le POC et VAH et
    VAL … chaque indicateur a un rendu standard sur TradingView." We had
    the three numbers in state and were drawing a nameless grey band with
    a caption. A profile is ONE indicator: value area + POC, named with
    the abbreviations a trader reads, in one colour."""
    from openinterests.renderers.plan_chart import VP_COLOR
    state = _fixture_state_with_candles()
    state["structure"]["vp_week"] = {"val": 63300.0, "vah": 64900.0,
                                     "poc": 64100.0}
    html = plan_chart_html(state, _fixture_read())
    d = _chart_data(html)
    assert d["vp"]["poc_txt"] == "POC 64,100"
    assert d["vp"]["vah_txt"] == "VAH 64,900"
    assert d["vp"]["val_txt"] == "VAL 63,300"
    assert d["vpColor"] == VP_COLOR


def test_a_state_without_a_profile_draws_none():
    state = _fixture_state_with_candles()
    state["structure"].pop("vp_week", None)
    assert _chart_data(plan_chart_html(state, _fixture_read()))["vp"] is None


@pytest.mark.skipif(_find_chromium() is None, reason="no headless chromium")
def test_every_position_shows_profit_above_and_risk_below_its_entry(tmp_path):
    """The area IS the semantics: a box on the profit side of the entry is
    profit, whichever way the trade points. Measured, because that is the
    claim — a long's green box is above its entry, a short's below."""
    pytest.importorskip("playwright")
    L = _plan(plan_chart_html(_busy_state(), _fixture_read()))
    assert len(L["coords"]) == 2
    for i, g in enumerate(L["coords"]):
        up = g["side"] == "LONG"
        # y grows downward: a long's profit is a SMALLER y than its entry
        assert (g["targetY"] < g["entryY"]) is up, g
        assert (g["stopY"] > g["entryY"]) is up, g
        mine = [b for b in L["boxes"] if b["pos"] == i]
        assert len(mine) == 2, mine          # two boxes per position
        green, red = mine
        assert green["rgb"] == "67,197,138" and red["rgb"] == "224,122,119"
        assert (green["y1"] < green["y0"]) is up, green
        assert (red["y1"] > red["y0"]) is up, red


def _plan(html: str) -> dict:
    """The layout the plan primitive paints from: boxes, entry lines,
    labels. The plan moved onto the library's canvas (`attachPrimitive`)
    on 2026-08-08, so there is no DOM left to measure — it publishes the
    object the renderer consumes, which is a stricter thing to hold than
    a DOM result that may or may not agree with the rule that produced
    it (a guard comparing tops against centres shipped green that same
    morning)."""
    from playwright.sync_api import sync_playwright
    assert html is not None
    exe = _find_chromium()
    with sync_playwright() as p:
        kwargs = {"args": ["--no-sandbox", "--disable-gpu"]}
        if exe:
            kwargs["executable_path"] = exe
        browser = p.chromium.launch(**kwargs)
        page = browser.new_page(viewport={"width": 1080, "height": 720})
        page.set_content(html, wait_until="load")
        page.wait_for_timeout(400)
        # Each label resolves ITS OWN price to a coordinate. Comparing a
        # label against any coordinate of any position accepts one
        # anchored on the wrong branch's row, which is the defect.
        layout = page.evaluate(
            "(() => {const L = window.__plan; if (!L) return null;"
            " return Object.assign({}, L, {labels: L.labels.map("
            "   l => Object.assign({}, l, {priceY: l.price === null"
            "     || l.price === undefined ? null"
            "     : s.priceToCoordinate(l.price)}))}); })()")
        coords = page.evaluate(
            "D.positions.map(p => ({side: p.side, rr: p.rr,"
            " entryY: s.priceToCoordinate(p.entry),"
            " targetY: s.priceToCoordinate(p.target),"
            " stopY: s.priceToCoordinate(p.stop)}))")
        browser.close()
    assert layout, "the plan primitive never painted"
    layout["coords"] = coords
    return layout


def _label_boxes(html: str):
    """Every rendered label, measured in a real browser: its text, its box,
    and the y its LINE actually sits at."""
    from playwright.sync_api import sync_playwright
    exe = _find_chromium()
    with sync_playwright() as p:
        kwargs = {"args": ["--no-sandbox", "--disable-gpu"]}
        if exe:
            kwargs["executable_path"] = exe
        browser = p.chromium.launch(**kwargs)
        page = browser.new_page(viewport={"width": 1080, "height": 720})
        page.set_content(html, wait_until="load")
        page.wait_for_timeout(500)
        # TWO SOURCES, ONE SHAPE. The market context is DOM (its placement
        # is a collision policy over a handful of labels); the PLAN is a
        # series primitive on the canvas since 2026-08-08, so it has no
        # DOM to measure — it publishes the layout the renderer paints
        # from, which is a stricter thing to test than a DOM result that
        # may or may not agree with the rule that produced it.
        out = page.evaluate(
            "(() => { const p = document.getElementById('lwc')"
            "   .getBoundingClientRect();"
            " const dom = Array.from(document.querySelectorAll('.lbl'))"
            "  .map(e => {"
            "  const r = e.getBoundingClientRect();"
            "  return {t: e.textContent, x: r.x - p.x, y: r.y - p.y,"
            "          w: r.width, h: r.height, right: r.right - p.x,"
            "          lines: (e.dataset.price || '').split(',')"
            "            .filter(Boolean)"
            "            .map(v => s.priceToCoordinate(Number(v))),"
            "          plan: false}; });"
            " const plan = (window.__plan ? window.__plan.labels : [])"
            "  .map(l => ({t: l.text + (l.pnl ? '  \\u00b7 ' + l.pnl : ''),"
            "              x: l.x, y: l.y, w: l.w, h: l.h, right: l.x + l.w,"
            "              lines: l.price === null || l.price === undefined"
            "                ? [] : [s.priceToCoordinate(l.price)],"
            "              plan: true}));"
            " return dom.concat(plan); })()")
        plot = page.evaluate("chart.timeScale().width()")
        # The row the library's own price marker owns — its dashed line
        # across the plot, and its badge just past `plot` on the scale.
        tag_y = page.evaluate(
            "s.priceToCoordinate(D.rows[D.rows.length - 1].close)")
        browser.close()
    return out, plot, tag_y


@pytest.mark.skipif(_find_chromium() is None, reason="no headless chromium")
def test_no_label_runs_over_the_price_scale(tmp_path):
    """`right:6px` positions against the WIDGET, which includes the price
    scale — that is how "les étiquettes de droite masquent l'échelle de
    prix" appeared the day the placement was rewritten. BOTH variants: the
    agent's book puts a wide pill in the rightmost cell, and that is the
    one the brief fixture never produced."""
    pytest.importorskip("playwright")
    book = [{"direction": "long", "entry": 64200.0, "target": 65000.0,
             "stop": 63800.0},
            {"direction": "short", "entry": 63000.0, "target": 62000.0,
             "stop": 63400.0, "waiting": True}]
    for html in (plan_chart_html(_busy_state(), _fixture_read()),
                 plan_chart_html(_busy_state(), _fixture_read(),
                                 variant="agent", filled=book)):
        boxes, plot, _ = _label_boxes(html)
        assert boxes
        for b in boxes:
            assert b["right"] <= plot + 1, (b, plot)


@pytest.mark.skipif(_find_chromium() is None, reason="no headless chromium")
def test_context_reads_down_one_column_on_the_left(tmp_path):
    """"Étiquettes réparties sans cohérence, lecture en zigzag." The rule
    is visible now instead of inferred: the left holds the market (the
    profile, the VWAP), the right holds the plan (the position boxes, in
    their own space). Two regions the eye can see, not two columns of the
    same kind of thing."""
    pytest.importorskip("playwright")
    boxes, _, _ = _label_boxes(plan_chart_html(_busy_state(), _fixture_read()))
    ctx = [b for b in boxes if not b["plan"]]
    assert len(ctx) >= 2, boxes
    assert {round(b["x"]) for b in ctx} == {6}


@pytest.mark.skipif(_find_chromium() is None, reason="no headless chromium")
def test_no_context_label_is_printed_away_from_its_own_line(tmp_path):
    """The round-3 review found "SL short 63,700" printed against the
    63,300 line. Not cosmetic: a reader who trusts the picture puts the
    stop at the wrong price. It came from resolving collisions by pushing
    a label down until it found room. Nothing moves — a label that cannot
    have its row yields, and takes its line with it."""
    pytest.importorskip("playwright")
    boxes, _, _ = _label_boxes(plan_chart_html(_busy_state(), _fixture_read()))
    anchored = [b for b in boxes if b["lines"] and not b["plan"]]
    assert anchored
    for b in anchored:
        for y in b["lines"]:
            assert y is not None and abs((b["y"] + b["h"] / 2) - y) <= 22, b


@pytest.mark.skipif(_find_chromium() is None, reason="no headless chromium")
def test_no_plan_label_is_printed_away_from_the_price_it_names(tmp_path):
    """The same rule as the context one, on the plan side, where it
    decides more: the number a reader puts their stop at. Measured
    against the label's OWN price — comparing it to any coordinate of any
    position accepts a label anchored on the wrong branch's row, which is
    the defect itself (found by `/code-review`).

    Two documented exceptions, both named in the layout rather than
    inferred: a label pushed just clear of the entry pill (never past
    26px), and one named at the FRAME EDGE because its box runs off the
    pane, which carries an arrow saying so."""
    pytest.importorskip("playwright")
    L = _plan(plan_chart_html(_busy_state(), _fixture_read()))
    named = [l for l in L["labels"]
             if l["priceY"] is not None and not l["atEdge"]]
    assert len(named) >= 4, named
    for l in named:
        assert abs(l["cy"] - l["priceY"]) <= 26, (l["text"], l["cy"],
                                                  l["priceY"])


@pytest.mark.skipif(_find_chromium() is None, reason="no headless chromium")
def test_structure_appears_named_or_not_at_all(tmp_path):
    """A context label that yields its row takes its LINE with it. An
    unnamed dotted line is not context, it is clutter: "le label AVWAP
    flotte sans ligne évidente" cuts both ways.

    IT NO LONGER YIELDS TO THE PRICE TAG — that clause is SUPERSEDED
    (2026-08-08). It was written when labels were right-aligned against
    the scale, where the badge really did sit beside them; they have lived
    at left:6 since 2026-08-07, and the rule went on deleting the
    value-area edge at the one moment it decides anything (V-87, three
    rounds). The yield tested here is the one that still exists: a context
    label losing its row to a HIGHER-RANKED context label."""
    pytest.importorskip("playwright")
    from playwright.sync_api import sync_playwright
    state = _busy_state()
    # Park the AVWAP on the POC, which outranks it: the label must yield
    # and the line must go with it.
    state["structure"]["avwap_low_usd"] = state["structure"]["vp_week"]["poc"]
    state["structure"]["avwap_high_usd"] = state["structure"]["vp_week"]["poc"]
    html = plan_chart_html(state, _fixture_read())
    assert '"title": "AVWAP' in html            # it was offered
    exe = _find_chromium()
    with sync_playwright() as p:
        kwargs = {"args": ["--no-sandbox", "--disable-gpu"]}
        if exe:
            kwargs["executable_path"] = exe
        browser = p.chromium.launch(**kwargs)
        page = browser.new_page(viewport={"width": 1080, "height": 720})
        page.set_content(html, wait_until="load")
        page.wait_for_timeout(500)
        labels = page.evaluate(
            "Array.from(document.querySelectorAll('.lbl'))"
            "  .map(e => e.textContent)")
        still_drawn = page.evaluate("drawn.size")
        offered = page.evaluate("near.length")
        browser.close()
    assert not any(l.startswith("AVWAP") for l in labels), labels
    assert still_drawn == offered - 1          # its line went with it


def test_the_footer_is_not_the_smallest_text_on_the_chart():
    """It carries the candle rule — the one line that decides whether a
    wick counts — and it was the smallest thing on a phone screen."""
    import re as _re
    html = plan_chart_html(_busy_state(), _fixture_read())
    foot = int(_re.search(r"footer\{[^}]*font-size:(\d+)px", html).group(1))
    axis = int(_re.search(r"fontSize: (\d+)", html).group(1))
    assert foot >= axis, (foot, axis)


def test_no_line_paints_a_chip_on_the_price_scale():
    """The library draws a chip's title ON the price scale, over the
    scale's own numbers — reported at every vision review since
    2026-08-05 and unfixable from my side, since both are painted on its
    canvas. Chips off: the axis shows prices, my queue shows meanings."""
    html = plan_chart_html(_busy_state(), _fixture_read())
    assert "axisLabelVisible: false" in html
    assert "axisLabelVisible: !!" not in html


@pytest.mark.skipif(_find_chromium() is None, reason="no headless chromium")
def test_the_poc_outranks_the_rest_of_the_context_for_a_row(tmp_path):
    """When two context labels want the same row one of them yields — and
    the first time, an AVWAP fifty dollars away pushed out the POC. A
    volume profile's headline level does not yield to a moving average."""
    pytest.importorskip("playwright")
    state = _busy_state()
    poc = state["structure"]["vp_week"]["poc"]
    state["structure"]["avwap_low_usd"] = poc + 20      # same pixel row
    state["structure"]["avwap_high_usd"] = poc + 20
    boxes, _, _ = _label_boxes(plan_chart_html(state, _fixture_read()))
    texts = [b["t"] for b in boxes]
    assert any(t.startswith("POC") for t in texts), texts
    assert not any(t.startswith("AVWAP") for t in texts), texts


@pytest.mark.skipif(_find_chromium() is None, reason="no headless chromium")
def test_the_value_area_edge_is_named_when_price_sits_on_it(tmp_path):
    """V-87 — "VAH non étiqueté alors que le standard est POC+VAH+VAL",
    three rounds, two voices independently on the last one. The cause was a
    rule written when labels were right-aligned against the price scale,
    where the library's badge really did sit beside them: a context label
    sharing the badge's ROW yielded and took its line with it. Labels have
    lived at left:6 since 2026-08-07 and the badge lives past the plot, so
    the collision it guarded against cannot happen — while the rule went on
    deleting the value-area edge at the one moment it decides anything,
    which is when price reaches it."""
    pytest.importorskip("playwright")
    state = _busy_state()
    spot = state["structure"]["spot_usd"]
    state["structure"]["vp_week"] = {"val": spot - 4000.0, "vah": round(spot),
                                     "poc": spot - 1500.0}
    boxes, _, tag_y = _label_boxes(plan_chart_html(state, _fixture_read()))
    texts = [b["t"] for b in boxes]
    assert any(t.startswith("VAH") for t in texts), texts
    # …and it is genuinely on the marker's row, or the test proves nothing
    vah = [b for b in boxes if b["t"].startswith("VAH")][0]
    assert abs((vah["y"] + vah["h"] / 2) - tag_y) < 22, (vah, tag_y)


def _assert_the_badge_row_keeps_its_gutter(state, book, must_occur=True):
    boxes, plot, tag_y = _label_boxes(plan_chart_html(
        state, _fixture_read(), variant="agent", filled=book))
    on_row = [b for b in boxes if abs((b["y"] + b["h"] / 2) - tag_y) < 22]
    if must_occur:
        assert on_row, [(b["t"], b["y"]) for b in boxes]
    for b in on_row:
        assert b["right"] <= plot - 24, (b["t"], b["right"], plot)
    return on_row


@pytest.mark.skipif(_find_chromium() is None, reason="no headless chromium")
def test_no_plan_label_crowds_the_price_badge_on_its_own_row(tmp_path):
    """The most repeated shape of round 15 — five occurrences in one round,
    filed by every voice since 2026-08-05: `LONG 64,900` against the badge
    `64947`, `stop 1,917.5` against `1,915.5`, the `IN` pill against the
    marker. Two different prices read as one row because the plan label
    ends flush against the scale, where the library prints its own.

    A label may never leave its line — that rule is what keeps a stop at
    the stop — so the free axis is the horizontal one (Vincent's
    arbitration, 2026-08-08): anything sharing the marker's row keeps a
    clear gutter before the scale."""
    pytest.importorskip("playwright")
    state = _busy_state()
    spot = state["structure"]["spot_usd"]
    # The rightmost cell touches the scale AND its entry is the live price,
    # which is the case the reviewers photographed.
    book = [{"direction": "short", "entry": 66000.0, "target": 64000.0,
             "stop": 66600.0, "waiting": True},
            {"direction": "long", "entry": round(spot) - 20,
             "target": round(spot) + 2400, "stop": round(spot) - 900}]
    # A CROWDED BOOK, where the cells are narrow enough that a label
    # cannot fit inside the gutter at all: it must MOVE, not re-widen —
    # the `Math.max(30, …)` floor put it straight back over the scale
    # (found by `/code-review`). And a STOP sitting a few pixels off the
    # badge's row, which is the half-label-height window the guard used
    # to miss because it compared a top against a centre.
    crowded = [{"direction": "long", "entry": round(spot) - 500 * k,
                "target": round(spot) + 900 - 500 * k,
                "stop": round(spot) - 1500 - 500 * k, "waiting": k > 0}
               for k in range(7)]
    tight = [{"direction": "long", "entry": round(spot) - 1400,
              "target": round(spot) + 900, "stop": round(spot) - 40}]
    for b in (book, crowded, tight):
        _assert_the_badge_row_keeps_its_gutter(state, b, must_occur=b is book)
    boxes, plot, tag_y = _label_boxes(plan_chart_html(
        state, _fixture_read(), variant="agent", filled=book))
    # EVERY position drew its pill. A JS exception halfway through the
    # loop leaves a chart with one card missing and every other test in
    # this file green — which is exactly what a stale `lw` reference did
    # while this batch was being written.
    assert len([b for b in boxes if b["t"].startswith(("IN ", "WAITING"))]) \
        == len(book), [b["t"] for b in boxes]
    on_row = [b for b in boxes if abs((b["y"] + b["h"] / 2) - tag_y) < 22]
    assert on_row, [(b["t"], b["y"]) for b in boxes]   # the case must occur
    for b in on_row:
        assert b["right"] <= plot - 24, (b["t"], b["right"], plot)


@pytest.mark.skipif(_find_chromium() is None, reason="no headless chromium")
def test_a_waiting_order_draws_a_line_or_draws_nothing(tmp_path):
    """"Tiret gris orphelin après chaque pastille" / "points parasites « . »
    isolés après les deux pastilles WAITING" — two voices, one round, both
    charts. A pending order's dashed line started where the plan space
    starts and so did its pill, which is opaque and ~100px wide: what
    survived to its right was one or two dashes of a 9px pattern, reading
    as a stray mark rather than a line.

    A WAITING ORDER HAS NO ENTRY LINE. Nothing is lost: its entry is the
    edge its two boxes share, drawn across the whole cell by the boxes
    themselves, and the pill sits on it."""
    pytest.importorskip("playwright")
    state = _busy_state()
    book = [{"direction": "long", "entry": 64200.0, "target": 65000.0,
             "stop": 63800.0},
            {"direction": "short", "entry": 63300.0, "target": 61000.0,
             "stop": 63900.0, "waiting": True},
            {"direction": "long", "entry": 62500.0, "target": 64000.0,
             "stop": 62000.0, "waiting": True}]
    L = _plan(plan_chart_html(state, _fixture_read(), variant="agent",
                              filled=book))
    # one line, for the one position that IS open
    assert [ln["pos"] for ln in L["lines"]] == [0], L["lines"]
    # and every waiting order still has its entry drawn, twice over: the
    # shared edge of its two boxes, and the pill sitting on it.
    for i in (1, 2):
        mine = [b for b in L["boxes"] if b["pos"] == i]
        assert len(mine) == 2 and mine[0]["y0"] == mine[1]["y0"], mine
        pill = [l for l in L["labels"] if l.get("pill")][i]
        assert abs(pill["cy"] - mine[0]["y0"]) < 1, (pill, mine[0])


@pytest.mark.skipif(_find_chromium() is None, reason="no headless chromium")
def test_a_box_fill_carries_its_colour_and_not_only_its_border(tmp_path):
    """"Remplissage des boîtes rouges quasi invisible sur fond sombre
    mobile, seul le contour dashed les délimite" — three voices, round 15,
    on both products. The AREA is the semantics of this standard: a fill
    nobody can see on an OLED phone is the whole object failing, and the
    borders are then carrying a distinction they were never meant to
    carry alone.

    Bounded on BOTH sides, because the opposite failure is on file too:
    V-31, where 0.195 swallowed the library's live-price line."""
    pytest.importorskip("playwright")
    book = [{"direction": "long", "entry": 64200.0, "target": 65000.0,
             "stop": 63800.0},
            {"direction": "short", "entry": 63300.0, "target": 61000.0,
             "stop": 63900.0, "waiting": True}]
    L = _plan(plan_chart_html(_busy_state(), _fixture_read(),
                              variant="agent", filled=book))
    assert len(L["boxes"]) == 4, L["boxes"]
    for b in L["boxes"]:
        # V-31's 0.195 ceiling is SUPERSEDED (round 19): "le risque est
        # quasi invisible, seule la bordure porte l'aire" was filed at
        # four rounds by every voice, and the AREA is the semantics of
        # this standard. Still bounded on both sides — a fill heavy
        # enough to swallow the candles behind it fails the other way.
        assert 0.16 <= b["alpha"] <= 0.27, b
    # the waiting order's fills are the ones the round named, and they
    # are no longer the faintest thing on the picture by half
    wait = [b["alpha"] for b in L["boxes"] if b["pending"]]
    assert min(wait) >= 0.17, wait


@pytest.mark.skipif(_find_chromium() is None, reason="no headless chromium")
def test_the_value_area_survives_until_both_its_edges_yield(tmp_path):
    """VAH and VAL name ONE region. Attaching it to each label deleted the
    whole shading the moment either one lost its row, leaving the other
    naming nothing."""
    pytest.importorskip("playwright")
    from playwright.sync_api import sync_playwright
    state = _busy_state()
    vp = state["structure"]["vp_week"]
    vp["poc"] = vp["vah"]                    # POC wins the VAH row
    html = plan_chart_html(state, _fixture_read())
    exe = _find_chromium()
    with sync_playwright() as p:
        kwargs = {"args": ["--no-sandbox", "--disable-gpu"]}
        if exe:
            kwargs["executable_path"] = exe
        browser = p.chromium.launch(**kwargs)
        page = browser.new_page(viewport={"width": 1080, "height": 720})
        page.set_content(html, wait_until="load")
        page.wait_for_timeout(500)
        texts = page.evaluate(
            "Array.from(document.querySelectorAll('.lbl')).map(e => e.textContent)")
        shaded = page.evaluate(
            "Array.from(document.querySelectorAll('#lwc > div'))"
            "  .filter(e => e.style.background.includes('111, 143, 191'))"
            "  .length")
        browser.close()
    assert any(t.startswith("VAL") for t in texts), texts
    assert shaded >= 1, "the value area vanished with one of its edges"


def test_a_branch_under_the_minimum_is_flagged_on_the_picture_too():
    """The image is the reader's entry point and was the ONE surface with
    no observation-only flag: a full green profit box for a branch the
    Decision Box and the caption both call untradable."""
    d = _chart_data(plan_chart_html(_fixture_state_with_candles(),
                                    _fixture_read()))
    weak = {p["side"]: p["weak"] for p in d["positions"]}
    assert weak == {"LONG": True, "SHORT": False}, d["positions"]
    cap = plan_caption(_fixture_read())
    assert "observation only" in cap        # and the caption agrees


@pytest.mark.skipif(_find_chromium() is None, reason="no headless chromium")
def test_an_entry_line_never_wears_the_stop_colour(tmp_path):
    """Round-5 review: "ligne d'entrée SHORT rouge, identique au code
    stop — en 2 secondes on peut lire 63,700 comme un stop". Green and
    red belong to the BOXES; the entry is the reference they are measured
    from, and the pill names the side. That is the tool's own convention."""
    pytest.importorskip("playwright")
    L = _plan(plan_chart_html(_busy_state(), _fixture_read()))
    assert len(L["lines"]) == 2, L["lines"]
    for ln in L["lines"]:
        assert ln["rgb"] == "232,230,225", ln


def test_the_footer_describes_the_product_it_sits_on():
    """"Trigger = daily candle close" is a CONDITIONAL ENTRY rule. On the
    book — where the position is already open — it contradicts the picture
    in the two seconds the reader has (round-5 review, both agent
    charts)."""
    state = _fixture_state_with_candles()
    brief = plan_chart_html(state, _fixture_read())
    book = plan_chart_html(state, _fixture_read(), variant="agent",
                           filled=[{"direction": "long", "entry": 64200.0,
                                    "target": 65000.0, "stop": 63800.0}])
    waiting = plan_chart_html(state, _fixture_read(), variant="agent",
                              filled=[{"direction": "long", "entry": 64200.0,
                                       "target": 65000.0, "stop": 63800.0,
                                       "waiting": True}])
    assert "Trigger = daily candle close" in brief
    assert "Trigger" not in book.split("<footer>")[1].split("</footer>")[0]
    # A LEGEND FOR A SYMBOL THAT IS NOT ON THE PICTURE is the A-21 defect
    # in its purest form: the dash clause appears only when a dash does.
    # Read on the FOOTER, not on the whole document — this assertion was
    # green for days against a source COMMENT quoting the clause, which is
    # the V-80 class of test that cannot see what it claims to check.
    assert "dashed = order waiting" in waiting.split("<footer>")[1].split("</footer>")[0]
    assert "dashed = order waiting" not in book.split("<footer>")[1].split("</footer>")[0]


def test_a_filled_position_shows_what_it_is_doing():
    """"Qu'est-ce que je porte" includes HOW IT IS GOING. There is no size
    during calibration, but a filled card's unrealised R is exact and is
    the book's own unit."""
    state = _fixture_state_with_candles()
    state["structure"]["spot_usd"] = 64600.0
    d = _chart_data(plan_chart_html(
        state, _fixture_read(), variant="agent",
        filled=[{"direction": "long", "entry": 64200.0,
                 "target": 65000.0, "stop": 63800.0},
                {"direction": "short", "entry": 63000.0, "target": 62000.0,
                 "stop": 63400.0, "waiting": True}]))
    assert d["positions"][0]["pnl"] == "+1.0R"     # (64600-64200)/400
    assert d["positions"][1]["pnl"] == ""          # nothing is carried yet


@pytest.mark.skipif(_find_chromium() is None, reason="no headless chromium")
def test_a_positions_own_labels_never_crowd_its_entry(tmp_path):
    """Round-5, ETH chart: "ligne SHORT, VAH, bas de la boîte rouge et
    l'étiquette s'empilent sur ~10 px". A position's stop can sit a few
    dollars from its entry, and its label then landed on the entry pill.
    Pushed just clear — never past the 22px the anchor test allows, so it
    still reads as belonging to its own line."""
    pytest.importorskip("playwright")
    read = _fixture_read()
    ups = [lv for lv in read.levels if lv.direction == "up"]
    # A stop three dollars under the entry: the tightest case there is.
    ups[0].invalidation.value = ups[0].trigger.value - 3
    boxes, _, _ = _label_boxes(plan_chart_html(_busy_state(), read))
    plan = [b for b in boxes if b["plan"]]
    assert len(plan) >= 4
    for i, a in enumerate(plan):
        for b in plan[i + 1:]:
            overlap = (a["x"] < b["x"] + b["w"] and b["x"] < a["x"] + a["w"]
                       and a["y"] < b["y"] + b["h"] and b["y"] < a["y"] + a["h"])
            assert not overlap, (a["t"], b["t"])


def test_the_header_prints_the_number_the_axis_badge_prints():
    """"header « spot 64,948 » vs badge d'axe « 64947 » : deux affichages
    du même prix" — filed three times across rounds 19 and 20, and it was
    never a rounding bug: the header printed the LIVE price and the badge
    the last CLOSE, two different facts reading as one number rounded
    twice on one image.

    The badge is the library's own marker and is not ours to change, so
    the header states what the badge states. The first fix edited a copy
    of this line that no longer existed, and nothing caught it — a header
    assertion does now."""
    state = _busy_state()
    close = state["series"]["candles_4h"][-1]["c"]
    state["structure"]["spot_usd"] = close + 0.9      # a different fact
    head = plan_chart_html(state, _fixture_read()).split(
        "<header>")[1].split("</header>")[0]
    assert f"spot {round(close):,}" in head, head
    assert f"spot {round(close + 0.9):,}" not in head, head


def test_the_header_says_what_its_timestamp_is_the_time_of():
    """Round-5, both agent charts: header "Aug 6" against candles running
    to the 7th. The stamp is the PLAN's, not the chart's — and unlabelled
    it read as a contradiction."""
    state = _fixture_state_with_candles()
    brief = plan_chart_html(state, _fixture_read())
    book = plan_chart_html(state, _fixture_read(), variant="agent",
                           filled=[{"direction": "long", "entry": 64200.0,
                                    "target": 65000.0, "stop": 63800.0}])
    head = lambda h: h.split("<header>")[1].split("</header>")[0]
    assert "plan of " in head(brief) and "as of" not in head(brief)
    # A book is AS OF a moment; a plan is OF a date. "plan of Aug 6" over
    # a chart showing IN LONG is the contradiction that replaced the last.
    assert "as of " in head(book) and "plan of" not in head(book)


@pytest.mark.skipif(_find_chromium() is None, reason="no headless chromium")
def test_the_footer_stays_one_line(tmp_path):
    """The footer carries the rule that decides whether a wick counts, in a
    36px band above the time axis. An extra clause wrapped it to two lines
    — over the axis and 8px past the frame — on the gold exemplar itself."""
    pytest.importorskip("playwright")
    from playwright.sync_api import sync_playwright
    html = plan_chart_html(_busy_state(), _fixture_read())
    exe = _find_chromium()
    with sync_playwright() as p:
        kwargs = {"args": ["--no-sandbox", "--disable-gpu"]}
        if exe:
            kwargs["executable_path"] = exe
        browser = p.chromium.launch(**kwargs)
        page = browser.new_page(viewport={"width": 1080, "height": 720})
        page.set_content(html, wait_until="load")
        page.wait_for_timeout(400)
        h = page.evaluate(
            "document.querySelector('footer span').getBoundingClientRect().height")
        browser.close()
    assert h <= 36, h


@pytest.mark.skipif(_find_chromium() is None, reason="no headless chromium")
def test_a_waiting_order_is_drawn_as_the_legend_says(tmp_path):
    """The footer legend says "dashed = order waiting", and something on
    the picture must actually be dashed — the fade that softened the entry
    lines had once quietly made the pending one solid.

    SUPERSEDED IN PART, 2026-08-08: the dashes are the BOXES' now, because
    a waiting order no longer has an entry line at all. Its entry is the
    edge the two boxes share; the line was a third drawing of the same
    level and cost a finding every round it existed."""
    pytest.importorskip("playwright")
    html = plan_chart_html(
        _busy_state(), _fixture_read(), variant="agent",
        filled=[{"direction": "long", "entry": 64200.0, "target": 65000.0,
                 "stop": 63800.0},
                {"direction": "short", "entry": 63000.0, "target": 62000.0,
                 "stop": 63400.0, "waiting": True}])
    assert "dashed = order waiting" in html.split("<footer>")[1].split("</footer>")[0]
    L = _plan(html)
    # One entry line, for the one position that IS open.
    assert [ln["pos"] for ln in L["lines"]] == [0], L["lines"]
    # And the waiting order is dashed where the standard puts the state:
    # on its two boxes, both of them.
    assert sum(b["pending"] for b in L["boxes"]) == 2, L["boxes"]
    assert len(L["boxes"]) == 4, L["boxes"]


@pytest.mark.skipif(_find_chromium() is None, reason="no headless chromium")
def test_the_risk_box_reads_without_swallowing_the_live_price(tmp_path):
    """Two closed findings pull against each other, and this one MEASURES
    the trade instead of asserting a constant back to itself.

    V-31: raising the red fill hid the library's dashed live-price line.
    V-90 and three rounds after it: "le remplissage est quasi invisible,
    seule la bordure porte l'aire". The area is the semantics of this
    standard, so the fill was raised past V-31's ceiling deliberately —
    and the only honest way to hold that decision is to check the PIXELS:
    the dashed line has to stay distinguishable where a red box crosses
    it. A source-string grep edited to the new value asserts nothing; it
    was the guard the register named, and it went green on the very
    change it existed to catch (found by `/code-review`)."""
    pytest.importorskip("playwright")
    from playwright.sync_api import sync_playwright
    state = _busy_state()
    spot = state["structure"]["spot_usd"]
    # A red box straddling the live price: the long's risk runs from an
    # entry just above spot down through it.
    html = plan_chart_html(
        state, _fixture_read(), variant="agent",
        filled=[{"direction": "long", "entry": round(spot) + 260,
                 "target": round(spot) + 1400, "stop": round(spot) - 700}])
    exe = _find_chromium()
    with sync_playwright() as p:
        kwargs = {"args": ["--no-sandbox", "--disable-gpu"]}
        if exe:
            kwargs["executable_path"] = exe
        browser = p.chromium.launch(**kwargs)
        page = browser.new_page(viewport={"width": 1080, "height": 720})
        page.set_content(html, wait_until="load")
        page.wait_for_timeout(500)
        # THE COMPOSITE, not one canvas. The library paints its dashed
        # price line on the SERIES canvas and the primitive paints the
        # fill on another: read either alone and the fill is invisible or
        # the line is, which is how the first version of this probe went
        # green at a fill of 1.0. The layers are flattened first, exactly
        # as the screenshot flattens them.
        probe = page.evaluate(
            "(() => {"
            " const L = window.__plan;"
            " const red = L.boxes.find(b => b.warm);"
            " const y = Math.round(s.priceToCoordinate("
            "   D.rows[D.rows.length - 1].close));"
            " const box = document.getElementById('lwc')"
            "   .getBoundingClientRect();"
            " const flat = document.createElement('canvas');"
            " flat.width = Math.round(box.width);"
            " flat.height = Math.round(box.height);"
            " const f = flat.getContext('2d');"
            " for (const c of document.querySelectorAll('#lwc canvas')) {"
            "   const r = c.getBoundingClientRect();"
            "   f.drawImage(c, r.x - box.x, r.y - box.y, r.width, r.height);"
            " }"
            " const row = (yy) => {"
            "   let acc = 0, n = 0;"
            "   for (let px = red.x + 8; px < red.x + red.w - 8; px += 2) {"
            "     const d = f.getImageData(Math.round(px), yy, 1, 1).data;"
            "     acc += d[0] + d[1] + d[2]; n++;"
            "   }"
            "   return n ? acc / n : 0;"
            " };"
            " const here = row(y);"
            " const around = (row(y - 4) + row(y + 4)) / 2;"
            " return {best: Math.abs(here - around),"
            "         inBox: y > Math.min(red.y0, red.y1)"
            "   && y < Math.max(red.y0, red.y1)}; })()")
    # the fixture must actually put the price line inside the red box
    assert probe["inBox"], probe
    # …and the line must still be there: its row differs from the fill
    # around it by far more than a rounding of the same colour. Verified
    # to FALL to ~0 when the fill is opaque, which is the defect V-31
    # recorded.
    assert probe["best"] >= 60, probe

@pytest.mark.skipif(_find_chromium() is None, reason="no headless chromium")
def test_the_book_chart_draws_what_it_can_read_and_counts_the_rest(tmp_path):
    """Measured, not guessed: the plan space holds three position boxes
    at a phone's width, and from the fourth the entry pills spill into
    the next cell — opaque, over its neighbour's boxes. So the chart
    keeps the NEAREST three, which is what is about to happen, and says
    what it left out.

    NO SILENT CAP: the book states `+N more, further out` for the same
    reason, and a truncated picture that does not say so reads as "this
    is everything"."""
    pytest.importorskip("playwright")
    state = _busy_state()
    spot = state["structure"]["spot_usd"]
    book = [{"direction": "long", "entry": round(spot) - 400 * k,
             "target": round(spot) + 900 - 400 * k,
             "stop": round(spot) - 1300 - 400 * k, "waiting": k > 0}
            for k in range(6)]
    html = plan_chart_html(state, _fixture_read(), variant="agent",
                           filled=book)
    assert "+3 further out, not drawn" in html.split("<footer>")[1].split("</footer>")[0]
    L = _plan(html)
    assert len(L["coords"]) == 3, L["coords"]
    # the three NEAREST, and every pill inside its own cell
    entries = sorted(l["price"] for l in L["labels"] if l.get("pill"))
    assert entries == sorted(b["entry"] for b in book[:3]), entries
    for i, pill in enumerate([l for l in L["labels"] if l.get("pill")]):
        lo = L["planX"] + i * L["cell"]
        assert pill["x"] >= lo - 1, pill
        assert pill["x"] + pill["w"] <= lo + L["cell"] + 1, pill
    # and a book that fits says nothing about what it left out
    small = plan_chart_html(state, _fixture_read(), variant="agent",
                            filled=book[:2])
    assert "not drawn" not in small.split("<footer>")[1].split("</footer>")[0]


@pytest.mark.skipif(_find_chromium() is None, reason="no headless chromium")
def test_the_ratio_is_not_the_smallest_text_on_the_chart(tmp_path):
    """V-86, the most repeated finding of round 16: six filings, both
    voices, all four charts — "ratios trop fins/petits sur mobile
    sombre". It was three sizes below the price it qualifies and a weight
    lighter, and it is the number that prices the trade. One step down,
    same weight: the hierarchy survives a single step."""
    pytest.importorskip("playwright")
    L = _plan(plan_chart_html(_busy_state(), _fixture_read()))
    ratios = [l for l in L["labels"] if l["text"].startswith(("→", "+", "0.", "1.", "2.", "8."))
              and "R" in l["text"]]
    assert ratios, [l["text"] for l in L["labels"]]
    prices = [l for l in L["labels"] if l["price"] is not None]
    for r in ratios:
        assert r["size"] >= 13, r
        assert r["weight"] >= 700, r
        # THE SAME BODY AS THE PRICES, not one step under: round 18 came
        # back five times with the hierarchy argument — a price says
        # where, the ratio says whether it is worth taking, and nothing
        # on this picture outranks it.
        assert r["size"] >= min(p["size"] for p in prices), (r, prices)


@pytest.mark.skipif(_find_chromium() is None, reason="no headless chromium")
def test_two_cards_close_in_price_keep_their_boxes_apart(tmp_path):
    """V-89, both voices, both books: "boîtes WAITING trop serrées /
    superposées quand deux cartes sont proches". When two cards sit close
    in PRICE their boxes share rows, and the seam between them stops
    reading as two objects. The separation cannot be vertical — a box
    spans the prices it spans — so the horizontal gutter is the only axis
    there is."""
    pytest.importorskip("playwright")
    state = _busy_state()
    spot = state["structure"]["spot_usd"]
    # 62,229 and 62,500 in the filing: a few hundred dollars apart, so
    # every row of one box is a row of the other.
    book = [{"direction": "long", "entry": round(spot) - 6100,
             "target": round(spot) - 4600, "stop": round(spot) - 6600,
             "waiting": True},
            {"direction": "long", "entry": round(spot) - 5830,
             "target": round(spot) - 4300, "stop": round(spot) - 6330,
             "waiting": True}]
    L = _plan(plan_chart_html(state, _fixture_read(), variant="agent",
                              filled=book))
    left = [b for b in L["boxes"] if b["pos"] == 0]
    right = [b for b in L["boxes"] if b["pos"] == 1]
    assert left and right
    gap = min(b["x"] for b in right) - max(b["x"] + b["w"] for b in left)
    assert gap >= 24, gap
    # and they really do share rows, or the fixture proves nothing
    assert min(b["y0"] for b in right) < max(b["y1"] for b in left)


@pytest.mark.skipif(_find_chromium() is None, reason="no headless chromium")
def test_no_stub_survives_beside_an_entry_pill(tmp_path):
    """"Tiret gris orphelin après la pastille", round 16, in its new form:
    there is no pending line any more, but the entry is still drawn — it
    is the edge the two boxes SHARE, running the full cell — and an opaque
    pill covering all but its last few pixels leaves a mark that reads as
    debris. Either what is left is long enough to read as an edge, or the
    pill absorbs it."""
    pytest.importorskip("playwright")
    state = _busy_state()
    spot = state["structure"]["spot_usd"]
    book = [{"direction": "long", "entry": round(spot) - 400 * k,
             "target": round(spot) + 900 - 400 * k,
             "stop": round(spot) - 1300 - 400 * k, "waiting": k > 0}
            for k in range(3)]
    L = _plan(plan_chart_html(state, _fixture_read(), variant="agent",
                              filled=book))
    pills = [l for l in L["labels"] if l.get("pill")]
    assert len(pills) == 3, pills
    for i, pill in enumerate(pills):
        box = [b for b in L["boxes"] if b["pos"] == i][0]
        stub = (box["x"] + box["w"]) - (pill["x"] + pill["w"])
        assert stub <= 0 or stub >= 14, (pill["text"], stub)


@pytest.mark.skipif(_find_chromium() is None, reason="no headless chromium")
def test_the_book_chart_never_drops_what_is_carried(tmp_path):
    """The cap keeps the nearest three, and "nearest" alone would drop a
    position that filled far from spot in favour of three waiting orders
    — a book chart with nothing in position, under a caption saying "1 in
    position" (found by `/code-review`). What is CARRIED is never capped,
    on the picture as in the text book."""
    pytest.importorskip("playwright")
    state = _busy_state()
    spot = state["structure"]["spot_usd"]
    book = [{"direction": "long", "entry": round(spot) - 3000,
             "target": round(spot), "stop": round(spot) - 4000}]
    book += [{"direction": "short", "entry": round(spot) - 100 * k,
              "target": round(spot) - 2000, "stop": round(spot) + 400,
              "waiting": True} for k in range(3)]
    L = _plan(plan_chart_html(state, _fixture_read(), variant="agent",
                              filled=book))
    pills = [l["text"] for l in L["labels"] if l.get("pill")]
    assert sum(p.startswith("IN ") for p in pills) == 1, pills
    assert len(pills) == 3, pills


@pytest.mark.skipif(_find_chromium() is None, reason="no headless chromium")
def test_an_entry_pill_fits_its_cell_at_six_figures(tmp_path):
    """BTC crossed 100k and the pill's escape hatch was dead: `short_txt`
    has been the SAME STRING as `entry_txt` since the pill became
    state-only, so a pill that did not fit spilled onto its neighbour's
    boxes, opaque (found by `/code-review`, measured — `WAITING 106,721`
    at 103.8px in a 103.1px cell). It now sheds the P&L first, then size:
    the state and the level are what it exists for."""
    pytest.importorskip("playwright")
    state = _busy_state()
    for r in state["series"]["candles_4h"]:
        for k in ("o", "h", "l", "c"):
            r[k] += 40000
    state["structure"]["spot_usd"] += 40000
    book = [{"direction": "long", "entry": 106721.0 - 300 * k,
             "target": 108000.0 - 300 * k, "stop": 106000.0 - 300 * k,
             "waiting": k > 0} for k in range(3)]
    L = _plan(plan_chart_html(state, _fixture_read(), variant="agent",
                              filled=book))
    pills = [l for l in L["labels"] if l.get("pill")]
    assert len(pills) == 3, pills
    for i, pill in enumerate(pills):
        assert not pill["truncated"], pill
        assert pill["x"] + pill["w"] <= L["planX"] + (i + 1) * L["cell"] + 1, \
            (pill, L["cell"])
        # …and it still says which state the card is in, which is the one
        # thing no shrink may take away (V-68).
        assert pill["text"].startswith(("IN ", "WAITING ")), pill


@pytest.mark.skipif(_find_chromium() is None, reason="no headless chromium")
def test_no_label_is_truncated_by_its_own_box(tmp_path):
    """Round 7, filed GRAVE: "0.3R · under the 2…" and "1.5R · under the
    2…" — my own text from an hour earlier, clipped by the cell it sits
    in. A label that does not fit is a label that lies.

    It now SHRINKS to fit its cell and clips only when even the floor
    size will not do, which the layout says out loud — so this holds the
    line at which a book stops being drawable instead of leaving it to be
    discovered in a screenshot."""
    pytest.importorskip("playwright")
    state = _busy_state()
    spot = state["structure"]["spot_usd"]
    for n in (1, 2, 3, 5):
        book = [{"direction": "long", "entry": round(spot) - 400 * k,
                 "target": round(spot) + 900 - 400 * k,
                 "stop": round(spot) - 1300 - 400 * k, "waiting": k > 0}
                for k in range(n)]
        L = _plan(plan_chart_html(state, _fixture_read(), variant="agent",
                                  filled=book))
        assert not [l for l in L["labels"] if l.get("truncated")], (n, L)
        # …and no label spills onto its neighbour's cell
        for l in L["labels"]:
            if l.get("pill"):
                continue
            assert l["x"] >= l["cellX"] - 1, (n, l)
            assert l["x"] + l["w"] <= l["cellX"] + l["cellW"] + 1, (n, l)


@pytest.mark.skipif(_find_chromium() is None, reason="no headless chromium")
def test_every_ratio_is_printed_once_and_on_its_target(tmp_path):
    """Round 7: "ratio 0.3R du long illisible face à une boîte de stop
    disproportionnée" — a branch whose profit box is too short to hold the
    ratio is exactly the branch whose ratio matters most. The first fix
    MOVED it (inside the box when tall, onto the entry pill when not), so
    the same number lived in two different places on two charts of one
    product. A ratio prices the distance to the target: it rides the
    TARGET, always, once — on its own row, touching the target's, so the
    22-character string that V-47 saw truncated cannot come back."""
    pytest.importorskip("playwright")
    L = _plan(plan_chart_html(_busy_state(), _fixture_read()))
    for c in L["coords"]:
        if not c["rr"]:
            continue
        mine = [l for l in L["labels"] if l["text"].startswith(c["rr"])]
        assert len(mine) == 1, [l["text"] for l in L["labels"]]
        tgt = [l for l in L["labels"]
               if l["price"] is not None
               and abs(l["cy"] - mine[0]["cy"]) < 40
               and l is not mine[0]]
        # its own row, touching the target's — never merged into it
        assert tgt, (mine[0], [l["text"] for l in L["labels"]])
        assert mine[0]["text"] not in tgt[0]["text"]


@pytest.mark.skipif(_find_chromium() is None, reason="no headless chromium")
def test_a_price_carried_by_two_roles_wears_one_colour(tmp_path):
    """V-85, Vincent's arbitration (2026-08-08) on a real conflict between
    two closed rows. "Every box names its own risk edge" cannot yield —
    dropping a number left "stop du LONG sans prix affiché", filed twice,
    once GRAVE. "One price printed once" cannot yield either — the same
    level in two graphies at one height is read as two levels, and the
    two branches share the no-trade zone's edges by construction.

    Both numbers stay; what goes is the contradiction between them. The
    shared price owns NEITHER role's colour, exactly as a merged context
    label has since the round-4 review."""
    pytest.importorskip("playwright")
    L = _plan(plan_chart_html(_busy_state(), _fixture_read()))
    shared = [l for l in L["labels"] if l.get("sharedPrice")]
    # the fixture's two branches share their invalidation — if that ever
    # stops being true the test proves nothing, so it is asserted
    assert len(shared) == 2, [(l["text"], l["price"]) for l in L["labels"]]
    assert len({l["price"] for l in shared}) == 1, shared
    assert {l["color"] for l in shared} == {"#d8d4cc"}, shared
    # …and a price carried by ONE role keeps that role's colour
    solo = [l for l in L["labels"]
            if l["price"] is not None and not l.get("sharedPrice")]
    assert solo and all(l["color"] != "#d8d4cc" for l in solo), solo


@pytest.mark.skipif(_find_chromium() is None, reason="no headless chromium")
def test_a_target_near_the_frame_does_not_stack_its_ratio_on_its_price(tmp_path):
    """The ratio insets from the BOX EDGE so its padding is exact — but a
    target inside the frame and thirty pixels from it still has its LABEL
    pushed to the frame, and insetting from a `yT` the label could not
    follow puts the two on each other. Not clipped, so the clipped
    fallback never fired; the fixtures simply never placed a target that
    close to the edge (found by `/code-review`)."""
    pytest.importorskip("playwright")
    state = _busy_state()
    spot = state["structure"]["spot_usd"]
    L = _plan(plan_chart_html(
        state, _fixture_read(), variant="agent",
        filled=[{"direction": "long", "entry": round(spot) - 200,
                 "target": 74000.0, "stop": round(spot) - 900}]))
    for i, a in enumerate(L["labels"]):
        for b in L["labels"][i + 1:]:
            overlap = (a["x"] < b["x"] + b["w"] and b["x"] < a["x"] + a["w"]
                       and a["y"] < b["y"] + b["h"] and b["y"] < a["y"] + a["h"])
            assert not overlap, (a["text"], b["text"])


@pytest.mark.skipif(_find_chromium() is None, reason="no headless chromium")
def test_a_roomy_ratio_sits_inside_its_profit_box(tmp_path):
    """"Libellé 2.6R détaché de sa boîte, près du bord bas de l'écran"
    (round 10). Placed unconditionally on the far side of the target, the
    ratio sat OUTSIDE the box — and a wide plan's target is clipped to the
    bottom of the frame, so it ended up alone against the time axis. It
    goes INSIDE the box, where the standard puts it, whenever the box has
    room; the tight branch keeps the outside placement, because there the
    inside is the entry pill. `_busy_state` carries both: a 0.3R long with
    a squeezed box and an 8.4R short with a huge one."""
    pytest.importorskip("playwright")
    L = _plan(plan_chart_html(_busy_state(), _fixture_read()))
    roomy = [(c, l) for c in L["coords"] if c["rr"]
             for l in L["labels"] if l["text"].startswith(c["rr"])
             if abs(c["targetY"] - c["entryY"]) > 120]
    assert roomy, L["coords"]
    for c, l in roomy:
        lo, hi = sorted((c["entryY"], c["targetY"]))
        assert lo <= l["cy"] <= hi, (l["text"], l["cy"], lo, hi)


@pytest.mark.skipif(_find_chromium() is None, reason="no headless chromium")
def test_a_two_card_book_keeps_the_full_entry_pill(tmp_path):
    """The short form exists for a pill that would run over the price
    scale. Measured against the CELL instead of the space actually left,
    it fired on every two-card book and silently dropped `IN`/`WAITING`
    and the unrealised R — the two things the book is opened for."""
    pytest.importorskip("playwright")
    html = plan_chart_html(
        _busy_state(), _fixture_read(), variant="agent",
        filled=[{"direction": "long", "entry": 64200.0, "target": 65000.0,
                 "stop": 63800.0},
                {"direction": "short", "entry": 63000.0, "target": 62000.0,
                 "stop": 63400.0, "waiting": True}])
    labels, _, _ = _label_boxes(html)
    pills = [lb["t"] for lb in labels
             if lb["t"].startswith(("IN ", "WAITING", "LONG ", "SHORT "))]
    assert len(pills) == 2, [lb["t"] for lb in labels]
    # The open position keeps everything: its state and its unrealised R.
    full = [p for p in pills if p.startswith("IN ")]
    assert len(full) == 1 and "R" in full[0], pills
    # The other names its state, its SIDE and its price — the side is
    # back in the pill (Vincent, 2026-08-08 soir: one chart per card
    # removed the width constraint that had forced the state-only form).
    other = [p for p in pills if p not in full][0]
    assert other.startswith("WAITING SHORT") and "63,000" in other


@pytest.mark.skipif(_find_chromium() is None, reason="no headless chromium")
def test_a_three_card_book_still_says_which_are_open(tmp_path):
    """V-68 was filed on a THREE-card book — a filled long reading
    `LONG 64,900` let a reviewer infer a waiting order from the price and
    file the solid entry line as a standard violation. The fix was tested
    on two cards only, which is the width case, not the one that broke."""
    pytest.importorskip("playwright")
    html = plan_chart_html(
        _busy_state(), _fixture_read(), variant="agent",
        filled=[{"direction": "long", "entry": 64200.0, "target": 65000.0,
                 "stop": 63800.0},
                {"direction": "short", "entry": 63000.0, "target": 62000.0,
                 "stop": 63400.0, "waiting": True},
                {"direction": "short", "entry": 65200.0, "target": 64000.0,
                 "stop": 65600.0, "waiting": True}])
    labels, _, _ = _label_boxes(html)
    pills = [lb["t"] for lb in labels
             if lb["t"].startswith(("IN ", "WAITING", "LONG ", "SHORT "))]
    assert len(pills) == 3, [lb["t"] for lb in labels]
    # Every pill says whether the card is carried or waiting — that is what
    # the book is for, and no card count may take it away.
    assert all(p.startswith(("IN ", "WAITING")) for p in pills), pills
    # AND every card's boxes stay in their OWN cell. Run to the right
    # edge they crossed every neighbour's ("les lignes dashed traversent
    # les cartes voisines", round 12) — invisible to a one-card fixture,
    # where the cell IS the plan space.
    L = _plan(html)
    w, n = L["w"], len(L["coords"])
    cell = L["cell"]
    for b in L["boxes"]:
        lo = L["planX"] + b["pos"] * cell
        assert b["x"] >= lo - 1 and b["x"] + b["w"] <= lo + cell + 1, b


@pytest.mark.skipif(_find_chromium() is None, reason="no headless chromium")
def test_a_sub_minimum_ratio_is_not_red_inside_a_green_box(tmp_path):
    """Round 11: "label rouge « 0.3R · below 2R » placé dans la boîte
    verte du long, couleur contradictoire" — caused by moving the ratio
    INSIDE the profit box. It warns in amber, the caution channel this
    chart already uses, not in the loss colour."""
    pytest.importorskip("playwright")
    L = _plan(plan_chart_html(_busy_state(), _fixture_read()))
    warn = [l for l in L["labels"] if "below 2R" in l["text"]]
    assert warn, "the fixture must carry a sub-2R branch"
    assert warn[0]["color"] == "#e0a458", warn[0]     # amber, not loss red


@pytest.mark.skipif(_find_chromium() is None, reason="no headless chromium")
def test_a_clipped_box_does_not_pretend_its_edge_is_the_target(tmp_path):
    """Round 12: "boîte +15.8R tronquée : cible 57,759 hors cadre, le bas
    de boîte se lit comme la cible". A leg that runs off the frame is
    clipped by the pane — natively, since the plan is a primitive — and a
    closed border there would be a lie about where the target is. The
    clipped side carries no border: an open edge is what "it continues
    past here" looks like."""
    pytest.importorskip("playwright")
    read = _fixture_read()
    for lv in read.levels:
        if lv.direction == "down":
            lv.first_target.value = 40000.0        # far below the frame
    L = _plan(plan_chart_html(_busy_state(), read))
    green = [b for b in L["boxes"] if b["rgb"] == "67,197,138"]
    clipped = [b for b in green if b["clipped"]]
    assert clipped, green            # the fixture must produce one
    # …and the label for that leg says so, at the frame edge, with the
    # arrow that names the direction it continues in.
    arrows = [l for l in L["labels"]
              if l["text"].startswith(("\u2191", "\u2193"))]
    assert arrows, [l["text"] for l in L["labels"]]
    # THE CUT IS DRAWN, not merely implied by a missing border: "clamper
    # la boîte avec un bord « coupé » explicite serait plus honnête"
    # (round 16). A torn edge is the idiom for a broken axis. It is a
    # LAYOUT fact — a painting nothing measures is a painting nobody can
    # hold in place, and asserting the `edge()` constant back to itself
    # left the whole tear deletable with a green suite.
    for b in clipped:
        assert b["tearY"] is not None, b
        assert 0 < b["tearY"] < L["h"], (b["tearY"], L["h"])
    # …and the label clears it instead of printing over it
    for a in arrows:
        for b in clipped:
            assert abs(a["cy"] - b["tearY"]) >= 12, (a, b["tearY"])
    # a box that is NOT clipped carries no tear
    assert all(b["tearY"] is None
               for b in L["boxes"] if not b["clipped"]), L["boxes"]


def test_the_header_carries_the_timeframe_and_the_axis_precision():
    """V-53 (the timeframe was only in the footer legend, which is gone)
    and V-45 (`1,903.55` in the header against `1903.5` on the axis — one
    price, two roundings). Both were closed with prose; neither had an
    assertion until this one."""
    html = plan_chart_html(_fixture_state_with_candles(), _fixture_read())
    head = html.split("<header>", 1)[1].split("</header>", 1)[0]
    assert "· 4h ·" in head, head            # the timeframe, on the picture
    assert "Swing plan" in head
    # BTC renders at the axis precision (whole dollars), never at the
    # state's own float
    import re
    for px in re.findall(r"spot ([\d,.]+)", head):
        assert "." not in px, head


@pytest.mark.skipif(_find_chromium() is None, reason="no headless chromium")
def test_a_losing_position_is_not_coloured_like_a_winning_one(tmp_path):
    """V-40/V-54, filed twice: `-0.6R` printed inside a GREEN label is a
    contradiction the eye resolves the wrong way. Closed twice with prose
    and a measurement I did by hand; this asserts the computed colour."""
    pytest.importorskip("playwright")
    L = _plan(plan_chart_html(
        _fixture_state_with_candles(), _fixture_read(), variant="agent",
        filled=[{"direction": "long", "entry": 64800.0, "target": 66000.0,
                 "stop": 64000.0}]))
    pills = [l for l in L["labels"] if l.get("pill") and l.get("pnl")]
    assert pills, "the fixture must carry a losing position"
    assert pills[0]["pnl"].startswith("-"), pills[0]
    assert pills[0]["pnlColor"] == "#ff7b74", pills[0]


def test_the_footer_explains_a_dash_only_when_one_is_drawn():
    """A legend for a symbol that is not on the picture is the A-21 defect
    in its purest form: the book held no waiting order and the footer
    still explained the dashes, so a reviewer went looking for one and
    filed the solid line as a contradiction (round 10)."""
    state = _fixture_state_with_candles()
    open_ = {"direction": "long", "entry": 64200.0, "target": 65000.0,
             "stop": 63800.0}
    waiting = {"direction": "short", "entry": 63000.0, "target": 62000.0,
               "stop": 63400.0, "waiting": True}
    held = plan_chart_html(state, _fixture_read(), variant="agent",
                           filled=[open_])
    both = plan_chart_html(state, _fixture_read(), variant="agent",
                           filled=[open_, waiting])
    foot = lambda h: h.split("<footer><span>", 1)[1].split("</span>", 1)[0]
    assert "dashed = order waiting" not in foot(held)
    assert "dashed = order waiting" in foot(both)
    assert "red = to the stop" in foot(held)  # what a box means always stays


@pytest.mark.skipif(_find_chromium() is None, reason="no headless chromium")
def test_a_waiting_order_alone_in_the_book_sits_on_its_own_level(tmp_path):
    """The pill used to be pushed to the LEFT of the plan space when the
    book held one card — floating over the candles, naming nothing, and
    hiding the wicks it covered. The plan space is empty by construction,
    so the pill lives at its left edge, on its own level.

    That level is the edge the two boxes SHARE, since 2026-08-08: a
    waiting order has no entry line, so the pill is measured against the
    geometry instead of against a line that no longer exists."""
    pytest.importorskip("playwright")
    L = _plan(plan_chart_html(
        _fixture_state_with_candles(), _fixture_read(), variant="agent",
        filled=[{"direction": "long", "entry": 64200.0, "target": 65000.0,
                 "stop": 63800.0, "waiting": True}]))
    assert L["lines"] == [], L["lines"]
    pill = [l for l in L["labels"] if l.get("pill")]
    assert len(pill) == 1, pill
    # ON the level the two boxes share…
    assert abs(pill[0]["cy"] - L["coords"][0]["entryY"]) < 1, pill
    # …and inside the plan space, so it cannot cover the last candles
    assert pill[0]["x"] >= L["planX"] - 1, (pill[0], L["planX"])


@pytest.mark.skipif(_find_chromium() is None, reason="no headless chromium")
def test_every_box_names_its_own_risk_edge(tmp_path):
    """The V-09 merge rule was right about a pile-up at ONE anchor and
    wrong about this: on a range plan the long's stop IS the short's
    trigger, but the two live in different CELLS, 170px apart. Dropping
    the second copy removed the only number on that box's risk edge —
    "stop du LONG sans prix affiché", filed twice running, once as GRAVE.
    Both labels stay."""
    pytest.importorskip("playwright")
    read = _fixture_read()
    ups = [lv for lv in read.levels if lv.direction == "up"]
    dns = [lv for lv in read.levels if lv.direction == "down"]
    ups[0].invalidation.value = dns[0].trigger.value   # long stop == short entry
    labels, _, _ = _label_boxes(_html_or_skip(plan_chart_html(_busy_state(), read)))
    shared = [lb for lb in labels if lb["plan"] and "63,700" in lb["t"]]
    assert len(shared) == 2, [lb["t"] for lb in shared]
    # and they are in different columns, which is why neither is redundant
    assert abs(shared[0]["x"] - shared[1]["x"]) > 40, shared


def _html_or_skip(html):
    assert html is not None
    return html


def test_the_no_trade_zone_lives_in_the_header_only():
    """Vincent, 2026-08-07: *"pour le chart à mon avis pas besoin de la
    zone de non trade."* Three renderings were tried and each collided
    with something — the volume profile, the long's risk box, the candles
    — because there was never anything to DRAW: the zone IS the gap
    between two entry lines already on the picture. The header states its
    bounds, the Decision Box owns the rule."""
    html = plan_chart_html(_busy_state(), _fixture_read())
    assert "No-trade zone 63,700–65,450" in html      # the header states it
    assert "NO TRADE" not in html                     # nothing is drawn
    assert "rgba(224,164,88" not in html              # not even a tint
