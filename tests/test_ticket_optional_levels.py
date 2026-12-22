"""THE TICKET'S OPTIONAL LEVELS, EVERY ORDER CASE (framing 74, lot 4, `openinterests-reviews/74-ecran-de-trading/
CADRAGE.md` §4.4, §5, criteria 6, 11, 12; Vincent, 2026-11-27, « ok » on the decision page v3: « stop et target
optionnels : un market buy avec juste une entrée, pareil pour un limit »).

4A — THE TARGET OPTIONAL, NO REVISION (R7 never requires a Target): a Market's PROTECT places its stop alone; a limit
rests alone (`grouping: "na"`), its answer one status, never a second read; « Cancel » filled in part places nothing,
keeps the stop and the record; « Modify order » keeps no Target; Portfolio and the order on the book draw « — ».
4B — THE STOP OPTIONAL, ONLY UNDER R8 (`orders.revision.stop_optional`, the contract's revision the code applies —
`docs/CONTRAT-CAPITAL.md`, R8 since 2026-11-29): without a stop the size typed sizes the order, no max loss
applies, its leverage the one chosen or Hyperliquid's held; no PROTECT when it carries no protection; a position without
a stop no longer pauses new entries, the account still read whole (unread, refused); a stop set after names the risk
« Move stop » keeps; a strategy's trade keeps its stop. UNDER R7 (pinned by the `r7` fixture) every one of these is
refused as before.

Over Hyperliquid's double (`tests/test_orders_relay.Hyperliquid`), the page's loop played (`tests/test_orders_sequences.run`);
the signed ticket over the desk's scene (`tests/test_orders_desk`)."""
from __future__ import annotations

import re
from decimal import Decimal as D

import pytest

from openinterests.orders import relay as RL
from openinterests.orders import revision
from openinterests.orders import sequences as SQ
from tests.test_orders_manage import play
from tests.test_orders_relay import A, enable, t  # noqa: F401 — the fixture
from tests.test_orders_sequences import PLAN, Desk, kinds, own, run
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam


@pytest.fixture
def r8(monkeypatch):
    """CAPITAL CONTRACT R8 APPLIED (in force since Vincent wrote it into the contract, 2026-11-29)."""
    monkeypatch.setattr(revision, "CONTRACT", "R8")


class PlanDesk(Desk):
    """The desk's answers, the ticket's figures `plan`."""

    def __init__(self, plan):
        super().__init__()
        self.plan = plan

    def entry_plan(self, coin, quote):
        return (dict(self.plan), "") if quote == "q1" else (None, "New figures — confirm again.")


def _desk(t, **plan):  # noqa: F811
    t.desk = PlanDesk({k: v for k, v in dict(PLAN, **plan).items() if v is not None})
    enable(t)
    t.hl_.sent.clear()
    return t


def _orders(t, i):
    return [(w["t"].get("trigger", {}).get("tpsl") or w["t"]["limit"]["tif"], w["p"], w["s"])
            for w in t.hl_.sent[i]["action"]["orders"]]


# -- 4A: the Target optional, no revision ----------------------------------------------------------------------------

@pytest.mark.parametrize("long", (True, False), ids=("long", "short"))
def test_a_market_without_its_target_is_its_leverage_its_stop_alone_then_its_entry(t, long):  # noqa: F811
    stop, limit = ("10", "10.6") if long else ("11", "10.4")
    _desk(t, target=None, long=long, stop=stop, limit=limit)
    assert run(t, "enter") == (200, {"done": True, "say": None})
    assert kinds(t) == ["updateLeverage", "order/positionTpsl", "order/na"]
    assert _orders(t, 1) == [("sl", stop, "0")] and _orders(t, 2) == [("Ioc", limit, "1.5")]
    rec = own(t).opened("AVAX")
    assert rec["target"] is None and rec["stop"] == stop and "target" not in t.hl_.sent[1]["action"]["orders"][0]["t"]
    assert [v["tpsl"] for v in t.hl_.resting.values()] == ["sl"] and t.hl_.position == (D("1.5") if long else D("-1.5"))


