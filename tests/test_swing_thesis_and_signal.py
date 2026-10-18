"""THE FACTS THE POSITION CARD AND THE CLOSED TRADE READ, LOT 3 (swing trader experience mandate §1, §7.4): at each close
of its rule's unit, the engine writes « thesis_checked » for an open trade whose thesis holds — never deduced from an
absence; and the price a recommendation was sent at is noted once, the « since signal » of its trade."""
from __future__ import annotations

from openinterests.research import recommendations as recs
from openinterests.research.strategies import engine
from tests.test_after_fill_engine import H4, RULE, START, _k, invalid, record, root, watch  # noqa: F401 — the fixture


def checked(root):
    return [e for e in engine.recommendations(root)[0]["events"] if e["kind"] == "thesis_checked"]


def test_a_thesis_that_holds_is_written_at_each_close_of_its_unit_once(root):
    record(root, RULE)
    candles = [_k(START, "9.5", "10.2"), _k(START + H4, "9.0", "10.4")]
    watch(root, candles, START + 2 * H4)
    [e] = checked(root)
    assert (e["holds"], e["close_ms"], e["close"], e["level"], e["timeframe"], e["intention_id"]) == (
        True, START + 2 * H4, "10.4", "10", "4h", "rec-1")
    watch(root, candles, START + 2 * H4 + 60_000)                               # the same close: nothing more
    assert len(checked(root)) == 1
    watch(root, candles + [_k(START + 2 * H4, "10", "10.6")], START + 3 * H4)
    assert [e["close"] for e in checked(root)] == ["10.4", "10.6"]


def test_an_invalid_thesis_writes_its_event_never_a_holds(root):
    record(root, RULE)
    watch(root, [_k(START, "9", "9.5")], START + H4)
    assert invalid(root) and not checked(root)


def test_an_unread_close_writes_nothing_never_holds(root):
    record(root, RULE)

    def fails(*a, **k):
        raise TimeoutError
    engine.watch(root, now_ms=START + 2 * H4, read=fails)
    assert not checked(root) and not invalid(root)


def test_the_price_a_recommendation_was_sent_at_reaches_its_plan(tmp_path):
    r = {"id": "x--AVAX-1"}
    recs.note(tmp_path, r["id"], {"kind": "signal_price", "price": "11.34", "at_ms": 1})
    from tests.test_recommendations_proposal import SOL  # a recorded recommendation
    f = recs.as_fiche(SOL, events=[{"kind": "signal_price", "price": "11.34", "at_ms": 1}], now_ms=1)
    assert f["rec_signal"]["signal_price"] == "11.34"
    assert "signal_price" not in recs.as_fiche(SOL, events=[], now_ms=1)["rec_signal"]


def test_the_list_notes_each_recommendation_s_price_once_when_it_is_sent(tmp_path):
    """The price the list's RR was read at — Testnet's for a Testnet order, Mainnet's for a recommendation — noted
    on each recommendation the list sent, once (the grouped validation's scene, 2026-10-15)."""
    from tests import test_grouped_validation_defects as g
    g.test_the_list_s_rr_is_at_the_price_read_when_it_is_sent(tmp_path)
    got = {c: [e["price"] for e in recs.events_of(tmp_path, g.record(c)["id"]) if e["kind"] == "signal_price"]
           for c in ("PAXG", "xyz:CL")}
    assert got == {"PAXG": ["4151.3"], "xyz:CL": ["95.412"]}
