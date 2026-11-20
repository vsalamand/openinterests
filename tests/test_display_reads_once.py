"""A PAGE READS EACH TESTNET ANSWER ONCE (manual trade mandate §0septies.5, 2026-11-03: the asset page took 1.7 s for
SOL, 0.15 s for DOGE — six Testnet reads in a row for a position, three of them the same twice). While a page reads
its state (`display_reads`), every Testnet answer serves again for a few seconds; a press never uses it."""
from __future__ import annotations

import collections
import json

from tests.test_asset_page import _confirmed, scene
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam


def _counted(s):
    seen = collections.Counter()
    reader = s.desk.service._reader
    def counted(body):
        seen[json.dumps(body, sort_keys=True)] += 1             # each request exactly: a dex's is its own
        return reader(body)
    s.desk.service._reader = counted
    return seen


def test_a_position_s_view_reads_each_answer_once(tmp_path, sdk_types):
    s = scene(tmp_path)
    _confirmed(s)
    s.fill_at("10.2")
    seen = _counted(s)
    s.desk.asset_view("AVAX")
    assert seen and max(seen.values()) == 1, dict(seen)


def test_a_prepared_page_and_its_view_read_each_answer_once(tmp_path, sdk_types):
    s = scene(tmp_path)
    seen = _counted(s)
    s.desk.prepare("AVAX", {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12"})
    s.desk.asset_page("avax")
    assert max(seen.values()) == 1, dict(seen)
    seen.clear()
    s.desk.asset_view("AVAX")                                   # within the few seconds: nothing read again
    assert sum(seen.values()) == 0, dict(seen)


def test_a_press_always_reads_afresh(tmp_path, sdk_types):
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12"})
    s.desk.asset_view("AVAX")
    seen = _counted(s)
    assert s.desk.approve_asset("AVAX")["ok"]
    kinds = {json.loads(k)["type"] for k in seen}
    assert {"clearinghouseState", "metaAndAssetCtxs"} <= kinds, dict(seen)   # never the page's answers
