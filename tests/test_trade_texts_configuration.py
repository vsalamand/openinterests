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


def test_why_says_the_setup_and_the_entry_each_with_its_unit(root):
    """Seen on the checkpoint B replay: SOL's Why read « A-B-C confirmed · 1h » — the setup's rule on the entry's unit.
    It says both moments, the Builder's names."""
    from openinterests.research import recommendations as recs
    from openinterests.research.momentum_breakout import trade_view
    from openinterests.research.strategies import store
    from tests.test_strategies_hourly_engine import pass_at
    put_in_service(root)
    pass_at(root, CONF)
    pass_at(root, BREAK)
    [r] = engine.recommendations(root)
    f = recs.as_fiche(r, events=[], now_ms=BREAK + H)
    sig = trade_top.of(f, store.load(root, "pullback", 1))
    assert sig["chart_tf"] == "1h" and [x[:2] for x in sig["events"]] == [
        ["Setup · Daily", "Pullback A-B-C"], ["Entry · 1H", "Breakout · 6-candle high"]]
    assert sig["events"][0][2].startswith("confirmed ") and sig["events"][1][2] == f"triggered {trade_top.paris_day(BREAK)}"
    html = trade_view.event(sig)
    assert "Setup · Daily" in html and "A-B-C confirmed" not in html


def test_setup_and_entry_are_one_block_and_the_entry_s_age_is_not_the_time_left(root):
    """Designer review (Vincent, 2026-10-18): Setup and Entry the two lines of one block, each with its date; the
    entry's age on its line, the recommendation's validity alone in the header."""
    from openinterests.research import recommendations as recs
    from openinterests.research.momentum_breakout import trade_view
    from openinterests.research.strategies import store
    from tests.test_strategies_hourly_engine import pass_at
    put_in_service(root)
    pass_at(root, CONF)
    pass_at(root, BREAK)
    [r] = engine.recommendations(root)
    now = BREAK + 35 * 60_000
    f = recs.as_fiche(r, events=[], now_ms=now)
    sig = trade_top.of(f, store.load(root, "pullback", 1))
    html = trade_view.event(sig, now)
    assert html.count('class="ev') == 1 and html.count('class="what"') == 2
    assert f"triggered {trade_top.paris_day(BREAK)} · 35 min ago" in html and "confirmed " in html
    status = trade_view.decide_status(f, own=None, now_ms=now)
    left = trade_view.hours(r["valid_until_ms"] - now)
    assert f"valid until {trade_view.until_text(r['valid_until_ms'], now)}" in status and f"{left} left" in status
    assert "ago" not in status and "signal" not in status


def test_the_units_are_said_from_markets_and_the_telegram_list_on(root):
    """Designer review (Vincent, 2026-10-18): the couple of units, compact, under the market and on the list's
    subheader; a recommendation of a version before, nothing more."""
    from openinterests.research import recommendations as recs
    from openinterests.research import recommendations_telegram as rt
    from openinterests.research.momentum_breakout import ui
    from tests.test_strategies_hourly_engine import pass_at
    put_in_service(root)
    pass_at(root, CONF)
    pass_at(root, BREAK)
    [r] = engine.recommendations(root)
    assert ui.unit_pair(r) == "Daily → 1H" == ui.unit_pair(recs.as_fiche(r, events=[], now_ms=BREAK + H))
    assert ui.strategy_line(recs.as_fiche(r, events=[], now_ms=BREAK + H)).endswith(" · Daily → 1H")
    at_confirmation = dict(r, trigger=dict(r["trigger"], timeframe="Daily"))
    assert ui.unit_pair(at_confirmation) == "Daily"
    before = {k: v for k, v in r.items() if k != "configuration"}
    assert ui.unit_pair(before) == ""
    text = rt.list_text({"moment": "Close · 06:00 Paris", "at_ms": BREAK}, [{"r": r, "state": "to decide", "rr": "2.1"}], now_ms=BREAK + H)
    assert f"<b>{rt.strategy_label(r)} · Long · Daily → 1H</b>" in text


def test_last_scan_is_the_engine_s_last_pass_that_judged_a_strategy_in_service(root):
    """Timeframe mandate §5, lot 6: Momentum's detection retired, Markets' « Last scan » is the engine's — the last
    close a pass judged a strategy in service at; an hour that judged none keeps it."""
    from openinterests.research.momentum_breakout import pages, ui
    from tests.test_strategies_hourly_engine import pass_at
    assert pages._last_pass(root) is None
    put_in_service(root)
    pass_at(root, CONF)
    assert pages._last_pass(root) == CONF
    pass_at(root, BREAK)                                                             # its 1H entry: judged
    assert pages._last_pass(root) == BREAK
    from openinterests.research.strategies import store
    store.deactivate(root, "pullback", now="2026-10-01T00:00:00.000Z")
    pass_at(root, BREAK + H)                                                         # none in service: kept
    assert pages._last_pass(root) == BREAK
    body = ui.screener_body([], scan=None, capture=None, testnet_marks={}, now_ms=BREAK + 2 * H, last_scan_ms=BREAK)
    assert f"Last scan {ui.paris(BREAK)} Paris" in body