@pytest.mark.parametrize("long", (True, False), ids=("long", "short"))
def test_a_limit_without_its_target_rests_alone_after_its_stop(t, long):  # noqa: F811
    stop, limit = ("10", "10.2") if long else ("11", "10.8")
    _desk(t, target=None, long=long, stop=stop, limit=limit, gtc=True)
    assert run(t, "enter") == (200, {"done": True, "say": None})
    assert kinds(t) == ["updateLeverage", "order/positionTpsl", "order/na"]
    assert _orders(t, 2) == [("Gtc", limit, "1.5")]
    rec = own(t).opened("AVAX")
    assert rec["gtc"] and rec["target"] is None and "target" not in rec["cloids"]
    assert sorted(v.get("tpsl", "limit") for v in t.hl_.resting.values()) == ["limit", "sl"]


def test_a_limit_without_its_target_cancelled_flat_leaves_nothing(t):  # noqa: F811
    _desk(t, target=None, limit="10.2", gtc=True)
    run(t, "enter")
    t.hl_.sent.clear()
    assert run(t, "cancel") == (200, {"done": True, "say": "Cancelled"})
    assert t.hl_.resting == {} and own(t).opened("AVAX") is None


def test_a_limit_without_its_target_cancelled_in_part_keeps_its_stop_places_nothing(t):  # noqa: F811
    _desk(t, target=None, limit="10.2", gtc=True)
    run(t, "enter")
    t.hl_.sent.clear()
    t.hl_.fill_rest(D("0.5"))
    assert run(t, "cancel") == (200, {"done": True, "say": "Cancelled"})
    #: ITS REST ONLY CANCELLED: no Target placed, the stop kept over the part held, its record kept
    assert kinds(t) == ["cancel"] and [v["tpsl"] for v in t.hl_.resting.values()] == ["sl"]
    assert t.hl_.position == D("0.5") and own(t).opened("AVAX")["stop"] == "10"


def test_a_cancel_whose_rest_fills_before_its_step_keeps_the_position_s_record(t, part="1.5"):  # noqa: F811
    """Adversarial review of lot 4 (finding 1): « Cancel » prepared at its rest, the rest filled before the signer
    fetches it — the step no longer the one to send; asked again, it ends « Cancelled » at its REST step with a
    position held: its record kept (its stop, its risk: « Move stop »'s bound, the Journal's R), never forgotten."""
    from tests.test_orders_relay import call, fetch
    _desk(t, target=None, limit="10.2", gtc=True)
    run(t, "enter")
    t.hl_.sent.clear()
    gid = "b" * 32
    status, x, _ = call(t, RL.PREPARE_PATH, {"coin": "AVAX", "gesture": "cancel", "gid": gid})
    assert status == 200 and x.get("id"), x
    t.hl_.fill_rest(D(part))
    assert fetch(t, x["id"])[0] != 200                         # not given: its step no longer the one to send
    for _ in range(6):
        status, out = step_again(t, gid)
        if out.get("done"):
            break
    assert out == {"done": True, "say": "Cancelled"} and t.hl_.position == D(part)
    rec = own(t).opened("AVAX")
    assert rec is not None and rec["stop"] == "10" and D(rec["risk"]) > 0
    assert [v["tpsl"] for v in t.hl_.resting.values() if "tpsl" in v] == ["sl"]


def step_again(t, gid):  # noqa: F811
    from tests.test_orders_sequences import step
    return step(t, "cancel", gid=gid)


def test_a_limit_without_its_target_modified_is_placed_again_without_one(t):  # noqa: F811
    _desk(t, target=None, limit="10.2", gtc=True)
    run(t, "enter")
    t.hl_.sent.clear()
    status, out = play(t, "modify", key="entry", price="10.1")
    assert (status, out.get("say")) == (200, "Order updated"), out
    assert "order/normalTpsl" not in kinds(t) and kinds(t)[-1] == "order/na"
    rec = own(t).opened("AVAX")
    assert rec["limit"] == "10.1" and rec["target"] is None and rec["stop"] == "10"


