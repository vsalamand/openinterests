"""A LIMIT'S TARGET, IN R FROM ITS LIMIT (Vincent, 2026-10-30, option b of the Target comparison): « 2 R bruts au prix
limite ». A — a limit at Confirm (at B, N % from the close) — and C — a limit placed at the trigger (on the level, the
automatic key level's included) — measure their Target from the limit as the order sends it; B stays its R multiple
from the fill, an entry at once from its worst allowed price, a Target at a level fixed. One rule (`composer.at_limit`),
read by the engine, the Builder preview, the cards, the trade page, the sealed sheet and the trader.

Every engine test here fails before the change: the engine measured A's and C's Target from the worst allowed entry
price (2.3 to 5 R at the limit for a rule written « 2 R »)."""
from __future__ import annotations

from decimal import Decimal as D

import pytest

from openinterests.research import recommendations as recs
from openinterests.research import recommendations_telegram as rt
from openinterests.research.momentum_breakout import telegram
from openinterests.app import ui
from openinterests.research.strategies import composer, engine, store
from tests.test_strategies_arming import BREAK, CONF, b_doc
from tests.test_strategies_hourly_engine import pass_at, put_in_service, root  # noqa: F401 - fixture
from tests.test_wiring_frontier import sdk_types  # noqa: F401 - fixture


def two_r(limit, stop, step="0.001", short=False) -> D:
    limit, stop = D(str(limit)), D(str(stop))
    return (limit - 2 * (stop - limit) if short else limit + 2 * (limit - stop)).quantize(D(step))


# -- the rule, alone ------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("direction, limit, stop, want", [
    ("long", "10.989", "10.545", "11.877"),           # A · the frozen AVAX scene of #1102 — 12.543 before (3.5 R)
    ("short", "9.792", "10.080", "9.2160"),           # A · its Short mirror — 8.352 before (5.0 R)
    ("long", "3.50", "3.18", "4.1400"),               # C · the journeys' COINC — 4.245 before (2.3 R)
])
def test_a_limit_s_target_is_two_r_from_its_limit(direction, limit, stop, want):
    got = composer.at_limit(direction, limit, stop, {"price": "0", "kind": "2 R"}, 2 if limit != "3.50" else 0)
    assert got == {"price": want, "kind": "2 R"}


def test_a_target_at_a_level_and_a_limit_not_beyond_its_stop_are_left_as_they_are():
    level = {"price": "3.620", "kind": "weekly swing high"}
    assert composer.at_limit("long", "3.40", "3.18", level, 0) is level
    held = {"price": "15.633", "kind": "2 R"}
    assert composer.at_limit("long", "8.88", "8.9999", held, 2) is held          # the size rule refuses it anyway


def test_at_once_the_arithmetic_is_today_s():
    """The worst allowed entry price's Target, as before: the one arithmetic, unchanged."""
    assert composer.r_target(True, D("11.211"), D("8.9999"), "2", D("0.001")) == D("15.633")
    assert composer.r_target(False, D("9.504"), D("10.080"), "2", D("0.0001")) == D("8.3520")


# -- the engine ------------------------------------------------------------------------------------------------------

def _a_version(order, direction="long"):
    from tests.test_prepared_entry_version import _a_version as a
    return a(order)


@pytest.mark.parametrize("order", [{"kind": "limit", "price": "under_close", "pct": "0.02"},
                                   {"kind": "limit", "price": "at_b"}])
def test_the_engine_issues_a_s_target_two_r_from_its_limit(tmp_path, monkeypatch, order):
    from tests.profile_scene import allocated_at
    store.seed(tmp_path)
    allocated_at(tmp_path, "500", "2026-09-01T00:00:00.000Z")
    monkeypatch.setattr(store, "cadence", lambda v: None)
    put_in_service(tmp_path, d=_a_version(order))
    pass_at(tmp_path, CONF)
    [r] = engine.recommendations(tmp_path)
    px = D(r["order"]["price"])
    assert D(r["target"]["price"]) == two_r(px, r["stop"]) and r["target"]["kind"] == "2 R"
    assert ui.rr_now(recs.as_plan(r), px) == D("2.0")                         # the card's RR at the limit


def test_the_engine_s_wait_c_measures_its_target_from_its_limit_b_from_its_cap(root, tmp_path_factory):
    from tests.profile_scene import set_profile
    set_profile(root, "500")
    d = b_doc()
    d["result"]["composition"]["entry"]["order"] = {"kind": "limit", "price": "breakout_level"}
    put_in_service(root, d=d)
    pass_at(root, CONF, approval=tmp_path_factory.mktemp("approval"))
    [c] = recs.waiting(root)
    assert c["order"]["price"] == "11.1" and D(c["target"]["price"]) == two_r("11.1", c["stop"])


