"""A LIMIT ENTRY ON THE WRONG SIDE OF THE PRICE IS REFUSED (Mainnet, 2026-11-25).

Seen twice that day on Hyperliquid (historicalOrders of the account): at 14:39:01Z an AAVE short entered as a LIMIT at
90.0 while AAVE stood at ~90.74 — sent `Gtc`, marketable, filled at once as a taker at 90.737; at 15:12:24Z a BTC long
entered as a LIMIT buy at 59 000 while BTC stood at ~57 900 — filled at once at 57 897. Each time the trader believed he
was waiting for his price; nothing in the ticket compared the limit with the price.

Vincent, that day: « non pas de enter now at market, c'est un doublon avec market buy. En revanche il faut refuser un
limit buy s'il ne correspond à ce qui est voulu par le user oui ».

The rule (`moves.limit_refusal`): a buy limit at or above the best ask, a sell limit at or below the best bid, fills at
once — refused, its one sentence said, nothing signed. At the ticket (the book its quote reads), at the press of a signed
« Place order » (the book that press reads) and at « Modify order » (the mid it always judged on). Never refused: a market
entry, an exit or a protection; nor a limit the price reaches after its press — that is its fill; nor « Copy trade »'s
limit at its idea's bound, which fills at once by design (Trade Ideas mandate §5.3)."""
from __future__ import annotations

from decimal import Decimal as D

import pytest

from openinterests.app import web_decide
from openinterests.orders import moves
from tests.test_asset_page import scene
from tests.test_orders_desk import B, _as_b, _enabled, _signed_in
from tests.test_signed_requote import _press, _ready
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam

BUY, SELL = "A buy limit sits below the price.", "A sell limit sits above the price."


def _panel(s, coin="AVAX") -> str:
    return s.desk.asset_page(coin.lower()).split('id="oiprep"')[1].split("</div></div></div></div>")[0]


def test_its_two_sentences():
    assert (moves.BUY_ABOVE, moves.SELL_UNDER) == (BUY, SELL)


@pytest.mark.parametrize("short,limit,price,why", (
    (False, "59000", "57900", BUY),          # the BTC long of 15:12:24Z: a buy above the ask
    (False, "57900", "57900", BUY),          # at the ask: it fills at once too
    (False, "57000", "57900", None),         # under it: it rests
    (True, "90.0", "90.74", SELL),           # the AAVE short of 14:39:01Z: a sell under the bid
    (True, "90.74", "90.74", SELL),          # at the bid
    (True, "91", "90.74", None),             # above it: it rests
))
def test_the_rule(short, limit, price, why):
    assert moves.limit_refusal(short=short, limit=limit, price=price) == why


def test_the_btc_shape_a_buy_limit_above_the_price_is_refused_at_the_ticket(tmp_path, sdk_types):
    s = scene(tmp_path)                                      # AVAX at 10.5, its ask too
    s.desk.prepare("AVAX", {"kind": "limit", "entry": "11", "stop": "10", "target": "12"})
    st = s.desk.asset("AVAX")
    assert st["why"] == BUY and not (st["figures"] or {}).get("quote")
    panel = _panel(s)
    #: THE TICKET'S REFUSAL AS ANY OTHER: its sentence above « Place order », greyed — no panel, no other word
    assert f'<div class="why">{BUY}</div>' in panel and 'data-go="place" disabled' in panel
    #: AND APPROVE, THE TRADER'S PRESS, WRITES NOTHING
    got = s.desk.approve_asset("AVAX")
    assert got["ok"] is False and got["say"] == BUY and got["state"].get("plan_id") is None


def test_the_aave_shape_a_sell_limit_under_the_price_is_refused_at_the_ticket(tmp_path, sdk_types):
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"direction": "short", "kind": "limit", "entry": "10", "stop": "11", "target": "9"})
    st = s.desk.asset("AVAX")
    assert st["why"] == SELL and not (st["figures"] or {}).get("quote")
    assert f'<div class="why">{SELL}</div>' in _panel(s)


