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


def test_html_carries_the_full_plan_geometry():
    html = plan_chart_html(_fixture_state_with_candles(), _fixture_read())
    assert html is not None
    # Trader vocabulary: side + effective grade on triggers, TP/SL labels
    # (the axis chip carries the exact price), merged shared stop.
    # V-11: the price used to live on the axis chip, and taking the chips
    # away took it with them — "prix absents sur les étiquettes de
    # triggers" landed in the very next review. It rides the TITLE now.
    assert '"title": "LONG 65,450"' in html
    assert '"title": "SHORT 63,700"' in html
    # TP/SL: no axis chip (mobile de-clutter, 2026-08-05) — the in-chart
    # title carries the price instead; triggers keep their axis chip.
    # The ROLE rides the label as a glyph: line style alone could not
    # separate a short's target from a short's stop (both thin, both
    # broken, both red — "TP short 62,229 peut se lire comme un stop",
    # round 4, on two charts).
    assert '"title": "\u25ce TP long 66,000"' in html and "TP short" in html
    assert '"title": "\u2715 SL both 64,100"' in html
    assert '"title": "\u2715 SL long' not in html   # the two stops merged
    assert '"axis": false' in html and '"axis": true' in html
    assert "No-trade zone 63,700–65,450" in html
    # The zone is shaded as a band, not only named in the header.
    assert '"zone": [63700.0, 65450.0]' in html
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
    html = plan_chart_html(_busy_state(), _fixture_read())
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


# --- Product split: two charts, two products (2026-08-06) -----------------
def test_brief_variant_carries_structure_and_no_positions():
    """The brief chart answers 'where are we and why does this level
    matter' — deterministic structure, no book."""
    state = _fixture_state_with_candles()
    state["structure"]["avwap_low_usd"] = 64050.0
    html = plan_chart_html(state, _fixture_read(),
                           filled=[{"direction": "long", "entry": 64200}],
                           variant="brief")
    assert '"va"' in html                      # weekly value area outline
    assert '"title": "AVWAP"' in html          # nearest anchored vwap, named
    assert "IN long" not in html               # positions are the other product


def test_agent_variant_carries_the_book_and_no_structure():
    state = _fixture_state_with_candles()
    state["structure"]["avwap_low_usd"] = 64050.0
    html = plan_chart_html(state, _fixture_read(),
                           filled=[{"direction": "long", "entry": 64200}],
                           variant="agent")
    assert "IN long" in html
    assert '"title": "AVWAP"' not in html  # (the JS comment mentions it)
    assert '"va": null' in html


def test_value_area_is_skipped_when_it_duplicates_the_no_trade_zone():
    """No clutter rule: when the triggers ARE the value-area edges, the
    band would be drawn twice."""
    state = _fixture_state_with_candles()
    read = _fixture_read()
    state["structure"]["vp_week"] = {
        "val": float(min(lv.trigger.value for lv in read.levels)),
        "vah": float(max(lv.trigger.value for lv in read.levels)),
        "poc": 64100}
    html = plan_chart_html(state, read, variant="brief")
    assert '"va": null' in html


# --- V-02/03/06/07: what the reader's eye lands on ------------------------
def _chart_data(html: str) -> dict:
    import json as _json
    body = html.split("const D = ", 1)[1].split(";\n", 1)[0]
    return _json.loads(body)


def test_the_current_price_is_the_librarys_own_axis_tag():
    """V-02 asked for a current-price marker on the price scale; the
    round-3 review asked for it again on one chart and called my
    hand-drawn substitute redundant on another. Both are answered by the
    standard: the library's last-value line + scale tag, which was off
    only because its chip collided with the trigger chips — and there are
    no trigger chips left. No hand-drawn spot line, so it can neither
    double another line nor add a label to the pile."""
    html = plan_chart_html(_busy_state(), _fixture_read())
    spot = _busy_state()["structure"]["spot_usd"]
    assert "lastValueVisible: true" in html and "priceLineVisible: true" in html
    d = _chart_data(html)
    lines = d["lines"] + d.get("offscale", [])
    assert not [l for l in lines if l["title"].startswith("spot")], lines
    # and the exact spot still reaches the reader, in the header
    assert f"spot {spot:,.0f}" in html