def test_a_market_s_stop_still_placed_before_its_entry_and_its_refusal_stops_it(t):  # noqa: F811
    """Criterion 12: never a bare entry in place of a protected one — its stop refused, the entry never leaves."""
    _desk(t, target=None)
    t.hl_.refuse_tpsl = {"sl"}
    assert run(t, "enter")[1]["say"] == "Stop not placed"
    assert "order/na" not in kinds(t) and t.hl_.position == 0 and t.hl_.resting == {}


def test_under_r7_an_entry_without_its_stop_is_never_begun(t, r7):  # noqa: F811
    assert not revision.stop_optional()
    with pytest.raises(ValueError, match="R7"):
        SQ.entry(dict(PLAN, coin="AVAX", stop=None), 0)
    _desk(t, stop=None)
    #: A PLAN WITHOUT A STOP REACHING THE RELAY UNDER R7: refused before anything is prepared — nothing signed, nothing sent
    status, out = run(t, "enter")
    assert status != 200 and not out.get("done") and t.hl_.sent == [] and own(t).sequence() is None


def test_a_sequence_named_without_protections_is_never_read_as_the_two():
    """`guard` (lot 4B): an empty list is none — never the immediate entry's two of a sequence from before lot L3."""
    assert SQ.guard({"guard": []}) == [] and SQ.guard({}) == ["stop", "target"]


# -- 4B: the stop optional, under R8 only ----------------------------------------------------------------------------

@pytest.mark.parametrize("long", (True, False), ids=("long", "short"))
def test_r8_a_market_with_nothing_but_its_entry_is_its_leverage_then_its_entry(t, r8, long):  # noqa: F811
    _desk(t, stop=None, target=None, long=long, limit="10.6" if long else "10.4")
    assert run(t, "enter") == (200, {"done": True, "say": None})
    #: CRITERION 11: the leverage then the entry, no trigger order at all
    assert kinds(t) == ["updateLeverage", "order/na"] and t.hl_.resting == {}
    rec = own(t).opened("AVAX")
    assert rec["stop"] is None and rec["risk"] is None and rec["stop_cloid"] is None


def test_r8_a_limit_with_nothing_but_its_entry_is_one_order_grouping_na(t, r8):  # noqa: F811
    _desk(t, stop=None, target=None, limit="10.2", gtc=True)
    assert run(t, "enter") == (200, {"done": True, "say": None})
    assert kinds(t) == ["updateLeverage", "order/na"] and _orders(t, 1) == [("Gtc", "10.2", "1.5")]
    t.hl_.sent.clear()
    assert run(t, "cancel") == (200, {"done": True, "say": "Cancelled"}) and t.hl_.resting == {}


def test_r8_a_market_with_its_target_alone_places_the_position_s_target_then_its_entry(t, r8):  # noqa: F811
    _desk(t, stop=None)
    assert run(t, "enter") == (200, {"done": True, "say": None})
    assert kinds(t) == ["updateLeverage", "order/positionTpsl", "order/na"] and _orders(t, 1) == [("tp", "12", "0")]


def test_r8_a_limit_with_its_target_attached_and_no_stop(t, r8):  # noqa: F811
    _desk(t, stop=None, limit="10.2", gtc=True)
    assert run(t, "enter") == (200, {"done": True, "say": None})
    assert kinds(t) == ["updateLeverage", "order/normalTpsl"]


