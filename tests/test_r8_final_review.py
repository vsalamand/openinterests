"""THE ADVERSARIAL REVIEW OF R8'S FINAL TEXT AGAINST THE CODE (framing 74, lot 4, `openinterests-reviews/74-ecran-de-trading/
CADRAGE.md`; `REVISION-CONTRAT-R8-PROPOSEE.md`): five findings read at ef36d20a, each reproduced here under R8 (the
contract's switch forced in the test, `revision.CONTRACT`; the code's R8 since 2026-11-29).

1. « Modify order » of a limit without a stop: its value judged again against the trading capital ÷ the price (R8 §2.2),
   on the Profile as it is now — refused above it, « Max $x », never a smaller size in silence (the ticket's own rule,
   `sizing._typed_size`).
2. An account not read whole: entries refused, its true cause said — never « New orders paused » / « A position has no
   stop », a pause R8 no longer has. Under R7 nothing changes.
3. « Copy trade » whose stop is emptied: no longer the idea's — its origin and its bound gone, a manual trade.
4. A Market entry with its Target and no stop, kept by a recovery (`keep`): its Target, confirmed, kept.
5. A PROTECT step refused carrying its Target alone: never « Stop not placed » — « Not placed », the entry's: never
   « Target not placed » either, an end that leaves an entry placed (its record written, its ticket consumed)."""
from __future__ import annotations

from decimal import Decimal as D

import pytest

from openinterests.account import files as account_files
from openinterests.execution.execution import REJECTED
from openinterests.orders import revision
from openinterests.orders import sequences as SQ
from tests.profile_scene import set_profile
from tests.test_orders_manage import play
from tests.test_orders_relay import A, t  # noqa: F401 — the fixture
from tests.test_orders_sequences import PLAN, own, run
from tests.test_ticket_optional_levels import _desk
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam


@pytest.fixture
def r8(monkeypatch):
    monkeypatch.setattr(revision, "CONTRACT", "R8")


# -- 1 ----------------------------------------------------------------------------------------------------------------

def test_r8_modify_order_of_a_limit_without_a_stop_above_the_trading_capital_is_refused(t, r8):  # noqa: F811
    """The review's case, scaled to the double's book (mid 10.5): a limit bought at 10.2 for 1.5 ($15.30), the trading
    capital $15.50 — modified to 10.4, $15.60: above the capital ÷ the price, refused « Max $15.50 », nothing sent."""
    with account_files.account(A):
        set_profile(t.root, "15.5")
    _desk(t, stop=None, target=None, limit="10.2", gtc=True)
    assert run(t, "enter") == (200, {"done": True, "say": None})
    t.hl_.sent.clear()
    status, r = play(t, "modify", key="entry", price="10.4")
    assert status == 409 and r["say"] == "Max $15.50", r
    assert t.hl_.sent == [] and own(t).opened("AVAX")["limit"] == "10.2"
    #: WITHIN IT, AS BEFORE
    assert play(t, "modify", key="entry", price="10.3")[1]["say"] == "Order updated"


# -- 2 ----------------------------------------------------------------------------------------------------------------

def _unseen(t, monkeypatch):  # noqa: F811
    from openinterests.orders.relay import Unseen

    def unread(account):
        raise Unseen("a discovery cut short")
    monkeypatch.setattr(t, "unprotected", unread)


def test_r8_an_account_not_read_whole_refuses_entries_with_its_true_cause(t, r8, monkeypatch):  # noqa: F811
    """The pause's word and its ⓘ are a position without a stop's — R8 has no such pause: an account not read whole is
    refused, said so; the Portfolio pill says the same."""
    from openinterests.app import asset_page, portfolio_page
    from openinterests.orders.relay import Unseen
    _desk(t)
    _unseen(t, monkeypatch)
    with pytest.raises(Unseen):
        t.paused(A)
    assert asset_page.blocked(asset_page.ACCOUNT_UNREAD) == ("The account could not be read", None)
    state = portfolio_page.entries_state(t, A)
    assert state == {"open": False, "unread": True}


def test_r7_an_account_not_read_whole_is_still_new_orders_paused(t, monkeypatch, r7):  # noqa: F811
    from openinterests.app import portfolio_page
    _desk(t)
    _unseen(t, monkeypatch)
    assert portfolio_page.entries_state(t, A) is None                 # « New orders paused », as today