def test_structure_is_visually_subordinate_to_the_plan():
    """V-03 + V-07. Vincent's ruling: the number of lines is not the point,
    reader UX is. So context must not compete with the decision — one
    neutral grey, thin, against the plan's saturated green and red."""
    from openinterests.renderers.plan_chart import STRUCTURE_COLOR
    d = _chart_data(plan_chart_html(_busy_state(), _fixture_read()))
    lines = d["lines"] + d.get("offscale", [])
    struct = [l for l in lines if l["color"] == STRUCTURE_COLOR]
    plan = [l for l in lines if l["color"] != STRUCTURE_COLOR
            and l["title"] != "spot" and not l["title"].startswith("spot ")]
    assert struct, "the structure lines vanished"
    # disjoint palettes, and the plan owns every axis chip
    assert not ({l["color"] for l in struct} & {l["color"] for l in plan})
    assert all(not l.get("axis") for l in struct)
    assert max(l["width"] for l in struct) <= min(l["width"] for l in plan)


def test_the_footer_is_not_the_smallest_text_on_the_chart():
    """V-06: it carries the candle rule — the one line that decides whether
    a wick counts — and it was the smallest thing on a phone screen."""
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


def test_two_plan_levels_at_one_price_both_get_named():
    """The long's stop IS the short's trigger on a range plan. Merging them
    into one badge ("SHORT · C · SL long") read as ambiguous — two opposite
    roles in one red box. They are two labels now, and the placement pass
    keeps them apart; `test_no_two_chart_labels_overlap` proves it."""
    read = _fixture_read()
    ups = [lv for lv in read.levels if lv.direction == "up"]
    dns = [lv for lv in read.levels if lv.direction == "down"]
    ups[0].invalidation.value = dns[0].trigger.value
    d = _chart_data(plan_chart_html(_busy_state(), read))
    at = [l for l in d["lines"] + d.get("offscale", [])
          if l["price"] == float(dns[0].trigger.value)]
    titles = " ".join(l["title"] for l in at)
    assert "SHORT" in titles and "SL" in titles, at
    assert len({l["color"] for l in at}) == len(at)   # distinct colours


@pytest.mark.skipif(_find_chromium() is None, reason="no headless chromium")
def test_no_label_runs_over_the_price_scale(tmp_path):
    """`right:6px` positions against the WIDGET, which includes the price
    scale — that is how "les étiquettes de droite masquent l'échelle de
    prix" appeared the same day the placement was rewritten."""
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
        plot = page.evaluate("chart.timeScale().width()")
        boxes = page.evaluate(
            "Array.from(document.querySelectorAll('.lbl')).map(e => {"
            "  const r = e.getBoundingClientRect();"
            "  const p = document.getElementById('lwc').getBoundingClientRect();"
            "  return {t: e.textContent, right: r.right - p.left}; })")
        browser.close()
    assert boxes
    for b in boxes:
        assert b["right"] <= plot + 1, (b, plot)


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
            "          off: e.classList.contains('off')}; }); })()")
        plot = page.evaluate("chart.timeScale().width()")
        browser.close()
    return out, plot


@pytest.mark.skipif(_find_chromium() is None, reason="no headless chromium")
def test_every_label_reads_down_one_column(tmp_path):
    """"Étiquettes réparties sans cohérence, lecture en zigzag". One
    column, and the RIGHT one: that is where a trader's eye already goes
    for a price — the scale is there, the last candle is there, and it is
    where TradingView puts its own line labels. The left column tried the
    opposite and came back as "empilement de six étiquettes par-dessus les
    bougies"."""
    pytest.importorskip("playwright")
    boxes, plot = _label_boxes(plan_chart_html(_busy_state(), _fixture_read()))
    assert len(boxes) >= 4, boxes
    rights = {round(b["right"]) for b in boxes}
    assert len(rights) == 1, sorted(rights)
    assert max(rights) <= plot + 1, (rights, plot)   # never over the scale