def test_a_limit_at_the_price_is_refused_and_one_on_its_side_rests_as_before(tmp_path, sdk_types):
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"kind": "limit", "entry": "10.5", "stop": "10", "target": "12"})
    assert s.desk.asset("AVAX")["why"] == BUY
    s.desk.prepare("AVAX", {"entry": "10.2"})
    st = s.desk.asset("AVAX")
    assert not st["why"] and st["figures"]["quote"]["limit_px"] == "10.2" and not st["figures"].get("at_quote")
    s.desk.prepare("AVAX", {"direction": "short", "kind": "limit", "entry": "10.8", "stop": "11", "target": "9"})
    st = s.desk.asset("AVAX")
    assert not st["why"] and st["figures"]["quote"]["limit_px"] == "10.8"


def test_a_market_entry_is_never_refused(tmp_path, sdk_types):
    s = scene(tmp_path)
    for draft in ({"kind": "market", "stop": "10", "target": "12"},
                  {"direction": "short", "kind": "market", "stop": "11", "target": "9"}):
        s.desk.prepare("AVAX", draft)
        st = s.desk.asset("AVAX")
        assert not st["why"] and st["figures"]["quote"], st


def test_without_a_size_the_ticket_says_it_on_the_price_it_read(tmp_path, sdk_types):
    """No risk set, so no quote: the price the page read decides — nothing else read for it."""
    import json
    from pathlib import Path
    from openinterests.account import profile
    s = scene(tmp_path)
    profile.profile_path(Path(s.desk.service._momentum)).write_text(json.dumps({"allocated_usd": "500"}))
    s.desk.prepare("AVAX", {"kind": "limit", "entry": "11", "stop": "10", "target": "12"})
    st = s.desk.asset("AVAX")
    assert st["why"] == BUY and not st["figures"].get("qty")


def _copied(s, coin="AVAX", direction="long", entry="11", target=None, **k) -> dict:
    """AN IDEA « Copy trade » IS PRESSED ON: closed at the scene's last hour, living ten hours more."""
    from tests.test_ideas_use_plan import _idea, _living
    plan = ({"entry": entry, "stop": "10", "target": target or "12", "r": "2"} if direction == "long"
            else {"entry": entry, "stop": "12", "target": target or "9", "r": "2"})
    return _idea(direction, coin=coin, id="i", name="Spot bid · Breakout", strategy="spot-bid-breakout", plan=plan,
                 **{**_living(s), **k})


def _held(s, *items) -> None:
    from tests.test_ideas_use_plan import _held as held
    held(s, *items)


def test_copy_trade_s_bound_keeps_filling_at_once_a_price_changed_by_hand_does_not(tmp_path, sdk_types):
    """« Copy trade » prepares a limit at its idea's bound: inside it, the order fills at once, never beyond the bound —
    by design (Trade Ideas mandate §5.3). The Entry changed by hand is the trader's own price: refused on the wrong side."""
    from openinterests.app import idea_card
    s = scene(tmp_path)
    idea = _copied(s)
    _held(s, idea)
    s.desk.prepare("AVAX", idea_card.plan_of(idea))
    st = s.desk.asset("AVAX")
    assert not st["why"] and st["figures"].get("at_quote") is True and st["figures"]["quote"]
    s.desk.prepare("AVAX", {"entry": "10.9"})               # typed: the idea's origin kept, the price his own
    st = s.desk.asset("AVAX")
    assert st["draft"].get("origin") and st["why"] == BUY
    s.desk.prepare("AVAX", {"entry": "11"})                 # typed back to the bound's figure: still his own
    assert s.desk.asset("AVAX")["why"] == BUY


def test_a_price_typed_while_copy_trade_is_in_flight_is_merged_and_refused(tmp_path, sdk_types):
    """Codex adversarial review of f48cdbd5: while a save is in flight the page merges the next changes into one
    (`asset_page`, `pending`) — « Copy trade » then an Entry typed reach the desk as ONE change, its origin with a price
    the trader typed. The bound travels apart from the Entry: that price is his own, refused."""
    from openinterests.app import idea_card
    s = scene(tmp_path)
    idea = _copied(s)
    _held(s, idea)
    s.desk.prepare("AVAX", dict(idea_card.plan_of(idea), entry="10.9"))
    st = s.desk.asset("AVAX")
    assert st["draft"].get("origin") and st["draft"]["entry"] == "10.9" and st["why"] == BUY


