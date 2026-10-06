"""AN INTERRUPTION PROVED HARMLESS (Vincent, 2026-10-06, SUI #17's reference follow,
« incomplete » for a two-second reconnection).

« La correction du suivi de référence ne doit lever « incomplete » que si les
bougies couvrent entièrement la coupure et excluent réellement tout contact avec un
niveau ; sinon l'incertitude reste affichée. »

The evidence is Hyperliquid's 1-minute candles over the whole interruption: their
lowest low and highest high, read once by the service when it sees the gap and
WRITTEN in the stream, so that a replay — days later, when those candles are no
longer served — judges the same. A leg clears the interruption only when that
evidence keeps every level out of reach by `GAP_MARGIN` (the candles are traded
prices, the levels are judged on the mark): the stop, the +2R that starts the
trailing stop, the Target not sold yet; and, once the trailing stop runs, no 4-hour
boundary inside the gap. Anything short of it stays « incomplete ».
"""
from __future__ import annotations

import copy
from decimal import Decimal as D

from openinterests.research.momentum_breakout import follow as fw
from tests.test_momentum_follow import B0, E, H4, MIN, RISING, S, feed, history, kinds, leg

A, T = E + S, E + 20 * S                          # a 19-second silence


def test_a_gap_whose_candles_reach_no_level_is_not_incomplete():
    lg = leg()
    feed(lg, [(A, 3.5)])
    lg.evidence(A, T, low=D("3.40"), high=D("3.60"))
    ev = feed(lg, [(T, 3.5)])
    assert lg.incomplete is None
    assert lg.interruptions == [{"from_ms": A, "to_ms": T, "effect": "none"}]
    assert "incomplete" not in kinds(ev) and "interruption" in kinds(ev)


def test_without_the_evidence_the_gap_stays_incomplete():
    lg = leg()
    feed(lg, [(A, 3.5), (T, 3.5)])
    assert lg.incomplete is not None and lg.interruptions[0]["effect"] == "incomplete"


def test_a_low_within_the_margin_of_the_stop_keeps_it_incomplete():
    lg = leg()                                    # stop 3.180
    feed(lg, [(A, 3.5)])
    near = D("3.180") * (1 + fw.GAP_MARGIN)       # within reach on the mark
    lg.evidence(A, T, low=near, high=D("3.60"))
    feed(lg, [(T, 3.5)])
    assert lg.incomplete is not None


def test_a_high_near_the_plus_2r_or_the_target_keeps_it_incomplete():
    for over, high in (({}, D("4.12")),                         # +2R at 4.140
                       ({"target": D("3.70")}, D("3.69"))):     # the Target not sold yet
        lg = leg(**over)
        feed(lg, [(A, 3.5)])
        lg.evidence(A, T, low=D("3.40"), high=high)
        feed(lg, [(T, 3.5)])
        assert lg.incomplete is not None, over


def test_evidence_for_another_gap_is_not_this_one_s():
    lg = leg()
    feed(lg, [(A, 3.5)])
    lg.evidence(A, T - S, low=D("3.40"), high=D("3.60"))       # ends before this gap does
    feed(lg, [(T, 3.5)])
    assert lg.incomplete is not None


def test_a_running_trailing_stop_and_a_4h_boundary_inside_the_gap_keep_it_incomplete():
    lg = leg()
    candles = history(*RISING, last_open=B0)      # the 00:00 candle closes at the 04:00 boundary
    feed(lg, [(E + S, 4.2)], candles)             # +2R reached: the trailing stop runs
    assert lg.trailing_active
    a, t = B0 + H4 - 5 * S, B0 + H4 + 9 * S       # across the 04:00 boundary
    feed(lg, [(x, 4.6) for x in range(E + 11 * S, a, 10 * S)] + [(a, 4.6)], candles)   # no other gap
    assert lg.incomplete is None and lg.last_ms == a
    lg.evidence(a, t, low=D("4.55"), high=D("4.65"))
    feed(lg, [(t, 4.6)], candles)
    #: the level rose AT the boundary, inside the gap: when, against which price, unknown
    assert lg.level > D("4.183") and lg.incomplete is not None


def test_the_proof_of_an_exit_still_wins():
    lg = leg()
    feed(lg, [(A, 3.5)])
    lg.evidence(A, T, low=D("3.40"), high=D("3.60"))
    feed(lg, [(T, 3.10)])                         # the mark after the gap is under the stop
    assert lg.exit["reason"] == "stop crossed during interruption"


# -- the service: reads once, writes the evidence, replays the same ------------------------

def test_the_service_writes_the_evidence_only_when_the_candles_cover_the_whole_gap(tmp_path):
    from tests.test_momentum_follow_service import E as FE, PID, S as FS, message, service
    minutes = {}

    def one_minute(body, gaps=minutes):
        if body["type"] == "candleSnapshot" and body["req"]["interval"] == "1m":
            req = body["req"]
            start = req["startTime"] // MIN * MIN
            rows = [{"t": m, "T": m + MIN - 1, "o": "3.5", "h": "3.52", "l": "3.48", "c": "3.5",
                     "i": "1m", "s": "COINA", "v": "1", "n": 1}
                    for m in range(start, req["endTime"] + 1, MIN) if m not in gaps.get("skip", ())]
            gaps.setdefault("reads", []).append((req["startTime"], req["endTime"]))
            return rows
        return []
    svc, clock, store = service(tmp_path)
    svc.post = one_minute
    t0 = FE + FS
    for t, m in ((t0, 3.512), (t0 + 30 * FS, 3.512)):     # a 30-second silence
        clock.ms = t
        svc.handle(message("COINA", m), t)
    tr = svc.tracked[PID]
    assert [r for r in tr.rows if "gap" in r] == [
        {"t": t0 + 30 * FS, "gap": [t0, t0 + 30 * FS], "low": "3.48", "high": "3.52"}]
    assert tr.ref is None or tr.ref.incomplete is None
    assert len(minutes["reads"]) == 1
    #: a minute missing: no evidence, the gap stays as it is
    minutes["skip"] = {(t0 + 61 * FS) // MIN * MIN}
    for t in (t0 + 95 * FS,):
        clock.ms = t
        svc.handle(message("COINA", 3.512), t)
    assert len([r for r in tr.rows if "gap" in r]) == 1


def test_a_replay_judges_the_written_evidence_as_live():
    rows = [{"t": A, "m": "3.5", "o": "3.5"},
            {"t": T, "gap": [A, T], "low": "3.40", "high": "3.60"},
            {"t": T, "m": "3.5", "o": "3.5"}]
    live, replayed = leg(), leg()
    feed(live, [(A, 3.5)])
    live.evidence(A, T, low=D("3.40"), high=D("3.60"))
    feed(live, [(T, 3.5)])
    from openinterests.research.momentum_breakout import follow_service as fs
    fs.replay_rows(replayed, rows, {})
    assert replayed.interruptions == live.interruptions and replayed.incomplete is None
