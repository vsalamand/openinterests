"""A RECORD HYPERLIQUID NO LONGER HOLDS, RETIRED AT THE NEXT GESTURE ON ITS MARKET (lot L4, part B-2; Fable's plan of
2026-11-20). The journal retires a trade's record once its own fills prove it flat (B-1) — never a limit's: fills never
prove a rest left the book. The relay, at the start of a gesture, reads the account fresh: its position flat, none of the
record's orders resting, then its position flat AGAIN, read after its orders — the record retired, a limit's too, and the
gesture judged without it (« Nothing to cancel », « Nothing to close »). UNKNOWN is never FLAT: a read failed, an order
of the record still resting, a limit filled between the two reads, a browser's reads, a record written since, a
sequence under way — nothing retired."""
from __future__ import annotations

from decimal import Decimal as D

import pytest

from openinterests.orders import relay as RL
from openinterests.orders import sequences as S
from tests.test_orders_limit import LimitDesk, placed
from tests.test_orders_relay import A, call, t  # noqa: F401 — the fixture
from tests.test_orders_sequences import Desk, own, run


@pytest.fixture
def limit(t):  # noqa: F811
    from tests.test_orders_relay import enable
    t.desk = LimitDesk()
    enable(t)
    t.hl_.sent.clear()
    return t


@pytest.fixture
def market(t):  # noqa: F811
    from tests.test_orders_relay import enable
    t.desk = Desk()
    enable(t)
    t.hl_.sent.clear()
    return t


def _reads(t, kind):
    """The reads of `kind` the relay made, counted from now."""
    info, seen = t.hl_.info, []

    def counted(body):
        seen.append(body["type"])
        return info(body)
    t.hl_.info = counted
    return lambda: seen.count(kind)


def test_a_limit_cancelled_elsewhere_is_nothing_to_cancel_and_its_record_retired(limit):
    """B-T6: the rest cancelled outside our pages, nothing filled — « Cancel » finds nothing, the record goes."""
    placed(limit)
    limit.hl_.resting.clear()                              # cancelled on Hyperliquid's own app, its stop with it
    assert run(limit, "cancel") == (409, {"say": "Nothing to cancel"}) and limit.hl_.sent == []
    assert own(limit).opened("AVAX") is None
    assert own(limit).journaled()[1] == set()              # the journal no longer holds it live: « not filled » next


def test_a_limit_filled_then_stopped_page_closed_is_retired_at_the_next_gesture(limit):
    placed(limit)
    limit.hl_.fill_rest(D("1.5"))                          # filled whole, nobody there
    limit.hl_.position = D(0)                              # then its stop triggered: flat, its stop and Target gone
    limit.hl_.resting.clear()
    assert run(limit, "close") == (409, {"say": "Nothing to close"})
    assert own(limit).opened("AVAX") is None


def test_a_market_trade_stopped_page_closed_is_retired_at_the_next_gesture(market):
    assert run(market, "enter") == (200, {"done": True, "say": None})
    assert own(market).opened("AVAX") is not None
    market.hl_.position = D(0)                             # its stop triggered: flat, its Target with it
    market.hl_.resting.clear()
    assert run(market, "close") == (409, {"say": "Nothing to close"})
    assert own(market).opened("AVAX") is None


def test_a_new_entry_after_a_record_left_is_placed_with_its_own_record(market):
    assert run(market, "enter") == (200, {"done": True, "say": None})
    first = own(market).opened("AVAX")
    market.hl_.position = D(0)
    market.hl_.resting.clear()
    market.clock_.t += 60
    assert run(market, "enter") == (200, {"done": True, "say": None})
    assert own(market).opened("AVAX")["at"] != first["at"]


def test_a_record_s_stop_still_resting_keeps_it(market):
    assert run(market, "enter") == (200, {"done": True, "say": None})
    market.hl_.position = D(0)                             # flat, its stop and Target not cancelled yet
    assert market.hl_.resting
    run(market, "close")
    assert own(market).opened("AVAX") is not None


def test_a_market_trade_s_target_alone_resting_keeps_its_record(market):
    """Codex adversarial review of 581910da: a Market's record never named its Target — flat, its stop gone, its
    Target still resting: any order on its market keeps the record (one trade a market)."""
    assert run(market, "enter") == (200, {"done": True, "say": None})
    market.hl_.position = D(0)
    market.hl_.resting = {k: v for k, v in market.hl_.resting.items() if v.get("tpsl") == "tp"}
    assert len(market.hl_.resting) == 1
    run(market, "close")
    assert own(market).opened("AVAX") is not None
    market.hl_.resting.clear()                            # nothing at all rests: then gone
    run(market, "close")
    assert own(market).opened("AVAX") is None


def test_a_limit_filled_between_its_two_reads_is_never_taken_for_gone(limit):
    """Its position read flat, then its orders read — the limit filled meanwhile, gone from the book: the position read
    again after them is held — the record kept, « Cancel » finding nothing to cancel."""
    placed(limit)
    info = limit.hl_.info

    def filling(body):
        if body["type"] == "frontendOpenOrders" and "orig" in str(limit.hl_.resting):
            limit.hl_.fill_rest(D("1.5"))                  # filled whole as its orders are read
            limit.hl_.resting.clear()                      # its stop and Target unlisted too: the third read alone
        return info(body)
    limit.hl_.info = filling
    assert run(limit, "cancel") == (409, {"say": "Nothing to cancel"})
    assert limit.hl_.position == D("1.5") and own(limit).opened("AVAX") is not None


