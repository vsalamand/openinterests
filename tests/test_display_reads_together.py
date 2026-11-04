"""A PAGE'S TESTNET READS LEAVE TOGETHER (Vincent, 2026-11-04: « lectures réseau … concurrence »). A position's view made
its reads one after the other — about 0.35 s each from the VPS. The reads every page makes (the market, its contracts,
the account's position and its orders) are asked together at its start, into the display's cache; the page then
finds them there. A press never uses them."""
from __future__ import annotations

import time

from tests.test_asset_page import _confirmed, scene
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam

LATENCY = 0.2


def _slow(s):
    reader = s.desk.service._reader
    def slow(body):
        time.sleep(LATENCY)
        return reader(body)
    s.desk.service._reader = slow


def test_a_position_s_view_waits_for_one_read_not_their_sum(tmp_path, sdk_types):
    s = scene(tmp_path)
    _confirmed(s)
    s.fill_at("10.2")
    _slow(s)
    s.tn.sc.t += 60                                             # past the display's few seconds: everything read again
    t0 = time.perf_counter()
    s.desk.asset_view("AVAX")
    took = time.perf_counter() - t0
    assert took < 2.2 * LATENCY, took                           # three reads one after the other took 3 × 0.2 s


def test_a_page_s_reads_are_asked_together_once(tmp_path, sdk_types):
    import collections
    import json
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12"})
    s.tn.sc.t += 60
    seen = collections.Counter()
    reader = s.desk.service._reader
    s.desk.service._reader = lambda body: (seen.update([json.dumps(body, sort_keys=True)]), reader(body))[1]
    s.desk.asset_page("avax")
    assert seen and max(seen.values()) == 1, dict(seen)
