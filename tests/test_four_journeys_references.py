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
    out["journeys-wait-page-b.html"] = site["wait/fade-coina-cfgb-w/index.html"]
    out["journeys-wait-page-c.html"] = site["wait/fade-coinc-cfgc-w/index.html"]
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
    out["journeys-positions-orders.html"] = files()["positions.html"]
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
    assert sorted(f"{k}.html" for k in {**manifest["states"], **manifest["candidate"]["states"]}) == sorted(played)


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
    assert got == dict(manifest["states"], **manifest["candidate"]["states"])