def test_r8_a_limit_without_a_stop_modified_keeps_its_size(t, r8):  # noqa: F811
    _desk(t, stop=None, target=None, limit="10.2", gtc=True)
    run(t, "enter")
    t.hl_.sent.clear()
    assert play(t, "modify", key="entry", price="10.1")[1]["say"] == "Order updated"
    rec = own(t).opened("AVAX")
    assert (rec["limit"], rec["qty"], rec["stop"]) == ("10.1", "1.5", None)
    #: A STOP SET ON IT (Vincent, 2026-11-29: « Même en pending order »; R8 §2.1 corrected): « Cancel », then the limit
    #: placed again with it, its size kept — the stop first, then the limit alone
    t.hl_.sent.clear()
    assert play(t, "modify", key="stop", price="9.9")[1]["say"] == "Order updated"
    rec = own(t).opened("AVAX")
    assert (rec["limit"], rec["qty"], rec["stop"]) == ("10.1", "1.5", "9.9")


def test_r8_a_position_without_a_stop_pauses_nothing_its_account_still_read(t, r8):  # noqa: F811
    _desk(t, stop=None, target=None)
    run(t, "enter")                                          # a position held, no stop
    assert t.hl_.position and t.unprotected(A) == ["AVAX"]
    assert t.paused(A) == ""
    #: UNREAD IS NEVER AN ENTRY ALLOWED: the read that fails still raises
    t.hl_.down = True
    with pytest.raises(OSError):
        t.paused(A)


@pytest.mark.parametrize("contract", ("R7", "R8"))
def test_set_stop_never_widens_the_risk_a_record_confirmed(t, monkeypatch, contract):  # noqa: F811
    """Adversarial review of lot 4 (finding 2): an entry kept without its stop (`recover`, its stop gone at the cleanup)
    keeps the risk it confirmed — « Set stop » farther never becomes « Move stop »'s bound, under R7 or R8."""
    monkeypatch.setattr(revision, "CONTRACT", contract)
    _desk(t, target=None)
    run(t, "enter")
    o = own(t)
    o.set_opened("AVAX", dict(o.opened("AVAX"), stop=None, stop_cloid=None))       # its stop gone, its risk kept
    risk = o.opened("AVAX")["risk"]
    t.hl_.resting, t.hl_.entry = {}, D("10.6")
    assert run(t, "stop", price="9") == (200, {"done": True, "say": "Stop set"})
    rec = own(t).opened("AVAX")
    assert rec["risk"] == risk and rec["stop"] is None


def test_under_r7_set_stop_writes_nothing_of_4b_in_a_record(t, r7):  # noqa: F811
    """A record without its stop nor its risk (none written so under R7, but a record of any shape) gets nothing of lot
    4B under R7: « Set stop » sets the stop on Hyperliquid; the record's stop and risk stay as they were."""
    _desk(t, target=None)
    run(t, "enter")
    o = own(t)
    o.set_opened("AVAX", dict(o.opened("AVAX"), stop=None, stop_cloid=None, risk=None))
    t.hl_.resting, t.hl_.entry = {}, D("10.6")
    assert run(t, "stop", price="9") == (200, {"done": True, "say": "Stop set"})
    rec = own(t).opened("AVAX")
    assert rec["risk"] is None and rec["stop"] is None and rec["stop_cloid"]


def test_r8_a_stop_set_on_the_gain_s_side_names_no_loss(t, r8):  # noqa: F811
    """Adversarial review of lot 4 (finding 3): a long entered at 10.6 without a stop, the price at 12, its stop set at
    11 locks a gain — its risk 0, never |10.6 − 11| × size: « Move stop » then never moves it to a loss."""
    _desk(t, stop=None, target=None)
    run(t, "enter")
    t.hl_.entry, t.hl_.mid = D("10.6"), D("12")
    assert run(t, "stop", price="11") == (200, {"done": True, "say": "Stop set"})
    assert D(own(t).opened("AVAX")["risk"]) == 0
    #: VINCENT, 2026-11-29 (R8 §2.1 corrected: « sur une position tenue, la perte maximum par trade ne borne plus son
    #: déplacement »): a manual trade's stop moved by the price's side alone — to a loss too
    assert run(t, "move_stop", price="10")[1]["say"] == "Stop updated"