def test_r8_the_ticket_s_why_for_an_account_not_read_whole(r8):
    """`Desk._entries_why`: under R8 an account unread names itself; under R7 (below) it is the pause, as today."""
    from openinterests.app import web_decide
    from openinterests.orders.relay import Unseen

    class Trading:
        def paused(self, account):
            raise Unseen("cut short")
    desk = web_decide.Desk.__new__(web_decide.Desk)
    desk.trading = Trading()
    from openinterests.app import asset_page
    assert desk._entries_why(A) == asset_page.ACCOUNT_UNREAD
    revision.CONTRACT = "R7"
    assert desk._entries_why(A) == asset_page.PAUSED


# -- 3 ----------------------------------------------------------------------------------------------------------------

def test_r8_copy_trade_whose_stop_is_emptied_is_no_longer_the_idea_s(tmp_path, r8):
    from openinterests.orders import manual
    origin = {"idea": "i-1", "strategy": "s", "name": "Breakout", "version": 1, "close_ms": 1, "sha256": "0" * 64,
              "parts": [{"role": "setup"}]}
    d = manual.save_draft(tmp_path, "AVAX", {"kind": "limit", "entry": "10.4", "bound": "10.4", "stop": "10",
                                             "target": "12", "origin": origin}, now_ms=1)
    assert d.get("origin") and d.get("bound") == "10.4"
    d = manual.save_draft(tmp_path, "AVAX", {"stop": ""}, now_ms=2)
    assert "origin" not in d and "bound" not in d and "stop" not in d
    assert d["entry"] == "10.4" and d["target"] == "12"


# -- 4 ----------------------------------------------------------------------------------------------------------------

def test_r8_a_market_s_target_without_a_stop_kept_by_a_recovery_is_kept(r8):
    seq = SQ.entry(dict(PLAN, coin="AVAX", stop=None), 1)
    c = seq["cloids"]["target"]
    seq = dict(seq, step=SQ.UNPROTECT, keep=True, placed=[c, seq["cloids"]["entry"]])
    f = {"position": D("1.5"), "listed": {9: {"cloid": c, "tp": True, "sl": False, "pos": True, "b": False,
                                              "px": "12", "sz": "0"}}}
    assert SQ.covers(seq, f) == {9} and SQ.leftover(seq, f) == []


# -- 5 ----------------------------------------------------------------------------------------------------------------

def test_r8_a_protect_step_carrying_its_target_alone_refused_says_not_placed(r8):
    seq = dict(SQ.entry(dict(PLAN, coin="AVAX", stop=None), 1), step=SQ.PROTECT)
    assert SQ.guard(seq) == ["target"]
    assert SQ.after(seq, [{"outcome": REJECTED}], {"position": D(0), "listed": {}}) == (None, SQ.NOT_PLACED)


def test_r8_a_market_s_target_alone_refused_records_no_trade_and_keeps_its_ticket(t, r8):  # noqa: F811
    """The second adversarial pass on correction 5: « Target not placed » is an entry's end that leaves it placed — a
    record written, the ticket consumed, for an entry never sent. Refused, nothing recorded."""
    _desk(t, stop=None)
    t.hl_.refuse_tpsl = {"tp"}
    status, out = run(t, "enter")
    assert out["say"] == SQ.NOT_PLACED and own(t).opened("AVAX") is None and t.hl_.position == 0


def test_r8_portfolio_s_pill_never_says_paused_for_an_account_history_unread(r8):
    """The second adversarial pass on correction 2: Portfolio's value history unread (`known` false) is no pause — R8 has
    none."""
    from openinterests.app import portfolio_page
    assert portfolio_page.account_line({"open": True}, known=False) == ""
    assert "New orders paused" not in portfolio_page.head(None, now_ms=1)


def test_r8_an_unreadable_profile_is_never_no_trading_capital(t, r8, monkeypatch):  # noqa: F811
    """The second adversarial pass on correction 1: a Profile that does not read is never « no capital set » — the
    modify refused unread, nothing sent."""
    from openinterests.account import profile
    with account_files.account(A):
        set_profile(t.root, "15.5")
    _desk(t, stop=None, target=None, limit="10.2", gtc=True)
    assert run(t, "enter") == (200, {"done": True, "say": None})
    t.hl_.sent.clear()
    with account_files.account(A):
        profile.profile_path(t.root).write_text("{not json")
    status, r = play(t, "modify", key="entry", price="10.4")
    assert status != 200 or r.get("say") != "Order updated"
    assert t.hl_.sent == []