@pytest.mark.skipif(_find_chromium() is None, reason="no headless chromium")
def test_no_label_is_printed_away_from_its_own_line(tmp_path):
    """The round-3 review found "SL short 63,700" printed against the
    63,300 line and "spot 1,903.55" against 1,882.5. That is not a
    cosmetic defect — a reader who trusts the picture puts the stop at the
    wrong price. It came from resolving collisions by pushing a label
    down until it found room. Collisions merge now; nothing moves."""
    pytest.importorskip("playwright")
    read = _fixture_read()
    # Force the case the review actually caught: the long's stop AT the
    # short's trigger, so two labels compete for one pixel row and the old
    # pass would have pushed one of them onto a different line.
    ups = [lv for lv in read.levels if lv.direction == "up"]
    dns = [lv for lv in read.levels if lv.direction == "down"]
    ups[0].invalidation.value = dns[0].trigger.value
    boxes, _ = _label_boxes(plan_chart_html(_busy_state(), read))
    on_scale = [b for b in boxes if not b["off"]]
    assert on_scale
    merged = 0
    for b in on_scale:
        assert b["lines"], b            # every label names the price(s) it is for
        merged += len(b["lines"]) > 1
        # The y comes from the browser; the expected y is recomputed from
        # the price by the chart itself — no arithmetic of mine in between.
        for y in b["lines"]:
            assert y is not None and abs((b["y"] + b["h"] / 2) - y) <= 22, b
    assert merged >= 1, "the two-roles-at-one-price case did not arise"


def test_the_no_trade_band_draws_no_border_of_its_own():
    """"Trigger LONG confondu avec le bord orange de la zone" — reported
    on all four charts of round 3, and no wonder: the band's edges ARE the
    two triggers, same prices by construction, so each border painted a
    second line on top of a trigger. The coloured trigger lines are the
    edges; the fill is hatched so the zone still reads without the flat
    tint that darkened the candles inside it."""
    html = plan_chart_html(_busy_state(), _fixture_read())
    band = html.split("const band =", 1)[1].split("lwc.appendChild(band)", 1)[0]
    assert "border-top" not in band and "border-bottom" not in band
    assert "repeating-linear-gradient" in band
    d = _chart_data(html)
    edges = {l["price"] for l in d["lines"] if l["title"].startswith(("LONG",
                                                                     "SHORT"))}
    assert set(d["zone"]) <= edges, (d["zone"], edges)


@pytest.mark.skipif(_find_chromium() is None, reason="no headless chromium")
def test_structure_appears_named_or_not_at_all(tmp_path):
    """A context label yields its row to the plan and to the price tag —
    and takes its LINE with it. An unnamed dotted line is not context, it
    is clutter: "le label AVWAP flotte sans ligne évidente" cuts both
    ways. Structure is named or absent, never a mystery line."""
    pytest.importorskip("playwright")
    from openinterests.renderers.plan_chart import STRUCTURE_COLOR
    state = _busy_state()
    # Park the AVWAP right on the last close, where the library paints its
    # own price tag: the label must yield, and the line must go with it.
    state["structure"]["avwap_low_usd"] = state["structure"]["spot_usd"]
    state["structure"]["avwap_high_usd"] = state["structure"]["spot_usd"]
    html = plan_chart_html(state, _fixture_read())
    assert '"title": "AVWAP"' in html          # it was offered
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
        labels = page.evaluate(
            "Array.from(document.querySelectorAll('.lbl')).map(e => e.textContent)")
        still_drawn = page.evaluate("drawn.size")
        offered = page.evaluate("near.length")
        browser.close()
    assert "AVWAP" not in labels, labels       # it yielded
    assert still_drawn == offered - 1          # and its line went with it
