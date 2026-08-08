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
        page.wait_for_timeout(500)
        boxes = page.evaluate(
            "Array.from(document.querySelectorAll('.lbl')).map(e => {"
            "  const r = e.getBoundingClientRect();"
            "  return {t: e.textContent, x: r.x, y: r.y,"
            "          w: r.width, h: r.height}; })")
        frame = page.evaluate(
            "(() => { const r = document.getElementById('lwc')"
            ".getBoundingClientRect();"
            "  return {x: r.x, y: r.y, w: r.width, h: r.height}; })()")
        browser.close()
    assert len(boxes) >= 4, boxes          # the labels must exist at all
    for i, a in enumerate(boxes):
        assert a["y"] >= frame["y"] - 1 and \
            a["y"] + a["h"] <= frame["y"] + frame["h"] + 1, a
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
    assert [p["entry_txt"] for p in d["positions"]] == [
        "IN 64,200", "WAITING 63,000"]
    assert not any("LONG" in p["entry_txt"] or "SHORT" in p["entry_txt"]
                   for p in d["positions"])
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
        page.wait_for_timeout(500)
        got = page.evaluate(
            "D.positions.map(p => ({side: p.side,"
            " entryY: s.priceToCoordinate(p.entry),"
            " profitY: s.priceToCoordinate(p.drawTarget),"
            " riskY: s.priceToCoordinate(p.stop)}))")
        boxes = page.evaluate(
            "Array.from(document.querySelectorAll('div.pos:not(.lbl)'))"
            "  .map(e => e.style.background)")
        browser.close()
    assert len(got) == 2
    for g in got:
        up = g["side"] == "LONG"
        # y grows downward: a long's profit is a SMALLER y than its entry
        assert (g["profitY"] < g["entryY"]) is up, g
        assert (g["riskY"] > g["entryY"]) is up, g
    # two boxes per position, green then red, always
    assert len(boxes) == 4
    assert all("67, 197, 138" in b for b in boxes[::2])
    assert all("224, 122, 119" in b for b in boxes[1::2])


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
        out = page.evaluate(
            "(() => { const p = document.getElementById('lwc')"
            "   .getBoundingClientRect();"
            " return Array.from(document.querySelectorAll('.lbl')).map(e => {"
            "  const r = e.getBoundingClientRect();"
            "  return {t: e.textContent, x: r.x - p.x, y: r.y - p.y,"
            "          w: r.width, h: r.height, right: r.right - p.x,"
            "          lines: (e.dataset.price || '').split(',')"
            "            .filter(Boolean)"
            "            .map(v => s.priceToCoordinate(Number(v))),"
            "          plan: e.classList.contains('pos')}; }); })()")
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
    anchored = [b for b in boxes if b["lines"]]
    assert anchored
    for b in anchored:
        for y in b["lines"]:
            assert y is not None and abs((b["y"] + b["h"] / 2) - y) <= 22, b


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
    charts. A pending order's dashed line starts where the plan space
    starts and so does its pill, which is opaque and ~100px wide: what
    survived to its right was one or two dashes of a 9px pattern, reading
    as a stray mark rather than a line.

    A dashed line either reads as a line or it is noise. Nothing is lost
    when it goes: the pill sits ON the level and the two boxes meet
    there."""
    pytest.importorskip("playwright")
    from playwright.sync_api import sync_playwright
    state = _busy_state()
    book = [{"direction": "long", "entry": 64200.0, "target": 65000.0,
             "stop": 63800.0},
            {"direction": "short", "entry": 63300.0, "target": 61000.0,
             "stop": 63900.0, "waiting": True},
            {"direction": "long", "entry": 62500.0, "target": 64000.0,
             "stop": 62000.0, "waiting": True}]
    html = plan_chart_html(state, _fixture_read(), variant="agent",
                           filled=book)
    exe = _find_chromium()
    with sync_playwright() as p:
        kwargs = {"args": ["--no-sandbox", "--disable-gpu"]}
        if exe:
            kwargs["executable_path"] = exe
        browser = p.chromium.launch(**kwargs)
        page = browser.new_page(viewport={"width": 1080, "height": 720})
        page.set_content(html, wait_until="load")
        page.wait_for_timeout(500)
        seen = page.evaluate(
            "(() => { const p = document.getElementById('lwc')"
            "   .getBoundingClientRect();"
            " const pills = Array.from("
            "   document.querySelectorAll('.entrypill')).map(e => {"
            "     const r = e.getBoundingClientRect();"
            "     return {y: r.y - p.y + r.height / 2, right: r.right - p.x};"
            "   });"
            " return Array.from(document.querySelectorAll('.entryline'))"
            "   .map(e => { const r = e.getBoundingClientRect();"
            "     const near = pills.filter(q =>"
            "       Math.abs(q.y - (r.y - p.y + r.height / 2)) < 12);"
            "     return {left: r.x - p.x, w: r.width,"
            "             pill: near.length ? near[0].right : null}; }); })()")
        browser.close()
    assert seen, "no entry line at all"
    for ln in seen:
        # Two dash periods, or it is a mark and not a line.
        assert ln["w"] >= 36, ln
        # And it starts clear of the pill that sits on the same level, so
        # what is visible is the line itself and not its leftover tail.
        if ln["pill"] is not None and ln["left"] > 0:
            assert ln["left"] >= ln["pill"], ln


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
    from playwright.sync_api import sync_playwright
    book = [{"direction": "long", "entry": 64200.0, "target": 65000.0,
             "stop": 63800.0},
            {"direction": "short", "entry": 63300.0, "target": 61000.0,
             "stop": 63900.0, "waiting": True}]
    html = plan_chart_html(_busy_state(), _fixture_read(), variant="agent",
                           filled=book)
    exe = _find_chromium()
    with sync_playwright() as p:
        kwargs = {"args": ["--no-sandbox", "--disable-gpu"]}
        if exe:
            kwargs["executable_path"] = exe
        browser = p.chromium.launch(**kwargs)
        page = browser.new_page(viewport={"width": 1080, "height": 720})
        page.set_content(html, wait_until="load")
        page.wait_for_timeout(500)
        alphas = page.evaluate(
            "Array.from(document.querySelectorAll('div.pos:not(.lbl)'))"
            "  .map(e => Number((e.style.background.match("
            "     /rgba\\([^)]*,\\s*([0-9.]+)\\)/) || [0, 0])[1]))")
        browser.close()
    assert len(alphas) == 4, alphas          # two boxes per position
    for a in alphas:
        # 0.195 is the V-31 value: strictly under it, with room.
        assert 0.11 <= a <= 0.18, alphas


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
        page.wait_for_timeout(500)
        lines = page.evaluate(
            "Array.from(document.querySelectorAll('#lwc > div'))"
            "  .filter(e => e.style.background.includes('linear-gradient'))"
            "  .map(e => e.style.background)")
        browser.close()
    # The zone band is a gradient too now; the entry lines are the ones
    # that carry the neutral colour.
    entries = [b for b in lines if "232, 230, 225" in b]
    assert len(entries) == 2, lines
    for b in entries:
        # Neutral, never a side colour — and it FADES IN over the recent
        # candles instead of crossing the whole history, which three
        # reviews in a row called visual noise.
        assert "38%" in b and "62%" in b, b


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
    assert "Trigger" not in book.split("<footer>")[1]
    # A LEGEND FOR A SYMBOL THAT IS NOT ON THE PICTURE is the A-21 defect
    # in its purest form: the dash clause appears only when a dash does.
    # Read on the FOOTER, not on the whole document — this assertion was
    # green for days against a source COMMENT quoting the clause, which is
    # the V-80 class of test that cannot see what it claims to check.
    assert "dashed = order waiting" in waiting.split("<footer>")[1]
    assert "dashed = order waiting" not in book.split("<footer>")[1]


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
    from playwright.sync_api import sync_playwright
    html = plan_chart_html(
        _busy_state(), _fixture_read(), variant="agent",
        filled=[{"direction": "long", "entry": 64200.0, "target": 65000.0,
                 "stop": 63800.0},
                {"direction": "short", "entry": 63000.0, "target": 62000.0,
                 "stop": 63400.0, "waiting": True}])
    assert "dashed = order waiting" in html
    exe = _find_chromium()
    with sync_playwright() as p:
        kwargs = {"args": ["--no-sandbox", "--disable-gpu"]}
        if exe:
            kwargs["executable_path"] = exe
        browser = p.chromium.launch(**kwargs)
        page = browser.new_page(viewport={"width": 1080, "height": 720})
        page.set_content(html, wait_until="load")
        page.wait_for_timeout(400)
        lines = page.evaluate(
            "Array.from(document.querySelectorAll('#lwc > div'))"
            "  .filter(e => e.style.background.includes('gradient'))"
            "  .map(e => e.style.background)")
        # cssText, not `style.border`: a clipped box drops the border on
        # one side, and the shorthand then serialises to "".
        borders = page.evaluate(
            "Array.from(document.querySelectorAll('div.pos:not(.lbl)'))"
            "  .map(e => e.style.cssText.includes('dashed'))")
        browser.close()
    # One entry line, for the one position that IS open.
    assert len(lines) == 1, lines
    assert "repeating-linear-gradient" not in " ".join(lines), lines
    # And the waiting order is dashed where the standard puts the state:
    # on its two boxes, both of them.
    assert sum(borders) == 2, borders          # the waiting order's two
    assert len(borders) == 4, borders          # of four boxes in all


@pytest.mark.skipif(_find_chromium() is None, reason="no headless chromium")
def test_the_risk_box_reads_without_swallowing_the_live_price(tmp_path):
    """Two closed findings pull against each other: the red box was called
    invisible on a dark phone, and raising its fill put back the defect
    where it swallowed the library's live-price line. The BORDER carries
    it — same fill, twice the edge."""
    d = _chart_data(plan_chart_html(_busy_state(), _fixture_read()))
    src = plan_chart_html(_busy_state(), _fixture_read())
    # The fill rises only to the level that still lets the library's
    # dashed live-price line read through it: 0.195 swallowed it (V-31),
    # 0.13 was called invisible (V-41). 1.25x sits between them.
    # Round 15 raised it again — three voices, "remplissage quasi
    # invisible" — with the WAITING boxes taking the lift (+50%) because
    # that is what the findings name, and the open red landing at 0.1875,
    # just under the V-31 ceiling. That row stays closed.
    assert "(p.pending ? .12 : .14) * (warm ? 1.25 : 1)" in src
    assert "(warm ? 2 : 1) + 'px '" in src         # the edge did
    assert d["positions"]


@pytest.mark.skipif(_find_chromium() is None, reason="no headless chromium")
def test_no_label_is_truncated_by_its_own_box(tmp_path):
    """Round 7, filed GRAVE: "0.3R · under the 2…" and "1.5R · under the
    2…" — my own text from an hour earlier, clipped by the cell it sits
    in. `overflow:hidden` keeps a label inside its box and hides the fact
    that it no longer says anything. Measured: a label that does not fit
    is a label that lies."""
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
        clipped = page.evaluate(
            "Array.from(document.querySelectorAll('.lbl'))"
            "  .filter(e => e.scrollWidth > e.clientWidth + 1)"
            "  .map(e => e.textContent)")
        browser.close()
    assert clipped == [], clipped


@pytest.mark.skipif(_find_chromium() is None, reason="no headless chromium")
def test_every_ratio_is_printed_once_and_on_its_target(tmp_path):
    """Round 7: "ratio 0.3R du long illisible face à une boîte de stop
    disproportionnée" — a branch whose profit box is too short to hold the
    ratio is exactly the branch whose ratio matters most. The first fix
    MOVED it (inside the box when tall, onto the entry pill when not), so
    the same number lived in two different places on two charts of one
    product. A ratio prices the distance to the target: it rides the
    TARGET, always, once — on its own row, touching the target's, so the
    22-character string that V-47 saw truncated cannot come back.
    `_busy_state` carries both extremes: a 0.3R long with a squeezed
    profit box and an 8.4R short with a huge one."""
    pytest.importorskip("playwright")
    _assert_ratio_rides_its_target(
        plan_chart_html(_busy_state(), _fixture_read()))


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
        rows = page.evaluate(
            "(() => D.positions.filter(p => p.rr).map((p, i) => {"
            "  const f = document.getElementById('lwc')"
            "    .getBoundingClientRect();"
            "  const rs = Array.from(document.querySelectorAll('.lbl.pos'))"
            "    .filter(e => e.textContent.startsWith(p.rr));"
            "  const r = rs[0].getBoundingClientRect();"
            "  return {rr: p.rr, ry: r.y - f.y + r.height / 2,"
            "          yE: s.priceToCoordinate(p.entry),"
            "          yT: s.priceToCoordinate(p.drawTarget)}; }))()")
        browser.close()
    roomy = [r for r in rows if abs(r["yT"] - r["yE"]) > 60]
    assert roomy, rows                       # the fixture must exercise it
    for r in roomy:
        lo, hi = sorted((r["yE"], r["yT"]))
        assert lo <= r["ry"] <= hi, r        # between the entry and its target


def _assert_ratio_rides_its_target(html):
    labels, _, _ = _label_boxes(html)
    for pos in _chart_data(html)["positions"]:
        if not pos["rr"]:
            continue
        ratio = [lb for lb in labels if pos["rr"] in lb["t"]]
        assert len(ratio) == 1, (pos["rr"], [c["t"] for c in ratio])
        tgt = [lb for lb in labels
               if lb["plan"] and pos["target_txt"] in lb["t"]]
        assert len(tgt) == 1, (pos["target_txt"], [c["t"] for c in tgt])
        r, t = ratio[0], tgt[0]
        assert abs(r["x"] - t["x"]) < 1                  # same cell
        gap = (r["y"] - (t["y"] + t["h"]) if r["y"] > t["y"]
               else t["y"] - (r["y"] + r["h"]))
        assert 0 <= gap <= 6, (gap, r["t"], t["t"])      # adjacent, not apart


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
    # The other names its state and its price. Since the side left the
    # pill (2026-08-08) the two forms are the same text, which is the room
    # the arbitration bought back.
    other = [p for p in pills if p not in full][0]
    assert other.startswith("WAITING") and "63,000" in other
    assert "SHORT" not in other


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
    # AND each pending line stays in its OWN cell. Run to the right edge
    # they crossed every neighbour's boxes ("les lignes dashed traversent
    # les cartes voisines", round 12) — invisible to a one-card fixture,
    # where the cell IS the plan space.
    from playwright.sync_api import sync_playwright
    exe = _find_chromium()
    with sync_playwright() as p:
        kwargs = {"args": ["--no-sandbox", "--disable-gpu"]}
        if exe:
            kwargs["executable_path"] = exe
        browser = p.chromium.launch(**kwargs)
        page = browser.new_page(viewport={"width": 1080, "height": 720})
        page.set_content(html, wait_until="load")
        page.wait_for_timeout(400)
        lines = page.evaluate(
            "(() => {const f = document.getElementById('lwc')"
            "  .getBoundingClientRect();"
            " const w = chart.timeScale().width(), n = D.positions.length;"
            " const cell = (w - (w * 0.68 + 4) - 6) / n;"
            " return Array.from(document.querySelectorAll('.entryline'))"
            "   .map(e => {const r = e.getBoundingClientRect();"
            "     const i = Number(e.dataset.pos);"
            "     return {i, pending: D.positions[i].pending,"
            "             x: r.x - f.x, right: r.right - f.x,"
            "             lo: w * 0.68 + 4 + i * cell,"
            "             hi: w * 0.68 + 4 + (i + 1) * cell}; }); })()")
        browser.close()
    for ln in lines:
        if ln["pending"]:
            assert ln["x"] >= ln["lo"] - 1 and ln["right"] <= ln["hi"] + 1, ln


@pytest.mark.skipif(_find_chromium() is None, reason="no headless chromium")
def test_a_sub_minimum_ratio_is_not_red_inside_a_green_box(tmp_path):
    """Round 11: "label rouge « 0.3R · below 2R » placé dans la boîte
    verte du long, couleur contradictoire" — caused by moving the ratio
    INSIDE the profit box. It warns in amber, the caution channel this
    chart already uses, not in the loss colour."""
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
        colour = page.evaluate(
            "(() => {const e = Array.from("
            "  document.querySelectorAll('.lbl.pos'))"
            "  .find(x => x.textContent.includes('below 2R'));"
            " return e && getComputedStyle(e).color; })()")
        browser.close()
    assert colour, "the fixture must carry a sub-2R branch"
    r, g, b = [int(v) for v in colour[4:-1].split(",")]
    assert not (r > 200 and g < 130 and b < 130), colour   # not the loss red
    assert r > 180 and 130 < g < 200 and b < 130, colour   # amber


@pytest.mark.skipif(_find_chromium() is None, reason="no headless chromium")
def test_a_clipped_box_does_not_pretend_its_edge_is_the_target(tmp_path):
    """Round 12: "boîte +15.8R tronquée : cible 57,759 hors cadre, le bas
    de boîte se lit comme la cible". A leg that runs off the frame stops
    at the pane, and a closed border there is a lie about where the target
    is. The clipped side has no border — an open edge is what "it
    continues past here" looks like."""
    pytest.importorskip("playwright")
    from playwright.sync_api import sync_playwright
    read = _fixture_read()
    for lv in read.levels:
        if lv.direction == "down":
            lv.first_target.value = 41000.0        # far below the frame
    html = plan_chart_html(_busy_state(), read)
    exe = _find_chromium()
    with sync_playwright() as p:
        kwargs = {"args": ["--no-sandbox", "--disable-gpu"]}
        if exe:
            kwargs["executable_path"] = exe
        browser = p.chromium.launch(**kwargs)
        page = browser.new_page(viewport={"width": 1080, "height": 720})
        page.set_content(html, wait_until="load")
        page.wait_for_timeout(400)
        sides = page.evaluate(
            "(() => {const i = D.positions.findIndex(p => p.clipped);"
            " return Array.from(document.querySelectorAll('div.pos:not(.lbl)'))"
            "   .filter(e => e.dataset.pos === String(i))"
            "   .map(e => {const c = getComputedStyle(e);"
            "     return [c.borderTopWidth, c.borderBottomWidth,"
            "             c.borderTopColor.includes('67, 197, 138')"
            "             || c.borderBottomColor.includes('67, 197, 138')];"
            "   }); })()")
        browser.close()
    green = [s for s in sides if s[2]]
    assert green, sides                            # the profit box was found
    # the short's target is BELOW: its bottom edge is the clipped one
    assert green[0][1] == "0px", green
    assert green[0][0] != "0px", green             # the entry edge stays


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
    from playwright.sync_api import sync_playwright
    html = plan_chart_html(
        _fixture_state_with_candles(), _fixture_read(), variant="agent",
        filled=[{"direction": "long", "entry": 64800.0, "target": 66000.0,
                 "stop": 64000.0}])
    exe = _find_chromium()
    with sync_playwright() as p:
        kwargs = {"args": ["--no-sandbox", "--disable-gpu"]}
        if exe:
            kwargs["executable_path"] = exe
        browser = p.chromium.launch(**kwargs)
        page = browser.new_page(viewport={"width": 1080, "height": 720})
        page.set_content(html, wait_until="load")
        page.wait_for_timeout(400)
        colour = page.evaluate(
            "(() => {const e = Array.from(document.querySelectorAll('span'))"
            "  .find(x => /^\\s*·\\s*-\\d/.test(x.textContent));"
            " return e && getComputedStyle(e).color; })()")
        browser.close()
    assert colour, "the fixture must carry a losing position"
    r, g, b = [int(v) for v in colour[4:-1].split(",")]
    assert r > g and r > b, colour          # a loss is not green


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
    from playwright.sync_api import sync_playwright
    html = plan_chart_html(
        _fixture_state_with_candles(), _fixture_read(), variant="agent",
        filled=[{"direction": "long", "entry": 64200.0, "target": 65000.0,
                 "stop": 63800.0, "waiting": True}])
    exe = _find_chromium()
    with sync_playwright() as p:
        kwargs = {"args": ["--no-sandbox", "--disable-gpu"]}
        if exe:
            kwargs["executable_path"] = exe
        browser = p.chromium.launch(**kwargs)
        page = browser.new_page(viewport={"width": 1080, "height": 720})
        page.set_content(html, wait_until="load")
        page.wait_for_timeout(400)
        geo = page.evaluate(
            "(() => {"
            "  const f = document.getElementById('lwc')"
            "    .getBoundingClientRect();"
            "  const e = document.querySelector('.entrypill')"
            "    .getBoundingClientRect();"
            "  return {ey: e.y - f.y, eh: e.height, ex: e.x - f.x,"
            "          entry: s.priceToCoordinate(D.positions[0].entry),"
            "          lines: document.querySelectorAll('.entryline').length,"
            "          planx: chart.timeScale().width() * 0.68}; })()")
        browser.close()
    # a waiting order draws no line — its entry is the boxes' shared edge
    assert geo["lines"] == 0, geo
    # and the pill sits ON that level
    assert abs((geo["ey"] + geo["eh"] / 2) - geo["entry"]) <= 2, geo
    # and inside the plan space, so it cannot cover the last candles
    assert geo["ex"] >= geo["planx"] - 1, geo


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