def test_under_r7_the_same_position_pauses_new_entries(t, r7):  # noqa: F811
    t.desk = Desk()
    enable(t)
    t.hl_.position, t.hl_.entry = D("2"), D("10.5")
    assert t.paused(A) == RL.PAUSED


def test_r8_a_stop_set_after_names_the_risk_move_stop_keeps(t, r8):  # noqa: F811
    _desk(t, stop=None, target=None)
    run(t, "enter")
    t.hl_.entry = D("10.5")
    assert run(t, "stop", price="10") == (200, {"done": True, "say": "Stop set"})
    rec = own(t).opened("AVAX")
    #: ITS RISK: the position its press confirmed × its distance to the stop set — 1.5 × 0.5
    assert rec["stop"] == "10" and D(rec["risk"]) == D("0.75") and rec["stop_cloid"]
    #: « MOVE STOP » NO LONGER BOUNDED BY IT ON A POSITION HELD (Vincent, 2026-11-29; R8 §2.1 corrected): farther, moved;
    #: never past the price
    assert run(t, "move_stop", price="9")[1]["say"] == "Stop updated"
    assert run(t, "move_stop", price="10.6")[1]["say"].startswith("Wrong side of the price")


# -- the figures: the size typed, the max loss with a stop only, a strategy's stop ---------------------------------

def _plan(**k):
    budget = {"usd": "50", "max_usd": "50", "allocated_usd": "10000", "source": "max", "basis": "max $50"}
    return {"origin": "manual", "direction": "long", "initial_stop": "10", "risk_budget": budget, **k}


def test_the_max_loss_caps_a_size_typed_with_a_stop_only(r8):
    from openinterests.orders import sizing
    #: WITH A STOP: 600 × (10.2 − 10) = $120 > the $50 max loss — refused, never smaller
    assert sizing.size_at(_plan(forced_qty="600"), D("10.2"), 2) == (None, "Max $50")
    #: WITHOUT ONE (R8): no loss at a stop to bound — the size typed, the trading capital its one bound
    typed = _plan(forced_qty="600", initial_stop=None, risk_budget={"usd": None, "allocated_usd": "10000"})
    assert sizing.size_at(typed, D("10.2"), 2) == (D("600.00"), "")
    assert sizing.size_at(dict(typed, forced_qty="1000"), D("10.2"), 2) == (None, "Max $10,000")
    assert sizing.size_at(dict(typed, forced_qty=None), D("10.2"), 2) == (None, sizing.NO_SIZE)
    assert sizing.unsized(sizing.size_at(dict(typed, forced_qty="0.5"), D("10.2"), 2)[1])


def test_under_r7_no_size_without_a_stop(r7):
    from openinterests.orders import sizing
    typed = _plan(forced_qty="600", initial_stop=None, risk_budget={"usd": None, "allocated_usd": "10000"})
    assert sizing.size_at(typed, D("10.2"), 2) == (None, "the stop is not set")


def test_r8_without_a_stop_the_leverage_is_the_one_chosen_or_held_never_the_product_s(r8):
    from openinterests.execution import margin as mg
    assert mg.choose(notional=100, limit=10, stop=None, short=False, free=1000, max_leverage=10) == (None, mg.NO_LEVERAGE)
    assert mg.choose(notional=100, limit=10, stop=None, short=False, free=1000, max_leverage=10, at_most=25) == (10, "")
    assert mg.choose(notional=100, limit=10, stop=None, short=False, free=1000, max_leverage=10, at_most=3) == (3, "")
    #: THE MARGIN STILL BOUNDS THE VALUE
    assert mg.figures(mg.choose(notional=1000, limit=10, stop=None, short=False, free=50, max_leverage=10,
                                at_most=3)[1]) is not None


def test_under_r7_no_leverage_without_a_stop(r7):
    from openinterests.execution import margin as mg
    assert mg.choose(notional=100, limit=10, stop=None, short=False, free=1000, max_leverage=10, at_most=3)[0] is None


