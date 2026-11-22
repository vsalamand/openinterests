"""A LINK TO AN IDEA NEVER OPENS ANOTHER (issue #1320): `/asset/<slug>/?idea=<id>` whose idea is no longer live — taken
by a trade (`ideas.taken`), ended, judged too late, or unknown — opened the first live idea of the same asset, the
opposite direction included, and drew its lines on the chart. Requested and absent: no idea open, no idea line, the
trade block untouched. Without `?idea=`, the page is as before: the first idea open."""
from __future__ import annotations

import re

import pytest

from openinterests.ideas import trade_ideas as ideas
from openinterests.orders import manual
from openinterests.app import asset_page
from openinterests.app import columns, idea_card
from tests.test_ideas_asset import C, H, _idea
from tests.test_markets_columns import BASES, CAP, FACTS

NOW = CAP["t_ms"] + 60_000
VALUES = _idea()["values"]


def _short(**k):
    """A Short live on BTC, around its mark ($100,000 in the capture)."""
    return _idea("short", id="short-BTC", coin="BTC", name="Short build-up · Breakdown", close_ms=C,
                 valid_until_ms=NOW + 10 * H, values=VALUES,
                 trigger={"n": "20", "level": "99900", "close": "99800", "high": "100100", "low": "99700",
                          "open": "100000", "t": C - 4 * H},
                 plan={"entry": "99500", "stop": "102000", "target": "94500", "r": "2"}, **k)


def _long(**k):
    """A Long live on the same asset, the first of the asset's live ideas once the Short is gone."""
    return _idea("long", id="long-BTC", coin="BTC", strategy="spot-bid-breakout", name="Spot bid · Breakout",
                 close_ms=C, valid_until_ms=NOW + 10 * H, values=VALUES,
                 trigger={"n": "20", "level": "100100", "close": "100200", "high": "100300", "low": "99900",
                          "open": "100000", "t": C - 4 * H},
                 plan={"entry": "100500", "stop": "98000", "target": "105500", "r": "2"}, **k)


def _live(tmp_path, short: dict) -> list:
    """THE PAGE'S LIVE IDEAS, read through the app's own filters (`ideas.live`, then `ideas.taken`)."""
    book = {"ideas": {short["id"]: short, "long-BTC": _long()}}
    gone = ideas.taken(tmp_path, None)
    return [i for i in ideas.live(book) if i["id"] not in gone]


def _page(live: list, idea) -> str:
    return asset_page.page("BTC", capture=CAP, bases=BASES, config=columns.default(), origin=0, states={}, hrefs={},
                           state={"panel": "prepare", "coin": "BTC", "now": "100000", "draft": {}}, candles=[],
                           now_ms=NOW, net="main", extra=FACTS, ideas=(live, [], frozenset()), idea=idea,
                           order_mark="100000")       # the order network's price, as the capture's (§5.4)


def _opened(html: str) -> list:
    return re.findall(r'data-idea="([^"]+)" aria-expanded="true"', html)


def _idea_lines(html: str) -> list:
    """The idea's lines in the chart's payload: its level (« 20-candle high/low »), its stop, its Target."""
    return re.findall(r'"name":\s*"(20-candle (?:high|low)|Idea stop)"', html)


def _taken(tmp_path):
    """THE ISSUE'S COUNTER-CASE: the Short taken by a trade, under way."""
    manual.create(tmp_path, coin="BTC", direction="short", entry={"kind": "limit", "price": "99500"}, stop="102000",
                  target="94500", now_ms=NOW, origin=idea_card.plan_of(_short())["origin"])
    return _short()


CASES = {
    "taken by a trade": _taken,
    "ended": lambda _p: _short(end={"reason": "off", "at_ms": NOW}),
    "judged too late": lambda _p: _short(judged_at_ms=C + ideas.COVER_MS + 1),
}


@pytest.mark.parametrize("why", [*CASES, "unknown"])
def test_a_requested_idea_no_longer_live_opens_no_other(tmp_path, why):
    short = CASES[why](tmp_path) if why in CASES else _short()
    requested = "short-BTC" if why in CASES else "no-such-idea"
    live = _live(tmp_path, short)
    assert {i["id"] for i in live} == ({"long-BTC"} if why in CASES else {"short-BTC", "long-BTC"})
    html = _page(live, requested)
    #: the asset's live ideas still listed, every one folded
    assert 'data-idea="long-BTC" aria-expanded="false"' in html
    assert _opened(html) == []
    #: no idea's line on the chart, and the Long's plan never offered
    assert _idea_lines(html) == []
    assert "Copy trade" not in html and "data-use=" not in html
    #: the trade block untouched: the preparation the page shows without any idea
    assert 'id="oiprep"' in html


def test_the_card_block_alone_opens_no_other_idea_than_the_requested_one():
    html = idea_card.block("BTC", [_long()], {}, mark="100000", chosen="short-BTC", use=True)
    assert 'data-idea="long-BTC" aria-expanded="false"' in html and _opened(html) == []
    assert "Copy trade" not in html


def test_without_a_requested_idea_the_first_opens_as_before(tmp_path):
    live = _live(tmp_path, _short())
    html = _page(live, None)
    assert _opened(html) == [live[0]["id"]]
    assert len(_idea_lines(html)) == 2 and "Copy trade" in html
    assert idea_card.block("BTC", live, {}, mark="100000", chosen=None, use=True).count('aria-expanded="true"') == 1


@pytest.mark.parametrize("requested", ["short-BTC", "long-BTC"])
def test_a_live_requested_idea_opens_as_before(tmp_path, requested):
    html = _page(_live(tmp_path, _short()), requested)
    assert _opened(html) == [requested]
    level = "20-candle low" if requested == "short-BTC" else "20-candle high"
    assert _idea_lines(html) == [level, "Idea stop"] and "Copy trade" in html