def _without_levels(change: dict) -> dict:
    """« Copy trade »'s change, its origin stripped of the idea's end and levels — which `manual._origin` accepts (an
    origin from before the rule), and which the dead-idea guard then never reads (`recs.as_plan`)."""
    o = {k: v for k, v in change["origin"].items() if k not in ("valid_until_ms", "stop", "target", "network")}
    return dict(change, origin=o)


#: A BOUND THE PAGE FORGES (Codex adversarial reviews of #1540): the origin and the bound are the page's — the server's
#: book of ideas says what the idea's bound is, its market, its side, its end and its levels. Each case: `(the ideas the
#: server holds, the change the page sends)`; each forged pass is refused as any limit on the wrong side.
FORGED = {
    #: an idea the server does not hold
    "absent": lambda s: ((), _copied(s)),
    #: the idea held, its bound another — on the price's right side, 10.2 under 10.5
    "another bound": lambda s: ((_copied(s, entry="10.2"),), _copied(s)),
    #: the idea held, of another market
    "another market": lambda s: ((_copied(s, coin="BTC"),), _copied(s)),
    #: the idea held, ended at its stop
    "ended": lambda s: ((_copied(s, end={"reason": "stop", "at_ms": 1}),), _copied(s)),
    #: the idea held, the other side's: a Short whose bound 11 is above the price, as a Short's is
    "another side": lambda s: ((_copied(s, direction="short"),), _copied(s)),
    #: the idea held, past its validity end before the hourly pass marks it ended (Codex adversarial review of 44b5eb77)
    "expired": lambda s: ((x := _copied(s, close_ms=s.now_ms() - 10 * 3_600_000, valid_until_ms=s.now_ms() - 1),), x),
    #: the idea held, its Target moved in the page's origin: the dead-idea guard would judge other levels
    "levels moved": lambda s: ((_copied(s),), _copied(s, target="13")),
}


@pytest.mark.parametrize("case", sorted(FORGED) + ["levels left out"])
def test_a_bound_the_page_forges_is_refused_as_any_wrong_side_limit(tmp_path, sdk_types, case):
    """The page sends « Copy trade »'s change — its origin naming idea « i », its bound beside an Entry of 11, above the
    ask of 10.5 —, but the idea the server holds says otherwise: refused at the ticket, Approve writes nothing."""
    from openinterests.app import idea_card
    s = scene(tmp_path)
    if case == "levels left out":
        idea = _copied(s)
        held, change = (idea,), _without_levels(idea_card.plan_of(idea))
    else:
        held, page = FORGED[case](s)
        change = idea_card.plan_of(page)
    _held(s, *held)
    s.desk.prepare("AVAX", change)
    st = s.desk.asset("AVAX")
    assert st["draft"].get("origin") and st["draft"].get("bound") == "11"      # the page's pass, as it sent it
    assert st["why"] == BUY and not (st["figures"] or {}).get("quote")
    got = s.desk.approve_asset("AVAX")
    assert got["ok"] is False and got["say"] == BUY and got["state"].get("plan_id") is None


# -- signed: the ticket, its press, the entry's own step ---------------------------------------------------------

def test_signed_a_quote_kept_for_a_refused_ticket_is_refused_at_the_press_nothing_signed(tmp_path, monkeypatch,
                                                                                         sdk_types):
    """A page cannot bypass the ticket: the quote the desk computed before refusing it, pressed, is refused at the
    relay's prepare of « enter » — nothing prepared, nothing sent."""
    s = _signed_in(scene(tmp_path), monkeypatch)
    _enabled(s)
    _as_b(s, s.desk.prepare, "AVAX", {"kind": "limit", "entry": "11", "stop": "10", "target": "12"})
    v = _as_b(s, s.desk.asset_view, "AVAX")
    assert v["state"]["why"] == BUY and f'<div class="why">{BUY}</div>' in v["panel"]
    shown = _as_b(s, lambda: list(s.desk._per_account("shown").get("AVAX") or {}))
    assert shown                                             # computed, then refused: kept all the same
    assert _press(s, shown[-1])[:2] == (409, {"say": BUY}) and s.hl.sent == []
    from openinterests.orders import state as ST
    assert ST.State(s.root, B, "testnet").sequence() is None