def test_a_strategy_s_trade_keeps_its_stop_under_r8(r8, tmp_path):
    """The trader's path (strategies, and its own manual trades: mandate §6.7) is untouched: no stop, no size, no record."""
    from openinterests.orders import manual, sizing
    from openinterests.account import profile
    strategy = {"direction": "long", "initial_stop": None, "risk_fraction": "0.01",
                "risk_budget": {"usd": "50", "allocated_usd": "10000"}}
    assert sizing.size_at(strategy, D("10.2"), 2)[0] is None
    assert profile.attach(tmp_path, dict(strategy, instrument="AVAX")).get("risk_budget", {}).get("source") != "typed"
    with pytest.raises(manual.Refused):
        manual.create(tmp_path, coin="AVAX", direction="long", entry={"kind": "market", "price": "10.5"}, stop=None,
                      target="12", now_ms=1)


def test_a_manual_record_keeps_each_level_it_carries(r7):
    from openinterests.orders import manual
    from openinterests.ideas import recommendations as recs
    from openinterests.orders import entry_rr
    m = manual.build(coin="AVAX", direction="long", entry={"kind": "market", "price": "10.5"}, stop="10", target=None,
                     now_ms=1)
    plan = recs.as_plan(m)
    assert m["target"] is None and plan["target"] is None and entry_rr.rr_at(plan, "10.5") is None
    with pytest.raises(manual.Refused, match="stop is not set"):
        manual.build(coin="AVAX", direction="long", entry={"kind": "market", "price": "10.5"}, stop=None, target=None,
                     now_ms=1)
    #: A LEVEL GIVEN STILL ON ITS SIDE
    with pytest.raises(manual.Refused, match="Target"):
        manual.build(coin="AVAX", direction="long", entry={"kind": "market", "price": "10.5"}, stop="10", target="10.2",
                     now_ms=1)


def test_r8_a_manual_record_without_a_stop(r8):
    from openinterests.orders import manual
    m = manual.build(coin="AVAX", direction="short", entry={"kind": "limit", "price": "10.5"}, stop=None, target=None,
                     now_ms=1)
    assert m["stop"] is None and m["target"] is None


def test_the_contract_revision_is_the_one_switch():
    assert revision.CONTRACT == "R8" and revision.number("R7") == 7 and revision.stop_optional()
    assert re.fullmatch(r"R\d+", revision.CONTRACT)


# -- the signed ticket: the size first, each level optional where the contract allows it ----------------------------

def _ticket(tmp_path, monkeypatch, changes):
    from tests.test_asset_page import scene
    from tests.test_orders_desk import _as_b, _enabled, _signed_in
    s = _signed_in(scene(tmp_path), monkeypatch)
    _enabled(s)
    _as_b(s, s.desk.prepare, "AVAX", changes)
    v = _as_b(s, s.desk.asset_view, "AVAX")
    return s, v["panel"], v["state"]


def _labels(panel: str) -> list:
    body = re.sub(r"(?s)<template.*?</template>", "", panel.split('<div class="bact">')[0])
    return re.findall(r'<div class="hr[^"]*"[^>]*><span>([^<]+)(?:<button|</span>)', body)


def _go_label(panel: str) -> str:
    return re.search(r'<div class="bact">.*?<(?:button|a)[^>]*class="go"[^>]*>([^<]*)<', panel, re.S).group(1)


