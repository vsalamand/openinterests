"""THE ESTIMATE'S TWO BOUNDS, REFUSED AT EVERY ORDER (Vincent, 2026-11-19, « ok go pour le refus »): our liquidation
estimate is never optimistic only while the market's taker is at most 0.1 % and the position stays under its market's
first margin tier (`margin.py`, PR #1433). Beyond either — or either unread —, the entry is refused, its reason on the
order's button, never a sentence above it: « Above this market's first margin tier », « Fees above 0.1 % on this
market ». At every decision point that sizes or sends an entry: the ticket's quote (the trader's account and a beta
account's), the press re-quoted (#1431) and the relay's own entry check, « Modify order » (a new size: the relay's and
the trader's), a builder's market (HIP-3, its dex's own `meta`), and the trader's send.

The tables are Hyperliquid's as published (`meta`, read 2026-11-19): Testnet's AVAX (table 55, $10 000) and a builder's
table whose second tier starts at $1 (rawr's « kucing », table 51) — any order is above it."""
from __future__ import annotations

import re
from decimal import Decimal as D

import pytest

from openinterests.orders import relay as RL
from openinterests.research.momentum_breakout import asset_page
from openinterests.research.momentum_breakout import margin as mg
from tests.test_asset_page import scene
from tests.test_orders_relay import A, t  # noqa: F401 — the fixture
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam

#: TESTNET'S AVAX TABLE (55): 10× to $10 000, then 5×
AVAX_TABLE = [55, {"description": "tiered 10x (2)", "marginTiers": [{"lowerBound": "0.0", "maxLeverage": 10},
                                                                    {"lowerBound": "10000.0", "maxLeverage": 5}]}]
#: RAWR'S « KUCING » (Testnet, 51): 50× to $1, then 25× — every order is above its first tier
KUCING = [51, {"description": "kucing", "marginTiers": [{"lowerBound": "0.0", "maxLeverage": 50},
                                                        {"lowerBound": "1.0", "maxLeverage": 25}]}]
TIER, FEES = "Above this market&#x27;s first margin tier", "Fees above 0.1 % on this market"


def _tiers(book, coin, table):
    """The double's market `coin` on `table`, as `meta` publishes it."""
    book.table_id[coin] = table[0]
    book.margin_tables = [table]


# -- the labels -------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("why,label", [
    ("Above this market's first margin tier: the position's $11.05 reaches its $1", mg.ABOVE_TIER),
    ("Fees above 0.1 % on this market: its taker is 0.27 %", mg.FEES_ABOVE),
    (mg.TIERS_UNREAD, "This market's margin tiers could not be read"),
    (mg.FEES_UNREAD, "This market's fees could not be read"),
])
def test_each_refusal_is_said_by_the_order_s_button_in_few_words(why, label):
    assert asset_page.blocked(why) == (label, None)
    assert mg.ABOVE_TIER == "Above this market's first margin tier"
    assert mg.FEES_ABOVE == "Fees above 0.1 % on this market"


# -- the trader's account: its ticket, its Confirm, its send, its « Modify order » ----------------------------------

def _panel(s) -> str:
    return s.desk.asset_page("avax", "0").split('id="oiprep"')[1].split('<div class="tabs')[0]


def _go(panel: str) -> str:
    return re.search(r'<div class="bact">.*?</div></div></div>', panel).group(0)


