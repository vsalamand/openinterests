"""The real-data smoke — the only check that does not drive fakes.

Its INVARIANTS are testable here with synthetic broken states; what cannot
be tested here is the data itself, which is the whole point of running it
on the VPS against the live market.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("smoke", REPO / "deploy" / "smoke.py")
smoke = importlib.util.module_from_spec(spec)
spec.loader.exec_module(smoke)


def _run(state):
    smoke.fails.clear()
    smoke.checked = 0
    smoke.state_invariants(state, "BTC")
    return list(smoke.fails)


def test_a_clean_state_passes_every_invariant():
    assert _run({
        "structure": {"spot_usd": 64000.0,
                      "vp_session": {"val": 63800.0, "vah": 64200.0}},
        "orderbook": {"bid_walls": [{"price": 63900.0}],
                      "ask_walls": [{"price": 64100.0}]},
        "liquidations_hl": {"long_zones": [{"px": 61000.0}]},
        "macro": {"events": "Aug 07 12:30 UTC Claims", "next_event_ts": 1},
    }) == []


def test_the_shapes_that_reached_the_reader_through_a_green_suite():
    """Each of these shipped: a price on both sides of the book, a session
    value area with no width, a liquidation zone 70% away, a populated
    calendar with no structured next event."""
    broken = _run({
        "structure": {"spot_usd": 64000.0,
                      "vp_session": {"val": 64000.0, "vah": 64000.0}},
        "orderbook": {"bid_walls": [{"price": 64000.0}],
                      "ask_walls": [{"price": 64000.0}]},
        "liquidations_hl": {"long_zones": [{"px": 19686.0}]},
        "macro": {"events": "Aug 07 12:30 UTC Claims"},
    })
    assert len(broken) == 4, broken


def test_a_wall_the_appendix_cannot_show_is_a_finding():
    """The table carries three per side; a fourth the prose could cite
    would be unverifiable — the shape that made a real number read as
    invented."""
    fails = _run({
        "structure": {"spot_usd": 64000.0},
        "orderbook": {"ask_walls": [{"price": 64100.0 + i} for i in range(4)]},
    })
    assert any("beyond the three" in f for f in fails), fails


def test_a_missing_spot_stops_the_run_rather_than_cascading():
    fails = _run({"structure": {}})
    assert fails == ["BTC: spot present"]


# ------------------------------------------------- the intraday lab

def _lab(tmp_path, monkeypatch, *, cards=None, pool=True, caches=None,
         now=1_786_500_000):
    """Drive `lab_invariants` against a synthetic data directory.

    The invariants are testable here; what is NOT testable here is the
    live tape, which is exactly why this runs on the VPS every morning.
    """
    import json
    (tmp_path / "data").mkdir(exist_ok=True)
    for asset, rows in (caches or {}).items():
        (tmp_path / "data" / f"scan_5m_{asset}.jsonl").write_text(
            "\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    (tmp_path / "data" / "filtered_cards.jsonl").write_text(
        "\n".join(json.dumps(c) for c in (cards or [])) + "\n"
        if cards else "", encoding="utf-8")
    if pool:
        (tmp_path / "data" / "idea_pool.jsonl").write_text(
            json.dumps({"id": "x", "captured": "2026-08-13"}) + "\n",
            encoding="utf-8")
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "scan_for_smoke", REPO / "scripts" / "intraday_scan.py")
    scan = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(scan)
    monkeypatch.setattr(scan, "ASSETS", tuple(caches or {"BTC": []}))
    smoke.fails.clear()
    smoke.checked = 0
    try:
        smoke.lab_invariants(now, data_dir=tmp_path / "data", scan=scan)
    except Exception as e:  # noqa: BLE001
        smoke.fails.append(f"crashed: {type(e).__name__}: {e}")
    return list(smoke.fails)


def _card(ruleset="intraday-2.6", ctx=None):
    return {"event": "emitted",
            "card": {"card_id": "a", "asset": "BTC", "ruleset": ruleset,
                     "context": ctx if ctx is not None else
                     {"arm": "raw", "family": "t3_capitulation",
                      "strict": True, "aperture": 0.3}}}


def test_a_missing_instrument_cache_is_a_failure(tmp_path, monkeypatch):
    """The HYPE defect. A missing file looks like nothing at all, which
    is exactly why it survived a fully green suite for two days — the
    instrument was declared and never fetched."""
    fails = _lab(tmp_path, monkeypatch, cards=[_card()], caches={})
    assert any("5m cache" in f for f in fails)


def test_a_stale_cache_is_a_failure(tmp_path, monkeypatch):
    """The scan fires every five minutes, so ninety minutes of silence
    is eighteen missed passes and cannot be a blip."""
    now = 1_786_500_000
    old = [{"t": now - 3 * 3600, "o": 1, "h": 1, "l": 1, "c": 1, "v": 1}]
    fails = _lab(tmp_path, monkeypatch, cards=[_card()],
                 caches={"BTC": old}, now=now)
    assert any("fresh" in f for f in fails)


def test_a_card_missing_a_sliced_field_is_a_failure(tmp_path, monkeypatch):
    """Not cosmetic: the R chain, the selection census and the
    aperture's response curve each go blind on exactly one of these —
    silently, while still printing a number."""
    fails = _lab(tmp_path, monkeypatch,
                 cards=[_card(ctx={"arm": "raw", "family": "t3"})],
                 caches={})
    assert any("sliced field" in f for f in fails)


def test_the_null_arm_is_exempt_from_the_scoring_fields(tmp_path, monkeypatch):
    """The null arm is a deterministic entry — it is never scored, so
    demanding a selection field of it would fail every single day and
    train everyone to ignore the smoke."""
    fails = _lab(tmp_path, monkeypatch,
                 cards=[_card(ctx={"arm": "null", "family": "null"})],
                 caches={})
    assert not any("sliced field" in f for f in fails)


def test_an_absent_idea_pool_is_a_failure(tmp_path, monkeypatch):
    """The file IS the effect — the runner calling the harvest is not
    (finding R-10)."""
    fails = _lab(tmp_path, monkeypatch, cards=[_card()], pool=False)
    assert any("idea pool" in f for f in fails)