def test_b_is_unchanged_its_record_from_its_cap_its_sale_from_the_fill(root, tmp_path_factory):
    from tests.profile_scene import set_profile
    set_profile(root, "500")
    put_in_service(root, d=b_doc())
    pass_at(root, CONF, approval=tmp_path_factory.mktemp("approval"))
    [b] = recs.waiting(root)
    cap, stop = D(b["entry"]["worst_entry"]), D(b["stop"])
    assert "order" not in b and D(b["target"]["price"]) == (cap + 2 * (cap - stop)).quantize(D("0.001"))


def test_the_automatic_key_level_s_limit_on_the_level_crossed_measures_from_it(root, tmp_path_factory, monkeypatch):
    from tests.test_key_level import scene
    approval = tmp_path_factory.mktemp("approval")
    scene(monkeypatch, root)
    pass_at(root, CONF, approval=approval)
    pass_at(root, BREAK, approval=approval)                                   # 11.2 crossed, unauthorised: option B
    [r] = engine.recommendations(root)
    assert r["order"]["price"] == "11.2" and D(r["target"]["price"]) == two_r("11.2", r["stop"])


# -- one Target end to end: the engine's record, its card, its page, its sheet, the orders sent -----------------------

def test_a_s_target_is_the_same_on_the_card_the_page_the_sheet_and_the_sale(tmp_path, sdk_types, monkeypatch):
    """A Long, limit 3.30 at Confirm, its record's Target the engine's rule: the Telegram card says it, the trade page
    reads it, the sheet seals the limit it is measured from, and once filled the trader rests its sale at it."""
    import tests.test_recommendations_trader as RTT
    target = composer.at_limit("long", "3.30", "3.180", {"price": "0", "kind": "2 R"}, 0)
    assert target["price"] == "3.5400"
    base = RTT.a_rec
    monkeypatch.setattr(RTT, "a_rec", lambda t, **over: base(t, order={"kind": "limit", "price": "3.30"},
                                                              target=target, **over))
    s = RTT.RecTN(tmp_path)
    fiche = recs.as_fiche(s.r)
    assert fiche["target"]["price"] == "3.5400" and fiche["limit_order"]["price"] == "3.30"
    card = "\n".join(telegram.prepared_lines(fiche, telegram.numbers(fiche, price=(D("3.30"), 0))))
    assert "Target <b>3.5400</b>" in card and "RR <b>2.0</b> at 3.3000" in card
    p = s.proposal()
    assert (p["limit_px"], p["tif"]) == (3.3, "Gtc")
    s.confirm()
    s.tn.cycle(dt=2)
    s.tn.tick("3.30")
    for _ in range(3):
        s.tn.cycle()
    [sale] = [o for o in s.tn.book.resting.values() if o["reduce_only"] and o["trigger"] is None]
    assert D(str(sale["limit"])) == D("3.54") and D(str(sale["sz"])) == s.tn.held()


def test_c_s_target_is_the_same_on_its_page_its_sheet_and_its_sale(tmp_path, sdk_types):
    """C Long, a limit 3.30 placed at its trigger: authorised, triggered, filled — the trader's sale rests at the
    record's Target, 2 R from 3.30."""
    from tests.test_prepared_entry_trigger_send import WaitTN
    target = composer.at_limit("long", "3.30", "3.180", {"price": "0", "kind": "2 R"}, 0)

    class W(WaitTN):
        def __init__(self, tmp_path):
            import tests.test_prepared_entry_trigger_send as T
            base = T.a_rec
            T.a_rec = lambda t, **over: base(t, target=target, **over)
            try:
                super().__init__(tmp_path, order={"kind": "limit", "price": "3.30"})
            finally:
                T.a_rec = base

    s = W(tmp_path)
    assert recs.as_fiche(s.w)["target"]["price"] == "3.5400" and s.line["limit_px"] == 3.3
    at = s.authorise()
    s.trigger(at + 1000)
    s.tn.cycle()
    s.tn.tick("3.30")
    for _ in range(3):
        s.tn.cycle()
    [sale] = [o for o in s.tn.book.resting.values() if o["reduce_only"] and o["trigger"] is None]
    assert D(str(sale["limit"])) == D("3.54")


def test_the_sheet_seals_the_limit_the_target_is_measured_from(root, tmp_path_factory):
    """The engine's wait C, proposed: its sealed limit is the price its Target is 2 R from — never another rounding."""
    from tests.profile_scene import set_profile
    set_profile(root, "500")
    d = b_doc()
    d["result"]["composition"]["entry"]["order"] = {"kind": "limit", "price": "breakout_level"}
    put_in_service(root, d=d)
    approval = tmp_path_factory.mktemp("approval")
    pass_at(root, CONF, approval=approval)
    [w] = recs.waiting(root)
    line = rt.propose_wait(root, approval, w, account="0x" + "c2" * 20, sz_decimals=2, now_ms=CONF + 600_000)
    assert D(w["target"]["price"]) == two_r(D(str(line["limit_px"])), w["stop"])
