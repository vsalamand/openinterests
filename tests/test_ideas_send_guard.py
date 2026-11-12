"""DECISION B (to ratify by Vincent; GPT review of UX-I2): AT THE SEND, the last book read never beyond the plan's stop —
a limit that would fill past its own stop is refused, Long and Short, after a move since its preparation. No promise
about a move after that read."""
from __future__ import annotations

import pytest

from openinterests.research import manual
from openinterests.research import recommendations as recs
from openinterests.research.momentum_breakout import quotes


def _plan(direction, entry, stop, target):
    return recs.as_plan(manual.build(coin="AVAX", direction=direction, entry={"kind": "limit", "price": entry},
                                     stop=stop, target=target, now_ms=1_762_950_000_000))


@pytest.mark.parametrize("direction,entry,stop,target,book", [
    ("long", "10.6", "10.3", "11.5", "10.3"),        # the ask came down to the stop since the preparation
    ("long", "10.6", "10.3", "11.5", "10.1"),        # under it
    ("short", "10.4", "10.7", "9.5", "10.7"),        # the bid went up to the stop
    ("short", "10.4", "10.7", "9.5", "10.9"),
])
def test_a_limit_that_would_fill_beyond_its_stop_is_refused_at_the_send(direction, entry, stop, target, book):
    q = {"limit_px": entry, "qty": "10", "side": direction, "tif": "Gtc", "leverage": 5}
    why = quotes.sendable(q, _plan(direction, entry, stop, target), book=book, sz_decimals=2, free=None, max_leverage=10)
    assert "stop" in why and ("ask" in why if direction == "long" else "bid" in why), why


@pytest.mark.parametrize("direction,entry,stop,target,book", [
    ("long", "10.6", "10.3", "11.5", "10.5"), ("short", "10.4", "10.7", "9.5", "10.45")])
def test_a_book_on_the_right_side_of_the_stop_passes_this_guard(direction, entry, stop, target, book):
    q = {"limit_px": entry, "qty": "10", "side": direction, "tif": "Gtc", "leverage": 5}
    why = quotes.sendable(q, _plan(direction, entry, stop, target), book=book, sz_decimals=2, free=None, max_leverage=10)
    assert "the stop" not in why