def test_a_limit_filled_between_its_two_reads_is_closed_on_the_position_read_again(limit):
    """Codex adversarial review of 581910da: the position read again is the one the gesture is judged on — « Close »
    closes what it found, never « Nothing to close » over the flat read before it."""
    placed(limit)
    info = limit.hl_.info

    def filling(body):
        if body["type"] == "frontendOpenOrders" and "orig" in str(limit.hl_.resting):
            limit.hl_.fill_rest(D("1.5"))
            limit.hl_.resting.clear()
        return info(body)
    limit.hl_.info = filling
    assert run(limit, "close") == (200, {"done": True, "say": "Closed"})
    assert limit.hl_.position == 0


def test_a_position_answer_without_its_positions_is_unread_never_flat(market):
    """Codex adversarial review of 581910da: `{}` answered for the account's state — never taken for flat."""
    assert run(market, "enter") == (200, {"done": True, "say": None})
    market.hl_.resting.clear()
    info = market.hl_.info
    market.hl_.info = lambda b: {} if b["type"] == "clearinghouseState" else info(b)
    status, _ = run(market, "close")
    assert status != 200 and own(market).opened("AVAX") is not None


def test_the_position_is_read_again_after_the_orders_never_from_the_request_s_memo(market):
    assert run(market, "enter") == (200, {"done": True, "say": None})
    market.hl_.position = D(0)
    market.hl_.resting.clear()
    states = _reads(market, "clearinghouseState")
    run(market, "close")
    assert states() >= 2 and own(market).opened("AVAX") is None


def test_nothing_is_retired_when_its_orders_are_unread(limit):
    placed(limit)
    limit.hl_.resting.clear()
    info = limit.hl_.info
    limit.hl_.info = lambda b: (_ for _ in ()).throw(OSError("down")) if b["type"] == "frontendOpenOrders" else info(b)
    status, _ = run(limit, "cancel")
    assert status != 200 and own(limit).opened("AVAX") is not None


def test_nothing_is_retired_when_the_position_read_again_is_unread(market):
    assert run(market, "enter") == (200, {"done": True, "say": None})
    market.hl_.position = D(0)
    market.hl_.resting.clear()
    info, n = market.hl_.info, []

    def second_down(body):
        if body["type"] == "clearinghouseState":
            n.append(1)
            if len(n) >= 2:
                raise OSError("down")
        return info(body)
    market.hl_.info = second_down
    status, _ = run(market, "close")
    assert status != 200 and own(market).opened("AVAX") is not None


def test_nothing_is_retired_from_a_browser_s_reads(market):
    """B-T5: a view's reads are the browser's (`Trading.shown`) — never what retires a record."""
    assert run(market, "enter") == (200, {"done": True, "say": None})
    market.hl_.position = D(0)
    market.hl_.resting.clear()
    tr, rec = market, own(market).opened("AVAX")
    tr._tl.shown = {"account": A, "given": {}, "kept": {}, "wanted": [], "used": [], "took": set(), "fill": True,
                    "once": (), "seen": set()}
    try:
        f = tr._facts(A, "AVAX")
        tr._retire_if_gone(A, "AVAX", rec, f, own(market))
    finally:
        tr._tl.shown = None
    assert own(market).opened("AVAX") is not None


def test_retire_as_read_takes_only_the_record_read_never_one_written_since_nor_under_a_sequence(market):
    assert run(market, "enter") == (200, {"done": True, "say": None})
    st = own(market)
    rec = st.opened("AVAX")
    assert st.retire_as_read("AVAX", dict(rec, stop="9.9")) is False and st.opened("AVAX") == rec
    assert st.retire_as_read("AVAX", {}) is False
    assert st.begin(S.close("AVAX", 1), 1)
    assert st.retire_as_read("AVAX", rec) is False and st.opened("AVAX") == rec
    st.put(None, was=st.sequence(), say=None)
    assert st.retire_as_read("AVAX", rec) is True and st.opened("AVAX") is None
    assert st.retire_as_read("AVAX", rec) is False


def test_the_journal_still_never_retires_a_limit(limit):
    """B-1's exclusion stands: only the relay's fresh read retires a limit's record."""
    placed(limit)
    rec = own(limit).opened("AVAX")
    assert own(limit).retire("AVAX", at=rec["at"], cloid=rec["cloid"]) is False


@pytest.mark.parametrize("answer", [{}, "", [{}]])
def test_a_malformed_list_of_orders_is_unread_never_no_order(limit, answer):
    """Codex adversarial review of 29789a01: a limit resting, its orders answered `{}`, `""` or `[{}]` — never « no
    order resting »: the record kept, the gesture unavailable."""
    placed(limit)
    info = limit.hl_.info
    limit.hl_.info = lambda b: answer if b["type"] == "frontendOpenOrders" else info(b)
    status, _ = run(limit, "cancel")
    assert status != 200 and own(limit).opened("AVAX") is not None
    assert len(limit.hl_.resting) == 3


@pytest.mark.parametrize("second", ["live", "down", "malformed"])
def test_the_orders_read_again_must_be_none_before_anything_is_retired(market, second):
    """Codex adversarial review of b6fd37be: the orders read again after the position — an order resting by then, a
    read failed or malformed — retire nothing."""
    assert run(market, "enter") == (200, {"done": True, "say": None})
    market.hl_.position = D(0)
    kept, market.hl_.resting = dict(market.hl_.resting), {}
    info, n = market.hl_.info, []

    def orders(body):
        if body["type"] == "frontendOpenOrders":
            n.append(1)
            if len(n) == 2:
                if second == "down":
                    raise OSError("down")
                if second == "malformed":
                    return {}
                market.hl_.resting = kept                  # placed meanwhile
        return info(body)
    market.hl_.info = orders
    run(market, "close")
    assert len(n) >= 2 and own(market).opened("AVAX") is not None