def test_the_ticket_above_the_first_tier_says_it_on_its_button_and_approve_proposes_nothing(tmp_path, sdk_types):
    s = scene(tmp_path)
    _tiers(s.tn.book, "AVAX", KUCING)
    s.desk.prepare("AVAX", {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12"})
    go = _go(_panel(s))
    assert f'<button type="button" class="go" disabled>{TIER}</button>' in go, go
    assert 'class="why"' not in go and "data-quote" not in go
    assert s.desk.asset("AVAX")["figures"].get("quote") is None
    assert not s.desk.approve_asset("AVAX").get("ok")


def test_the_ticket_under_its_real_first_tier_is_today_s(tmp_path, sdk_types):
    """Testnet's AVAX, $10 000 its first tier: the scene's $2 550 order is quoted and pressable, as before."""
    s = scene(tmp_path)
    _tiers(s.tn.book, "AVAX", AVAX_TABLE)
    s.desk.prepare("AVAX", {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12"})
    q = s.desk.asset("AVAX")["figures"]["quote"]
    assert q and D(q["notional_usd"]) < 10_000
    assert 'data-go="place" data-quote=' in _go(_panel(s))


def test_the_trader_never_sends_above_the_first_tier_read_at_its_send(tmp_path, sdk_types):
    """Confirmed within; the market's table changed before the send: the trader reads it with the meta, sends nothing,
    sets nothing, says why."""
    from tests.test_momentum_testnet_trader import TN
    tn = TN(tmp_path)
    tn.notify()
    tn.confirm()
    _tiers(tn.book, "COINA", KUCING)
    tn.cycle(dt=2)
    assert tn.orders() == [] and tn.held() == 0 and not tn.book.fills
    assert not [c for c in tn.book.calls if c["verb"] in ("update_leverage", "order")]
    assert tn.log("no_trade")[-1]["why"] == (
        "Above this market's first margin tier: the position's $1,247.94 reaches its $1 — confirm again")


def test_the_trader_s_approve_and_confirm_quote_nothing_above_the_first_tier(tmp_path, sdk_types):
    """`Service.coter`: Approve shows no figures beyond the bounds; a Confirm after the market's table changed confirms
    none."""
    from tests.test_momentum_testnet_trader import PID, TN
    tn = TN(tmp_path)
    _tiers(tn.book, "COINA", KUCING)
    tn.notify()
    assert tn.sc.press("a", PID)["verdict"] == "refusé"
    tn = TN(tmp_path / "confirm")
    tn.notify()
    assert tn.sc.press("a", PID)["verdict"] == "confirmation_demandee"
    _tiers(tn.book, "COINA", KUCING)
    got = tn.sc.press("c", PID)
    assert got["verdict"] == "refusé" and got["reponse"] == (
        "Above this market's first margin tier: the position's $1,247.94 reaches its $1"), got
    tn.cycle(dt=2)
    assert tn.orders() == [] and not [c for c in tn.book.calls if c["verb"] in ("update_leverage", "order")]


def test_the_trader_s_modify_order_never_sizes_above_the_first_tier(tmp_path, sdk_types):
    from tests.test_trader_modify import _ask, _log
    from tests.test_asset_page import _confirmed
    s = scene(tmp_path)
    plan_id = _confirmed(s)
    _tiers(s.tn.book, "AVAX", KUCING)
    _ask(s, plan_id, stop="9.9", quantity="166.66")
    s.tn.cycle()
    [no] = _log(s, "entry_modify_refused")
    assert no["why"].startswith(mg.ABOVE_TIER) and not [c for c in s.tn.book.calls if c["verb"] == "modify"], no


def test_the_trader_s_modify_order_preview_says_it_before_any_request(tmp_path, sdk_types):
    from tests.test_asset_page import _confirmed
    s = scene(tmp_path)
    plan_id = _confirmed(s)
    _tiers(s.tn.book, "AVAX", KUCING)
    got = s.desk.modify_order(plan_id, "stop", "9.9")
    assert not got["ok"] and got["say"].startswith(mg.ABOVE_TIER), got
    assert s.desk.modify_order(plan_id, "target", "12.5")["ok"]          # the Target alone: nothing resized


# -- a beta account's signed ticket, its press re-quoted, the relay's entry check ------------------------------------

def _signed(tmp_path, monkeypatch, table=None):
    from tests.test_orders_desk import _enabled, _signed_in
    s = _signed_in(scene(tmp_path), monkeypatch)
    _enabled(s)
    if table is not None:
        _hl_tiers(s.hl, table)
    return s


def _hl_tiers(hl, table):
    """The relay's Hyperliquid double: AVAX on `table`, as its dex's `meta` publishes it."""
    real = hl.info

    def info(body):
        got = real(body)
        if body["type"] == "meta":
            got = dict(got, marginTables=[table], universe=[dict(a, marginTableId=table[0]) if a["name"] == "AVAX"
                                                            else a for a in got["universe"]])
        return got
    hl.info = info


def test_a_beta_account_s_ticket_above_the_first_tier_says_it_on_its_button(tmp_path, monkeypatch, sdk_types):
    from tests.test_orders_desk import _as_b
    s = _signed(tmp_path, monkeypatch, KUCING)
    _as_b(s, s.desk.prepare, "AVAX", {"kind": "market", "stop": "10", "target": "12"})
    v = _as_b(s, s.desk.asset_view, "AVAX")
    assert v["state"]["figures"].get("quote") is None
    assert f'<button type="button" class="go" disabled>{TIER}</button>' in v["panel"], v["panel"]


def test_a_press_whose_market_left_its_bounds_since_the_ticket_sends_nothing(tmp_path, monkeypatch, sdk_types):
    """The ticket quoted within; the market's `meta` read again (an hour later) puts the order above its first tier:
    the press re-quotes (#1431), refuses with the reason, prepares and sends nothing."""
    from openinterests.orders import state as ST
    from tests.test_orders_desk import B, _as_b
    from tests.test_signed_requote import _press, _ready
    s, q = _ready(tmp_path, monkeypatch)
    _hl_tiers(s.hl, KUCING)
    s.desk.trading._meta.clear()                       # the markets kept an hour, read again
    assert _as_b(s, s.desk.entry_still, "AVAX", q["id"]).startswith(mg.ABOVE_TIER)
    status, out, _h = _press(s, q["id"])
    assert status == 409 and out["say"].startswith(mg.ABOVE_TIER), out
    assert s.hl.sent == [] and ST.State(s.root, B, "testnet").sequence() is None


# -- « Modify order » at the relay; a builder's market --------------------------------------------------------------

def test_the_relay_s_modify_order_never_sizes_above_the_first_tier(t):  # noqa: F811
    from tests.test_orders_limit import LimitDesk, placed
    from tests.test_orders_manage import play
    from tests.test_orders_relay import enable
    t.desk = LimitDesk()
    _hl_tiers(t.hl_, KUCING)
    enable(t)
    placed(t)
    status, out = play(t, "modify", key="stop", price="9.9")
    assert status == 409 and out["say"] == (
        "Above this market's first margin tier: the position's $10.20 reaches its $1") and t.hl_.sent == []


def test_a_builder_s_market_bounds_are_its_dex_s_own(t):  # noqa: F811
    from tests.test_orders_hip3 import COIN, Builder
    from tests.test_orders_sequences import Desk
    from tests.test_orders_relay import enable
    t.hl = t.hl_ = Builder()
    t.desk = Desk()
    enable(t)
    assert mg.market_bounds(t.meta(COIN), COIN) == {"tier": D("300000"), "taker": D("0.0009")}
    assert t._facts(A, COIN)["bounds"] == mg.market_bounds(t.meta(COIN), COIN)


def test_a_builder_s_modify_order_on_fees_above_0_1_percent_is_refused(t):  # noqa: F811
    from tests.test_orders_hip3 import Builder, play
    from tests.test_orders_limit import LimitDesk
    from tests.test_orders_relay import enable
    t.hl = t.hl_ = Builder()
    t.hl_.fee_scale = "3.0"                                # rawr's: 0.27 %
    t.desk = LimitDesk()
    enable(t)
    t.hl_.sent.clear()
    assert play(t, "enter") == (200, {"done": True, "say": None})
    t.hl_.sent.clear()
    assert play(t, "modify", key="entry", price="10.25") == (
        409, {"say": "Fees above 0.1 % on this market: its taker is 0.27 %"}) and t.hl_.sent == []
