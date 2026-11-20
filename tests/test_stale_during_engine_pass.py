"""« NOT TAKEABLE · STALE DATA » DURING A NORMAL ENGINE PASS (production copy, 2026-10-15: the strategies engine took
08:00:05 → 08:11 after the 4h close, and every recommendation page refused meanwhile, the new candle not judged yet).

The engine writes a « pass in progress » marker for close C when its pass starts and removes it once the close is
recorded in closes.jsonl. The page tolerates data of the PREVIOUS close only while ALL hold: a marker for the current
close, started after that close, and now < close + 20 min. Otherwise — no marker, past the bound (a failed pass, its
retries included, leaves its marker and is caught by the bound), a marker of an older close, data older than one
close — « Not takeable · stale data » exactly as before. The desk and the trader keep all their own checks."""
from __future__ import annotations

import json
import re

from openinterests.research.momentum_breakout import chart
from openinterests.app import market_page as market, ui
from openinterests.research.strategies import engine, trade_top
from tests.test_trade_page_signal import H4, NOW, TTTTT, io

C = NOW // H4 * H4                                          # the current close, 13 Oct 12:00 UTC
PREV = C - H4
MIN = 60_000
CAP = {"t_ms": C + 5 * MIN, "ctx": {"IO": ["6700000", "0.16493", "0.165", "0.000013", "2880000"]},
       "prev_day": {"IO": "0.1749"}}


def _scene(tmp_path, *, data_close=PREV):
    """The page's data as the previous pass left it: the kept candles and the rules read at `data_close`."""
    (tmp_path / "strategies" / "ttttt").mkdir(parents=True, exist_ok=True)
    (tmp_path / "strategies" / "ttttt" / "v4.json").write_text(json.dumps(TTTTT))
    bars = [{"t": data_close - (30 - i) * H4, "o": "0.16", "h": "0.17", "l": "0.15", "c": "0.165"} for i in range(30)]
    chart.save_candles(tmp_path, {"IO": bars}, close_ms=data_close)
    (tmp_path / engine.DIR).mkdir(parents=True, exist_ok=True)
    (tmp_path / engine.DIR / engine.NOW_FILE).write_text(json.dumps({"close_ms": data_close, "recs": {}}))
    f = io()
    f["strategy"] = {"id": "ttttt", "name": "Ttttt", "version": 4}
    #: a card number (Vincent, 2026-10-16: NO MARKET PAGE) — the content `plan_view` builds does not read it
    f["approval"] = {"intention_id": "t", "number": 1}
    return f


def _stale(tmp_path, f, now_ms):
    return trade_top.tops(tmp_path, [f], now_ms=now_ms, capture=CAP)[f["plan_id"]]["stale_ms"]


def _status(tmp_path, f, now_ms):
    tops = trade_top.tops(tmp_path, [f], now_ms=now_ms, capture=CAP)
    page = market.pages([f], root=tmp_path, capture=CAP, marks={"IO": "0.165"}, scan=None, now_ms=now_ms,
                        tops=tops)[ui.file_of(ui.trade_href(f["instrument"], 1))]
    return re.search(r'<b id="oistatus"[^>]*data-block="([^"]*)"', page).group(1)


def test_tolerated_during_a_fresh_pass(tmp_path):
    f = _scene(tmp_path)
    assert _stale(tmp_path, f, C + 8 * MIN) == PREV                          # before: stale, the pass not started
    engine.begin_pass(tmp_path, now_ms=C + 5)
    assert engine.pass_running(tmp_path, now_ms=C + 8 * MIN) is True
    assert _stale(tmp_path, f, C + 8 * MIN) is None
    assert _status(tmp_path, f, C + 8 * MIN) == ""                          # no « stale data » of the page's own
    assert _stale(tmp_path, f, C + 20 * MIN - 1) is None


