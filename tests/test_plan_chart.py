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
    assert '"title": "LONG' in html and '"title": "SHORT' in html
    # TP/SL: no axis chip (mobile de-clutter, 2026-08-05) — the in-chart
    # title carries the price instead; triggers keep their axis chip.
    assert "TP long 66,000" in html and "TP short" in html
    assert "SL both 64,100" in html and "SL long" not in html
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
    assert '"side": "left"' in html            # structure hugs the left edge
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