def test_criterion_6_the_size_first_entry_before_it_every_row_of_today_kept(tmp_path, monkeypatch, sdk_types):
    _s, panel, _st = _ticket(tmp_path, monkeypatch, {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12"})
    got = _labels(panel)
    #: THE LEVERAGE FIRST, THEN ENTRY AND SIZE, THEN STOP AND TARGET, THEN THE FIGURES, « LIQ. PRICE » LAST BEFORE THE
    #: BUTTON (framing 88 §6: no Risk row — the risk beside the Stop —, no Order row)
    #: A LIMIT'S PRICE ROW « PRICE », MARGIN AND FEES AFTER « LIQ. PRICE » (framing 106, lot 6)
    assert [x for x in got if x in ("Price", "Size", "Leverage", "Stop", "Target", "RR", "Risk", "Liq. price")] == [
        "Leverage", "Price", "Size", "Stop", "Target", "RR", "Liq. price"]
    assert got[0] == "Testnet price" and "Funding" in got and "Order" not in got and got[-3:] == ["Liq. price", "Margin", "Fees"]
    assert re.search(r'<span>Liq\. price</span><b class="">\$\d', panel)


def test_criterion_6_on_a_blank_ticket_the_size_field_takes_a_size(tmp_path, monkeypatch, sdk_types):
    """Criterion 6, as far as R7 allows it: on a ticket without stop nor Target the Size field is there, enabled, its
    price the ticket's (« ≈ » its value as it is typed); its value and Liq. price drawn by the server only with R8
    (`test_4b_r8_a_signed_market_with_its_size_alone_is_pressable`) — under R7 Liq. price is « — »."""
    _s, panel, _st = _ticket(tmp_path, monkeypatch, {"kind": "market"})
    field = re.search(r'<input id="oiszi"[^>]*>', panel).group(0)
    assert "disabled" not in field and 'data-spx="10.5"' in field and _labels(panel)[1:3] == ["Leverage", "Size"]
    assert re.search(r'<span>Liq\. price</span><b class=""><span class="dash">N/A</span>', panel)


def test_4a_a_signed_market_with_its_stop_and_no_target_is_pressable(tmp_path, monkeypatch, sdk_types):
    from tests.test_orders_desk import _as_b, rows
    s, panel, st = _ticket(tmp_path, monkeypatch, {"kind": "market", "stop": "10"})
    q = st["figures"]["quote"]
    assert _go_label(panel) == "Place order" and f'data-quote="{q["id"]}"' in panel and not st.get("why")
    #: « ADD › » FOR THE TARGET, NO RR ROW while the Target is empty (Vincent, 2026-12-17, `spot-manual-no-target`,
    #: framing 95-spotting-notifications); « SET A TARGET » GONE
    assert 'data-menu="target">Set<i>' in panel and "RR" not in rows(panel) and "Set a target" not in panel
    plan, why = _as_b(s, s.desk.entry_plan, "AVAX", q["id"])
    assert why == "" and plan["target"] is None and plan["stop"] == "10"


@pytest.mark.parametrize("forged", ({"stop": None}, {"stop": "9"}), ids=("quote-unstopped", "quote-stopped"))
def test_a_quote_whose_stop_is_not_the_ticket_s_never_becomes_a_plan(tmp_path, monkeypatch, sdk_types, r8, forged):
    """The quote one press sends was sized with or without a stop: a ticket now the other way round is never planned
    with it — the quote's stop decides nothing alone (defence in depth: the preparation's key names the stop too)."""
    from tests.test_orders_desk import _as_b
    changes = {"kind": "market", "stop": "10"} if forged["stop"] is None else {"kind": "market", "size": "3"}
    s, _panel, st = _ticket(tmp_path, monkeypatch, changes)
    qid = st["figures"]["quote"]["id"]
    kept = _as_b(s, s.desk._per_account, "shown")["AVAX"][qid]
    kept[0]["stop"] = forged["stop"]
    plan, why = _as_b(s, s.desk.entry_plan, "AVAX", qid)
    assert plan is None and why == __import__("openinterests.app.web_decide", fromlist=["x"]).NEW_FIGURES


def test_4a_under_r7_a_ticket_without_its_stop_says_set_a_stop(tmp_path, monkeypatch, sdk_types, r7):
    _s, panel, _st = _ticket(tmp_path, monkeypatch, {"kind": "market", "target": "12"})
    #: ITS ROW « SET › » AS THE TARGET'S, ONE WORD WHATEVER THE ACCOUNT (framing 88, C17): under R7 its absence said by
    #: the button
    assert _go_label(panel) == "Set a stop" and 'data-menu="stop">Set<i>' in panel
    #: THE SIZE FIELD TAKES A SIZE ALL THE SAME, ITS VALUE SAID AT THE TICKET'S PRICE
    assert re.search(r'<input id="oiszi"[^>]*data-spx="10\.5"', panel)


def test_4b_r8_a_signed_market_without_a_stop_waits_for_its_size(tmp_path, monkeypatch, sdk_types, r8):
    from tests.test_orders_desk import rows
    _s, panel, st = _ticket(tmp_path, monkeypatch, {"kind": "market"})
    assert _go_label(panel) == "Set a size" and 'data-menu="stop">Set<i>' in panel and 'data-menu="target">Set<i>' in panel
    #: ITS LEVERAGE, HYPERLIQUID'S HELD ON THE ACCOUNT FOR THIS MARKET, READ (the double's 5×): never the product's
    assert rows(panel)["Leverage"].startswith("5× isolated") and "New orders paused" not in panel
    #: NO SIZE, NO LIQUIDATION (the built screens under R8: « Liq. price $8.8532 » beside a Size of 0): « — » until a
    #: size is typed — a liquidation is a position's, never one of nothing
    assert rows(panel)["Liq. price"] == "N/A"


def test_4b_r8_a_signed_market_with_its_size_alone_is_pressable(tmp_path, monkeypatch, sdk_types, r8):
    from tests.test_orders_desk import _as_b, rows
    s, panel, st = _ticket(tmp_path, monkeypatch, {"kind": "market", "size": "3"})
    q = st["figures"]["quote"]
    assert _go_label(panel) == "Place order" and not st.get("why"), (panel, st.get("why"))
    #: NO STOP: no risk, no RR — « — »; its value and its liquidation said
    assert q["stop"] is None and q["risk_usd"] is None and q["leverage"] == 5 and q["qty"] in ("3", "3.00")
    r = rows(panel)
    assert r["RR"] == "N/A" and "Risk" not in r and "data-rv" not in panel and r["Liq. price"].startswith("$")
    #: CRITERION 6 UNDER R8: the size typed, its value beside it
    assert re.search(r'<input id="oiszi"[^>]* value="3(\.00)?"', panel) and re.search(r'<em class="szv">\$3\d</em>', panel)
    #: never « ≈ » before it, and no ⓘ in the ticket (framing 88, C17, « Tu mets des i partout »)
    assert 'data-row="size"><span>Size</span>' in panel and 'class="oii"' not in panel
    plan, why = _as_b(s, s.desk.entry_plan, "AVAX", q["id"])
    assert why == "" and plan["stop"] is None and plan["target"] is None and "risk" not in plan


def test_4b_r8_the_max_loss_binds_only_a_trade_with_a_stop(tmp_path, monkeypatch, sdk_types, r8):
    #: THE PROFILE'S MAX LOSS $50 (`_signed_in`): 60 AVAX × (10.5 − 9) = $90 at a stop, refused; without one, no bound
    _s, panel, st = _ticket(tmp_path, monkeypatch, {"kind": "market", "stop": "9", "size": "60"})
    #: SAID WHERE THE SIZE WAS TYPED (mock-up 1796555864-7b22, C8, GO of 2026-12-06): « Max $50 » under the Size row,
    #: « Reset size » beside it, « Place order » greyed
    assert _go_label(panel) == "Place order" and '<span class="szw">Max $50</span>' in panel
    assert re.search(r'<div class="szx" role="status">.*?data-szback="size">Reset size</button></div>', panel)
    _s, panel, st = _ticket(tmp_path / "b", monkeypatch, {"kind": "market", "size": "60"})
    assert _go_label(panel) == "Place order" and st["figures"]["quote"]["qty"] in ("60", "60.00")