def test_refused_after_the_bound_with_a_running_marker(tmp_path):
    """A failed pass (OnFailure) or one still running leaves its marker: the bound refuses again, never extended —
    a retry rewrites the marker, the bound stays the close's."""
    f = _scene(tmp_path)
    engine.begin_pass(tmp_path, now_ms=C + 5)
    engine.begin_pass(tmp_path, now_ms=C + 19 * MIN)                        # a retry, later
    assert _stale(tmp_path, f, C + 20 * MIN) == PREV
    assert _status(tmp_path, f, C + 25 * MIN).startswith("stale data · ")


def test_refused_with_no_marker(tmp_path):
    f = _scene(tmp_path)
    assert _stale(tmp_path, f, C + 8 * MIN) == PREV
    assert _status(tmp_path, f, C + 8 * MIN).startswith("stale data · ")


def test_refused_when_the_data_is_older_than_one_close(tmp_path):
    f = _scene(tmp_path, data_close=PREV - H4)
    engine.begin_pass(tmp_path, now_ms=C + 5)
    assert _stale(tmp_path, f, C + 8 * MIN) == PREV - H4


def test_a_marker_of_an_older_close_never_helps(tmp_path):
    f = _scene(tmp_path)
    engine.begin_pass(tmp_path, now_ms=PREV + 5)                            # the previous close's pass never ended
    assert engine.pass_running(tmp_path, now_ms=C + 8 * MIN) is False
    assert _stale(tmp_path, f, C + 8 * MIN) == PREV


def test_a_marker_started_before_its_close_never_helps(tmp_path):
    f = _scene(tmp_path)
    (tmp_path / engine.DIR / engine.PASS_MARKER).write_text(json.dumps({"close_ms": C, "started_ms": C - 1}))
    assert _stale(tmp_path, f, C + 8 * MIN) == PREV


def test_a_close_recorded_ends_the_tolerance(tmp_path):
    f = _scene(tmp_path)
    engine.begin_pass(tmp_path, now_ms=C + 5)
    engine._note_close(tmp_path, {"close_ms": C, "status": "done"})
    assert engine.pass_running(tmp_path, now_ms=C + 8 * MIN) is False
    assert _stale(tmp_path, f, C + 8 * MIN) == PREV


def test_the_pass_writes_its_marker_then_removes_it_with_the_close_recorded(tmp_path, monkeypatch):
    seen = []
    monkeypatch.setattr(engine, "watch", lambda root, **_: seen.append(engine.pass_running(root, now_ms=C + MIN)))
    monkeypatch.setattr(engine, "recheck", lambda *a, **k: None)
    monkeypatch.setattr(engine, "active_documents", lambda root: [])
    monkeypatch.setattr(engine, "observed_documents", lambda root: [])
    out = engine.pass_close(tmp_path, now_ms=C + MIN, read=None, contexts=None)
    assert out["status"] == "done" and seen == [True]                        # marked while the pass runs
    assert not (tmp_path / engine.DIR / engine.PASS_MARKER).exists()
    assert [c["close_ms"] for c in engine.closes(tmp_path)] == [C]


def test_a_failed_pass_leaves_its_marker_for_the_bound(tmp_path, monkeypatch):
    def boom(root, **_):
        raise RuntimeError("the pass fails")
    monkeypatch.setattr(engine, "watch", boom)
    try:
        engine.pass_close(tmp_path, now_ms=C + MIN, read=None, contexts=None)
    except RuntimeError:
        pass
    assert engine.pass_running(tmp_path, now_ms=C + 2 * MIN) is True        # still within the bound
    assert engine.pass_running(tmp_path, now_ms=C + engine.PASS_BOUND_MS) is False


def test_a_skipped_close_writes_no_marker(tmp_path):
    engine._note_close(tmp_path, {"close_ms": C, "status": "done"})
    engine.begin_pass(tmp_path, now_ms=C + MIN)
    assert not (tmp_path / engine.DIR / engine.PASS_MARKER).exists()


def test_an_unreadable_marker_never_helps(tmp_path):
    (tmp_path / engine.DIR).mkdir(parents=True)
    (tmp_path / engine.DIR / engine.PASS_MARKER).write_text("{half")
    assert engine.pass_running(tmp_path, now_ms=C + MIN) is False