@pytest.mark.parametrize("short", (False, True))
def test_signed_the_price_crossing_the_limit_before_the_press_refuses_it(tmp_path, monkeypatch, sdk_types, short):
    draft = ({"direction": "short", "kind": "limit", "entry": "10.7", "stop": "11", "target": "9"} if short
             else {"kind": "limit", "entry": "10.4", "stop": "10", "target": "12"})
    s, q = _ready(tmp_path, monkeypatch, draft=draft)
    assert q["limit_px"] == draft["entry"]
    s.tn.book.tick("AVAX", D("10.8") if short else D("10.3"))   # the bid above the sell, the ask under the buy
    assert _press(s, q["id"])[:2] == (409, {"say": SELL if short else BUY}) and s.hl.sent == []


def test_signed_a_valid_limit_is_pressed_and_the_price_reaching_it_later_is_its_fill(tmp_path, monkeypatch, sdk_types):
    """Valid at its press, the limit is prepared; the price reaching it at the entry's own step is never a refusal."""
    s, q = _ready(tmp_path, monkeypatch, draft={"kind": "limit", "entry": "10.4", "stop": "10", "target": "12"})
    status, out, _h = _press(s, q["id"])
    assert status == 200 and out.get("id")
    s.tn.book.tick("AVAX", D("10.3"))                        # the ask now under the limit pressed
    assert _as_b(s, s.desk.entry_still, "AVAX", q["id"]) == ""


def _pressed_after_the_price_crossed(tmp_path, monkeypatch, held: bool):
    """« Copy trade » on a Long whose bound 10.4 rests under the ask of 10.5, quoted; the ask falls to 10.3 before the
    press — the bound's pass, if any, lets it fill at once. The idea's own end is judged elsewhere
    (`test_lot5a_idea_dead_guard`): alive here."""
    from openinterests.app import idea_card
    from openinterests.ideas import idea_dead
    monkeypatch.setattr(idea_dead, "why", lambda *a, **k: None)
    s = _signed_in(scene(tmp_path), monkeypatch)
    idea = _copied(s, entry="10.4")
    if held:
        _held(s, idea)
    s, q = _ready(tmp_path, monkeypatch, draft=idea_card.plan_of(idea), s=s)
    assert q["limit_px"] == "10.4"
    s.tn.book.tick("AVAX", D("10.3"))
    return s, _press(s, q["id"])


def test_signed_a_forged_bound_does_not_pass_the_press(tmp_path, monkeypatch, sdk_types):
    s, got = _pressed_after_the_price_crossed(tmp_path, monkeypatch, held=False)
    assert got[:2] == (409, {"say": BUY}) and s.hl.sent == []


def test_signed_copy_trade_s_bound_held_by_the_server_passes_the_press(tmp_path, monkeypatch, sdk_types):
    s, got = _pressed_after_the_price_crossed(tmp_path, monkeypatch, held=True)
    assert got[0] == 200 and got[1].get("id"), got


def test_signed_a_quote_shown_before_an_origin_was_attached_is_no_longer_the_preparation_s(tmp_path, monkeypatch,
                                                                                          sdk_types):
    """Codex adversarial review of 10075c88: a resting limit quoted without an idea, then a real idea's origin and bound
    attached without changing a price — the old quote, whose plan carries no idea levels, pressed after the price
    crossed passed the bound's pass while the dead-idea guard read nothing. A quote is its preparation's with its origin
    and bound: attaching them makes it « New figures »; any press judges the idea on its own levels."""
    from openinterests.app import idea_card
    from openinterests.ideas import idea_dead
    judged = []
    monkeypatch.setattr(idea_dead, "why", lambda root, plan, *a, **k: judged.append(plan.get("idea_levels")))
    s = _signed_in(scene(tmp_path), monkeypatch)
    idea = _copied(s, entry="10.4")
    _held(s, idea)
    s, q = _ready(tmp_path, monkeypatch, draft={"kind": "limit", "entry": "10.4", "stop": "10", "target": "12"}, s=s)
    change = idea_card.plan_of(idea)
    _as_b(s, s.desk.prepare, "AVAX", {"origin": change["origin"], "bound": change["bound"]})
    assert _as_b(s, s.desk.entry_plan, "AVAX", q["id"]) == (None, web_decide.NEW_FIGURES)
    s.tn.book.tick("AVAX", D("10.3"))
    status, _out, _h = _press(s, q["id"])
    assert status != 200 or (judged and all(judged)), (status, judged)
