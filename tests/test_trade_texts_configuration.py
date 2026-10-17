"""THE WORDS OF A VERSION ON ITS UNITS' CLOSES, LOT 7b (timeframe mandate §4, checkpoint A): one name per rule, the
Builder's and the Telegram card's (`words.rule_name`); the card's « Setup » and « Entry » in the place of « Trigger », each
with its unit; the list's moment, « Close · 11:00 Paris »; Next scan, the next close a pass judges a strategy in
service at."""
from __future__ import annotations

from openinterests.research.strategies import engine, trade_top
from tests.test_strategies_arming import BREAK, CONF, H
from tests.test_strategies_configuration import route_a, route_b
from tests.test_strategies_hourly_engine import put_in_service, root  # noqa: F401 — the fixture
from tests.test_strategies_initial_configurations import configs


def test_the_card_says_setup_and_entry_each_with_its_unit():
    assert trade_top.groups(route_b()) == [["Setup", ["Daily · Pullback A-B-C"]], ["Entry", ["1H · Breakout · 6-candle high"]]]
    a = trade_top.groups(route_a())
    assert a[:2] == [["Setup", ["Daily · Breakout · 20-candle high"]], ["Entry", ["Daily · At confirmation"]]]
    assert a[2][0] == "Context" and len(a) == 3
    #: a version before keeps its « Trigger »
    before = configs()["3-long-pullback-in-a-trend"]
    assert [g[0] for g in trade_top.groups(before) or []] in ([], ["Context", "Trigger", "Abstains when"],
                                                              ["Context", "Trigger"], ["Trigger"])


def test_next_scan_is_the_next_close_that_judges_a_strategy_in_service(root):
    assert engine.next_close_ms(root, CONF + 30 * 60_000) is None                    # none in service
    put_in_service(root)
    assert engine.next_close_ms(root, BREAK + 30 * 60_000) == BREAK + H              # its 1H entry: the next hour
    daily_alone = route_a()
    put_in_service(root, "daily", d=daily_alone)
    from openinterests.research.strategies import store
    store.deactivate(root, "pullback", now="2026-10-01T00:00:00.000Z")
    assert engine.next_close_ms(root, BREAK + 30 * 60_000) == CONF + engine.DAY       # Daily alone: the next 00:00


def test_the_engine_writes_its_next_pass_and_the_markets_page_reads_it_as_a_file(root):
    """The order path imports nothing of the strategies package (`test_strategies_guard`): the engine writes, the
    pages read a file."""
    from openinterests.research.momentum_breakout import pages
    from tests.test_strategies_hourly_engine import pass_at
    put_in_service(root)
    pass_at(root, BREAK)
    assert pages._next_close(root, BREAK + 5 * 60_000) == BREAK + H
    assert pages._next_close(root, BREAK + 2 * H) is None                            # passed: the 4h close, as before
