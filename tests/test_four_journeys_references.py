"""THE FOUR JOURNEYS' STATES WITHOUT A VALIDATED REFERENCE, PINNED AS CANDIDATES (review of the four journeys relayed by
Vincent, 2026-10-29): each visible text no earlier validation covers — a limit's placing after Confirm, an order
resting (A, and C after its trigger), C part filled then filled, the wait pages before a decision, Positions with its
orders, the desk's headers — played on the four journeys' test scene (`tests/journey_scene.py`) and pinned in
`tests/fixtures/momentum/journeys/` by their sha256 under « candidate »: Vincent validates them all at once; until
then none is a validated reference. C's fills are scene events, never a real one."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from tests.journey_scene import JourneyScene
from tests.test_parcours_common import pinned
from tests.test_wiring_frontier import sdk_types  # noqa: F401 - fixture

HERE = Path(__file__).parent / "fixtures" / "momentum" / "journeys"
FOLDER = "../momentum/journeys"                     # `pinned` writes under tests/fixtures/strategies/<folder>


def _card(js, coin, *, trader=False):
    """`coin`'s message now: the approval service's card (edited in place) or the trader's cycle message."""
    if trader:
        return next(t for t in reversed(js.s.tn.sent) if f" {coin} · " in t)
    return next(m["text"] for m in js.sc.double.envoyes.values()
                if f" {coin} · " in m["text"] and "Confirm #" not in m["text"] and "Markets ›" not in m["text"])


@pytest.fixture
def played(tmp_path, sdk_types):
    """The four journeys walked once, every state kept as it shows."""
    js, out = JourneyScene(tmp_path), {}
    d, ids = js.desk, js.ids
    files = lambda: {k: v for k, v in __import__("openinterests.research.momentum_breakout.pages", fromlist=["x"])  # noqa: E731
                     .render_live(js.sc.root, __import__("openinterests.research.momentum_breakout.pages", fromlist=["x"])
                                  .load_fiches(js.sc.root), rendered_ms=js.sc.t * 1000, approval_dir=js.sc.approval).items()}
    site = files()
    from openinterests.research.momentum_breakout import ui
    page = lambda key: site[ui.file_of(ui.wait_href(ids[key])) if ui.file_of(ui.wait_href(ids[key])) in site  # noqa: E731
                            else ui.wait_href(ids[key]).strip("/") + "/index.html"]
    out["journeys-wait-page-b.html"] = page("B")
    out["journeys-wait-page-c.html"] = page("C")
    heads = {}
    for key in ("A", "B", "C"):
        assert d.press(ids[key], "approve")["ok"]
        assert d.press(ids[key], "confirm", quote_at=d.state(ids[key])["quote"]["id"])["ok"]
        heads[key] = d.state(ids[key])["head"]
    out["journeys-decided-a.html"] = _card(js, "COINB")
    js.cycle(2)
    heads["A resting"] = d.state(ids["A"])["head"]
    out["journeys-cycle-resting-a.html"] = _card(js, "COINB", trader=True)
    js.trigger()
    heads["C resting"] = d.state(ids["C"])["head"]
    out["journeys-cycle-resting-c.html"] = _card(js, "COINC", trader=True)
    out["journeys-positions-orders.html"] = files()["portfolio/index.html"]
    js.fill("C", 100)
    out["journeys-cycle-partly-filled-c.html"] = _card(js, "COINC", trader=True)
    js.fill("C", 212)
    out["journeys-cycle-position-open-c.html"] = _card(js, "COINC", trader=True)
    out["journeys-desk-heads.html"] = json.dumps(heads, indent=1, ensure_ascii=False)
    return out


def test_each_state_reads_as_its_candidate(played):
    for name, text in played.items():
        pinned(name, text, FOLDER)
    manifest = json.loads((HERE / "VALIDATED.json").read_text())
    assert sorted(f"{k}.html" for k in {**manifest["states"], **(manifest.get("candidate") or {}).get("states", {})}) == sorted(played)


def test_c_is_placed_at_its_trigger_rests_then_fills_in_two_parts(played):
    """C's own journey after its trigger, in its own words: resting on the book, part filled, then a position."""
    assert "Order resting" in played["journeys-cycle-resting-c.html"]
    assert "Partly filled" in played["journeys-cycle-partly-filled-c.html"] and "100 COINC" in played["journeys-cycle-partly-filled-c.html"]
    assert "Position open" in played["journeys-cycle-position-open-c.html"] and "312 COINC" in played["journeys-cycle-position-open-c.html"]
    heads = json.loads(played["journeys-desk-heads.html"])
    assert "Limit being placed" in heads["A"] and "Order resting" in heads["A resting"] and "Order resting" in heads["C resting"]


def test_no_state_changes_without_vincent_s_validation():
    """Nothing here is validated yet: every state a CANDIDATE, until Vincent's grouped decision moves it to « states »."""
    manifest = json.loads((HERE / "VALIDATED.json").read_text())
    got = {p.stem: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(HERE.glob("*.html"))}
    assert got == dict(manifest["states"], **(manifest.get("candidate") or {}).get("states", {}))


def test_c_reads_its_fixed_threshold_from_its_wait_to_its_fill_on_real_scene_candles(tmp_path, sdk_types):
    """Vincent's review (2026-10-29): C waited on a fixed threshold yet its Why said « 6-candle high », and no 1H candle
    showed the close it waited for. Its Why now names B; its 1H candles stay under 3.50 until the trigger's close above
    it, and its order and fills sit in the candle forming then, which reaches the limit."""
    from openinterests.research.momentum_breakout import pages
    from openinterests.research.strategies import trade_top
    js = JourneyScene(tmp_path)
    d, ids = js.desk, js.ids
    below = js.hourly("COINC")
    assert below and all(float(k["h"]) < 3.5 for k in below)                     # nothing crossed before its trigger
    assert d.press(ids["C"], "approve")["ok"]
    assert d.press(ids["C"], "confirm", quote_at=d.state(ids["C"])["quote"]["id"])["ok"]
    js.trigger()
    ks = {k["t"]: k for k in js.hourly("COINC")}
    crossing = ks[js.triggered_ms - 3_600_000]
    assert float(crossing["c"]) > 3.5 and all(float(k["c"]) < 3.5 for t, k in ks.items() if t < js.triggered_ms - 3_600_000)
    js.fill("C", 100)
    js.fill("C", 212)
    forming = ks_now = {k["t"]: k for k in js.hourly("COINC")}[js.sc.t * 1000 // 3_600_000 * 3_600_000]
    assert float(forming["l"]) <= 3.5 <= float(forming["h"])                     # its fills on a real candle
    files = pages.render_live(js.sc.root, pages.load_fiches(js.sc.root), rendered_ms=js.sc.t * 1000,
                              approval_dir=js.sc.approval, top=trade_top.tops)
    page = next(v for k, v in files.items() if 'data-coin="COINC"' in v and "Entry · 1H" in v)
    assert "Close above B" in page and "6-candle high" not in page
    assert ks_now
