"""A WAIT'S PAGE (Mainnet readiness plan, M3, lot P4; restitution 35 §3ter B and C, Vincent's simplification of
2026-10-19): Markets › Watching opens it; its card says the wait — the price and the moment once in Entry, B's caps
(Risk at most, Max size, Target « 2R from the fill »), C's exact limit and its RR there; Why says what must happen and
what ends it; the header its state and its one deadline. Approve proposes it on the page — its ONE Telegram message is
its card, sent silently and armed —, Confirm authorises it: nothing is sent before its trigger."""
from __future__ import annotations

import json
from decimal import Decimal as D

from openinterests.research import recommendations as recs
from openinterests.research.machine.l4 import registry
from openinterests.research.momentum_breakout import pages, trade_view, ui
from tests.test_prepared_entry_trigger_send import WaitTN
from tests.test_wiring_frontier import sdk_types  # noqa: F401 - fixture

WORDS = {"words": "1H close > 6-candle high", "timeframe": "1h", "invalid": "4H close < signal candle"}


def a_wait(tmp_path, order=None):
    s = WaitTN(tmp_path, order=order, propose=False)
    w = dict(s.w, waiting=dict(s.w["waiting"], **WORDS))
    recs.write_waiting(s.tn.sc.root, w)
    s.w = w
    return s


def desk(s):
    from openinterests.research.momentum_breakout.web_decide import Desk, Sessions
    return Desk(s.tn.sc.service, Sessions(s.tn.sc.root / "sessions.json", clock=lambda: s.tn.sc.t))


def fiche_of(s):
    [f] = pages.wait_fiches(s.tn.sc.root, s.tn.sc.approval, s.tn.sc.t * 1000)
    return f


def card(s):
    from openinterests.account import profile
    from openinterests.research.momentum_breakout import telegram as tg
    f = profile.attach(s.tn.sc.root, fiche_of(s))                                   # as the pages attach it
    o = f["wait"].get("order")
    n = tg.numbers(f, price=None if o is None else (D(o["price"]), s.tn.sc.t * 1000))
    return trade_view.decide_card(f, n, base=None)


def test_a_wait_has_its_own_page_and_markets_lists_no_wait(tmp_path, sdk_types):
    """Its page at its own address (opened from its card; Watching left Markets: revision 6, A4)."""
    s = a_wait(tmp_path)
    root = s.tn.sc.root
    f = fiche_of(s)
    assert f["href"] == ui.wait_href(s.w["id"]) == "/wait/fade-coina-cfg1-w"
    assert f["approval"] is None                                                     # no number before its proposal
    assert pages.rec_fiches(root, s.tn.sc.approval, s.tn.sc.t * 1000) == []          # never a row of Markets


def test_b_s_card_says_its_caps_and_its_moment_once(tmp_path, sdk_types):
    s = a_wait(tmp_path)
    html = card(s)
    #: THE TRIGGER ITS OWN ROW, BEFORE ENTRY (review of cf158885): what allows the sending, then the price
    assert '<span>Trigger</span><b class="" data-q="trigger">1H close &gt; 6-candle high</b>' in html
    assert html.index("<span>Trigger</span>") < html.index("<span>Entry</span>")
    assert '<span data-q="entry">≤ $3.5333</span>' in html                          # the cap: 3.45 + its share
    assert "2R from the fill" in html and "at most" in html and "Max size" in html
    assert "<span>RR</span>" not in html                                           # its Target is its rule
    assert html.count("6-candle high") == 1 and "after 1H" not in html


def test_c_s_card_says_its_exact_limit_and_its_rr_there(tmp_path, sdk_types):
    s = a_wait(tmp_path, order={"kind": "limit", "price": "3.30"})
    html = card(s)
    assert '<span data-q="entry">$3.3000 · limit</span>' in html and '<b class="" data-q="trigger">1H close &gt; 6-candle high</b>' in html
    assert "<span>Size</span>" in html and "Max size" not in html and "at most" not in html
    f = fiche_of(s)
    rr = ui.rr_now(f, D("3.30"))
    assert f'<span>RR</span><b class="" data-q="rr">{rr}</b>' in html                # at its limit, fixed


def test_why_says_what_must_happen_and_what_ends_it_the_header_its_one_deadline(tmp_path, sdk_types):
    s = a_wait(tmp_path)
    f = fiche_of(s)
    head = trade_view.decide_status(f, own=None, now_ms=s.tn.sc.t * 1000)
    #: before a decision « Watching », Markets' word — « Waiting … » is said once authorised (the four journeys, 2026-10-29)
    assert head.startswith('<span class="sg"><b>Watching</b>') and "until" in head
    why = trade_view.why(None, "", wait=f["wait"])
    #: THE CONDITION IS ENTRY'S, read with the price and the risk before the button (independent review of 29cfa67c):
    #: Why keeps the setup and what ends it, « Invalid if »
    assert "Waits for" not in why and "6-candle high" not in why
    assert '<div class="what">Invalid if</div><div class="vals">4H close &lt; signal candle' in why


def test_approve_proposes_the_wait_its_one_message_its_card_confirm_authorises_nothing_sent(tmp_path, sdk_types):
    s = a_wait(tmp_path)
    d, root, approval = desk(s), s.tn.sc.root, s.tn.sc.approval
    double = s.tn.sc.double
    st = d.state(s.w["id"])
    assert st["panel"] == "to_decide" and st["refusal"] is None
    before = len(double.envoyes)
    out = d.press(s.w["id"], "approve")
    assert out["ok"] and out["state"]["panel"] == "confirming", out
    assert len(double.envoyes) == before + 1                                         # ONE message: its card
    [mid] = list(double.envoyes)[before:]
    assert double.envoyes[mid]["silent"] is True
    [line] = [l for l in registry.read(approval / "intentions.jsonl")["lines"] if l.get("event") == "proposée"]
    assert line["send_after"] and line["tif"] == "Ioc" and "message_id" not in line
    [card] = [l for l in registry.read(approval / "cartes.jsonl")["lines"] if l.get("intention_id") == line["intention_id"]]
    assert card["message_id"] == mid                                                 # the card a press is judged on
    out = d.press(s.w["id"], "confirm", quote_at=d.state(s.w["id"])["quote"]["id"])
    assert out["ok"] and out["state"]["panel"] == "prepared"
    assert recs.authorised(root, approval, s.w) == line["intention_id"]
    assert len(double.envoyes) == before + 1                                         # still the one card
    s.tn.cycle()
    assert s.entries() == []                                                         # nothing before its trigger


def test_a_wait_whose_figures_moved_is_proposed_anew_at_approve(tmp_path, sdk_types):
    s = a_wait(tmp_path)
    d, approval = desk(s), s.tn.sc.approval
    assert d.press(s.w["id"], "approve")["ok"]
    w = dict(s.w, stop="3.10")                                                       # the engine refreshed it
    recs.write_waiting(s.tn.sc.root, w)
    assert d.state(s.w["id"])["panel"] == "to_decide"
    assert d.press(s.w["id"], "approve")["ok"]
    lines = registry.read(approval / "intentions.jsonl")["lines"]
    first, second = [l["intention_id"] for l in lines if l.get("event") == "proposée"]
    assert any(l.get("event") == "invalidée" and l["intention_id"] == first for l in lines)


def test_a_wait_when_the_campaign_is_closed_says_why_and_proposes_nothing(tmp_path, sdk_types):
    s = a_wait(tmp_path)
    d = desk(s)
    s.tn.trader.close()
    st = s.tn.p["state"]
    doc = json.loads(st.read_text())
    st.write_text(json.dumps(dict(doc, open=False)))
    got = d.state(s.w["id"])
    assert got["panel"] == "to_decide" and "orders are not authorized" in got["refusal"]
    out = d.press(s.w["id"], "approve")
    assert not out["ok"] and "orders are not authorized" in out["say"]
    assert not [l for l in registry.read(s.tn.sc.approval / "intentions.jsonl")["lines"] if l.get("event") == "proposée"]


# -- after Confirm (lot P4b): Prepared · Order resting · Partly filled · Cancelled, and Cancel -----------------------------

def authorised(s):
    d = desk(s)
    assert d.press(s.w["id"], "approve")["ok"]
    out = d.press(s.w["id"], "confirm", quote_at=d.state(s.w["id"])["quote"]["id"])
    assert out["ok"], out
    return d, out["state"]


def test_b_authorised_reads_prepared_nothing_placed_its_levels_at_the_fill(tmp_path, sdk_types):
    s = a_wait(tmp_path)
    d, st = authorised(s)
    assert st["panel"] == "prepared" and st["cancel"] == "Cancel"
    #: what is awaited, by its name (the four journeys' review, 2026-10-29): B its trigger
    assert "Waiting for its 1H trigger · #" in st["head"].replace("</b>", "") and "until" in st["head"]
    assert st["card"] == {"order": "", "stop": "$3.1800 · at the fill",                 # the header says Prepared
                          "target": "2R from the fill", "after": "",                       # « after » is Positions' now
                          "trigger": "1H close > 6-candle high"}                 # still awaited


def test_cancel_before_the_trigger_revokes_said_cancelled_nothing_sent(tmp_path, sdk_types):
    s = a_wait(tmp_path)
    d, _ = authorised(s)
    out = d.press(s.w["id"], "cancel")
    assert out["ok"] and out["state"]["panel"] == "prepared" and out["state"]["cancel"] is None
    assert "Cancelled" in out["state"]["head"]
    assert "<span>by you</span>" in out["state"]["head"] and "nothing was on Testnet" in out["state"]["head"]
    s.trigger(s.tn.sc.t * 1000 - 1000)
    s.tn.cycle(dt=2)
    assert s.entries() == []
    assert not d.press(s.w["id"], "cancel")["ok"]                                      # nothing left to cancel


def placed_c(s):
    d, _ = authorised(s)
    s.trigger(s.tn.sc.t * 1000 + 1000)
    s.tn.cycle(dt=2)
    [line] = [l for l in registry.read(s.tn.sc.approval / "intentions.jsonl")["lines"] if l.get("event") == "proposée"]
    return d, line


def test_c_placed_reads_order_resting_then_cancel_reads_cancelled_nothing_filled(tmp_path, sdk_types):
    s = a_wait(tmp_path, order={"kind": "limit", "price": "3.30"})
    d, line = placed_c(s)
    st = d.state(s.w["id"])
    assert st["panel"] == "prepared" and "Order resting · #" in st["head"].replace("</b>", "")
    assert st["card"]["order"] == "" and st["card"]["entry"] == "$3.3000 · limit"      # no repetition of « resting »
    assert st["card"]["stop"] == "$3.1800 · at the fill" and st["cancel"] == "Cancel"
    assert d.press(s.w["id"], "cancel")["ok"]
    for _ in range(3):
        s.tn.cycle()
    st = d.state(s.w["id"])
    assert "Cancelled" in st["head"] and "<span>by you</span>" in st["head"] and "nothing filled" in st["head"]
    assert not s.tn.book.resting
    [message] = [m for m in s.tn.sent if "Order resting" in m or "Cancelled" in m]       # its one message, edited
    assert "· Cancelled</b>" in message and "Cancelled by you · nothing filled" in message


def test_a_s_card_says_its_exact_limit(tmp_path, sdk_types):
    from openinterests.account import profile
    from openinterests.research.momentum_breakout import telegram as tg
    s = a_wait(tmp_path)
    w = {k: v for k, v in s.w.items() if k not in ("waiting",)}
    f = profile.attach(s.tn.sc.root, recs.as_fiche(dict(w, status="open", order={"kind": "limit", "price": "3.30"}),
                                                    now_ms=s.tn.sc.t * 1000))
    n = tg.numbers(f, price=(D("3.30"), s.tn.sc.t * 1000))
    html = trade_view.decide_card(f, n, base=None)
    assert "$3.3000 · limit" in html and "after the" not in html and 'data-q="order"' in html


# -- Positions › Orders (lot P4c) ---------------------------------------------------------------------------------------

def positions_of(s, *, book=True):
    from openinterests.orders import prepared
    from openinterests.research.momentum_breakout import trades
    root, approval, now = s.tn.sc.root, s.tn.sc.approval, s.tn.sc.t * 1000
    fiches = pages.wait_fiches(root, approval, now)
    orders = prepared.orders(root, approval, fiches)
    b = {"dexes": {"": {"read": True, "usable": D("900"), "at_ms": now}}, "positions": {}, "stops": {}, "now_ms": now}
    return orders, trades.positions_body(fiches, marks={}, capture={"t_ms": now}, book=b if book else None,
                                         orders=orders, now_ms=now)


def test_positions_lists_a_prepared_entry_under_orders_its_risk_if_filled_its_margin(tmp_path, sdk_types):
    from openinterests.research.momentum_breakout import trades
    s = a_wait(tmp_path)
    authorised(s)
    orders, html = positions_of(s)
    [o] = orders
    assert o["state"] == "prepared" and o["margin"] > 0
    #: PORTFOLIO'S « N PENDING ORDER(S) » (Portfolio mandate rev. 3 §1.3): its size and price, its value, its state;
    #: its trigger and deadline on its page, which the row opens
    assert "1 pending order" in html and f"{o['qty'].normalize():f} COINA · Market $3.5333" in html
    assert '<div class="fig osz">Waiting</div>' in html and f'href="{ui.wait_href(s.w["id"])}"' in html
    #: ITS SIDE AND « PENDING » (Vincent, 2026-11-10: « juste Pending pour être plus court »), as a position's tag
    assert '<span class="pill side">Long</span><span class="pill tag opill">Pending</span>' in html
    risk = trades.orders_at_stops(orders)
    assert risk == o["qty"] * (D("3.18") - o["px"]) < 0                               # kept for the decision's cover


def test_a_desktop_s_open_orders_tab_its_value_entry_stop_target_risk_and_state(tmp_path, sdk_types):
    """The mockups validated by Vincent on 2026-11-10 (openinterests-reviews/53, § 4): an order in its own tab, its
    columns Value · Entry · Stop · Target · Risk · State."""
    import re
    from openinterests.research.momentum_breakout import trades
    s = a_wait(tmp_path)
    authorised(s)
    orders, html = positions_of(s)
    [o] = orders
    left = o["qty"] - o["filled"]
    assert trades.ORDER_COLUMNS in html
    row = html[html.index(trades.ORDER_COLUMNS) + len(trades.ORDER_COLUMNS):]
    cells = [re.sub(r"<[^>]+>", " ", c).split() for c in re.findall(r'<span class="col">(.*?)</span>(?=<span class="col"|<div class="end")', row)]
    assert cells[0] == [f"${(left * o['px']).quantize(D('0.01')):,}"] and cells[1][-2:] == ["Market", "buy"]
    assert cells[3] == [f"${(left * abs(o['px'] - D('3.18'))).quantize(D('0.01')):,}"] and cells[4] == ["Waiting"]
    assert 'data-t="ord" aria-selected="false">Open orders<em>1</em>' in html


def test_positions_says_an_order_resting_with_its_size_price_and_margin_held(tmp_path, sdk_types):
    s = a_wait(tmp_path, order={"kind": "limit", "price": "3.30", "rests_ms": 2 * 3_600_000})
    _, line = placed_c(s)
    orders, html = positions_of(s)
    [o] = orders
    assert o["state"] == "resting"
    assert f"{D(str(line['quantity'])).normalize():f} COINA · Limit $3.3000" in html
    assert '<div class="fig osz">Resting</div>' in html


def test_an_unauthorised_wait_and_a_cancelled_one_are_no_order(tmp_path, sdk_types):
    s = a_wait(tmp_path)
    assert positions_of(s)[0] == []
    d, _ = authorised(s)
    d.press(s.w["id"], "cancel")
    orders, html = positions_of(s)
    assert orders == [] and "Orders ·" not in html


# -- the texts on Telegram (lot P4d): the trade's one message and the wait's card ----------------------------------------

def test_a_limit_s_one_message_reads_order_resting_partly_filled_cancelled(tmp_path, sdk_types):
    from openinterests.research.momentum_breakout import testnet as tnm
    base = {"ask": "3.45", "limit": "3.30", "qty": "416", "tif": "Gtc", "until_ms": 1_800_000_000_000,
            "stop_plan": "3.18", "target": "3.62", "capital": "10000", "page": None}
    sent = tnm.cycle(7, "COINA", dict(base, stage="sent"))
    assert "Order resting" in sent and "Buy <b>416 COINA</b> at <b>3.3</b> · limit" in sent and "Until <b>15 Jan 09:00</b>" in sent
    part = tnm.cycle(7, "COINA", dict(base, stage="filled", avg="3.30", filled="4", fill_ms=1_800_000_000_000))
    assert "Partly filled" in part and "of 416" in part
    gone = tnm.cycle(7, "COINA", dict(base, stage="not_filled", cancel_why="cancelled by you"))
    assert "Cancelled" in gone and "Cancelled by you · nothing filled" in gone
    #: the immediate path's words, untouched
    now = {k: v for k, v in base.items() if k not in ("tif", "until_ms")}
    assert "Order sent" in tnm.cycle(7, "COINA", dict(now, stage="sent"))
    assert "Not executed" in tnm.cycle(7, "COINA", dict(now, stage="not_filled"))


def test_a_wait_s_card_reads_prepared_then_cancelled_and_the_trader_says_nothing_more(tmp_path, sdk_types):
    s = a_wait(tmp_path)
    d, _ = authorised(s)
    double = s.tn.sc.double
    [card] = [m for m in double.envoyes.values() if "· prepared" in m["text"]]
    #: a brief status: the wait, and what it does then (the four journeys' review, 2026-10-29)
    assert card["text"].endswith("\nWaiting for its 1H trigger · then at once ≤ 3.5333")
    sent = len(s.tn.sent)
    assert d.press(s.w["id"], "cancel")["ok"]
    assert "· cancelled" in card["text"] and "nothing was on Testnet" in card["text"]
    for _ in range(2):
        s.tn.cycle()
    assert len(s.tn.sent) == sent                                                      # no second message
    assert s.tn.log("no_trade")[0]["why"] == "cancelled by you"


# -- the Trade page's Entry sheet (lot P4f): this trade's price within the plan, before Approve ---------------------------

def test_b_s_entry_sheet_shows_its_figures_then_use_seals_that_cap(tmp_path, sdk_types):
    s = a_wait(tmp_path)
    d = desk(s)
    got = d.press(s.w["id"], "entry_price", value="3.50")
    assert got["ok"] and got["entry"]["refused"] is None
    rows = {r[0]: r[1] for r in got["entry"]["rows"]}
    assert rows["Entry"] == "$3.5333 → $3.5000" or rows["Entry"].replace(" ", " ") == "$3.5333 → $3.5000"
    assert "Max size" in rows and "RR" not in rows                                      # B's Target is its rule
    assert recs.entry_price(s.tn.sc.root, s.w["id"]) is None                            # shown, not written
    used = d.press(s.w["id"], "entry_use", value="3.50")
    assert used["ok"] and recs.entry_price(s.tn.sc.root, s.w["id"]) == D("3.50")
    assert used["state"]["card"]["entry"] == "≤ $3.5000"
    assert used["state"]["card"]["trigger"] == "1H close > 6-candle high"
    assert used["state"]["entry_editable"] and used["state"]["plan_entry"] == "3.50"      # the chart follows it
    assert d.press(s.w["id"], "approve")["ok"]
    [line] = [l for l in registry.read(s.tn.sc.approval / "intentions.jsonl")["lines"] if l.get("event") == "proposée"]
    assert line["limit_px"] == 3.5                                                        # the cap sealed at that price


def test_the_entry_sheet_refuses_beyond_the_plan_and_says_why_writing_nothing(tmp_path, sdk_types):
    s = a_wait(tmp_path)
    d = desk(s)
    above = d.press(s.w["id"], "entry_use", value="3.60")
    assert not above["ok"] and above["say"] == "Above the plan's max $3.5333"
    stop = d.press(s.w["id"], "entry_price", value="3.18")
    assert not stop["ok"] and stop["say"] == "At or under the stop $3.1800"
    assert recs.entry_price(s.tn.sc.root, s.w["id"]) is None


def test_c_s_entry_sheet_holds_the_strategy_s_minimum_rr(tmp_path, sdk_types):
    s = a_wait(tmp_path, order={"kind": "limit", "price": "3.30"})
    w = dict(s.w, risk=dict(s.w["risk"], min_rr_at_entry="1"))
    recs.write_waiting(s.tn.sc.root, w)
    d = desk(s)
    got = d.press(s.w["id"], "entry_price", value="3.45")                              # RR 0.63 at 3.45
    assert not got["ok"] and got["say"].startswith("RR 0.6")
    fine = d.press(s.w["id"], "entry_price", value="3.30")
    assert fine["ok"] and "RR" in {r[0] for r in fine["entry"]["rows"]}


def test_after_approve_this_trade_s_price_is_decided(tmp_path, sdk_types):
    s = a_wait(tmp_path)
    d, _ = authorised(s)
    got = d.press(s.w["id"], "entry_use", value="3.50")
    assert not got["ok"] and got["say"] == "This trade's price is decided."


def test_the_page_s_cancel_and_entry_sheet_reach_the_desk_over_http(tmp_path, sdk_types):
    import http.client
    from openinterests.research.momentum_breakout import web_decide as W
    s = a_wait(tmp_path)
    server = W.serve(desk(s), 0)

    def call(path, body):
        c = http.client.HTTPConnection("127.0.0.1", server.server_address[1], timeout=10)
        c.request("POST", path, body=json.dumps(body), headers={"Content-Type": "application/json", "X-OI-Decide": "1"})
        r = c.getresponse()
        return r.status, json.loads(r.read())
    try:
        status, got = call("/api/entry_price", {"plan": s.w["id"], "value": "3.50"})
        assert status == 200 and got["entry"]["value"] == "3.50"
        status, got = call("/api/cancel", {"plan": s.w["id"]})
        assert status == 200 and got["say"] == "Nothing to cancel."                     # routed: the desk answered
    finally:
        server.shutdown()


def test_a_prepared_entry_s_row_carries_its_chevron(tmp_path, sdk_types):
    s = a_wait(tmp_path)
    html = card(s)
    assert '<span data-q="entry">≤ $3.5333</span> <em>›</em>' in html


def test_the_sealed_sheet_holds_the_plan_s_cap_whatever_the_price_written(tmp_path, sdk_types):
    import pytest
    from openinterests.research.machine.execution import ExecutionRefusal
    from openinterests.research import recommendations_telegram as rt
    from tests.test_momentum_testnet_trader import ACCOUNT
    s = a_wait(tmp_path)
    recs.note(s.tn.sc.root, s.w["id"], {"kind": recs.ENTRY_PRICE, "price": "3.60", "at_ms": 0})
    with pytest.raises(ExecutionRefusal, match="beyond the plan's cap"):
        rt.propose_wait(s.tn.sc.root, s.tn.sc.approval, s.w, account=ACCOUNT, sz_decimals=0, now_ms=s.tn.sc.t * 1000)


def test_an_order_resting_keeps_its_trade_page_after_its_wait_ended(tmp_path, sdk_types):
    """A limit sent rests: its intention is consumed, its trade is not over — its page stays the trade's, never
    « not taken »; past its wait's end too (C rests from its placing)."""
    s = a_wait(tmp_path, order={"kind": "limit", "price": "3.30", "rests_ms": 48 * 3_600_000})
    placed_c(s)
    w = next(x for x in recs.waiting(s.tn.sc.root) if x["id"] == s.w["id"])
    w["valid_until_ms"] = s.tn.sc.t * 1000 - 1                                        # its wait over
    recs.write_waiting(s.tn.sc.root, w)
    [f] = pages.wait_fiches(s.tn.sc.root, s.tn.sc.approval, s.tn.sc.t * 1000)
    assert f["href"] == ui.wait_href(s.w["id"]) and f["status"] == "active"
    assert trade_view.ms_of(f["signal_expires_at"]) > s.tn.sc.t * 1000                  # until its order's own end


def test_a_wait_filled_reads_as_its_position_on_its_page(tmp_path, sdk_types):
    """B triggered and filled: the desk reads its position from where a wait is kept — never a page that fails."""
    s = a_wait(tmp_path)
    d, _ = authorised(s)
    s.trigger(s.tn.sc.t * 1000 + 1000)
    for _ in range(4):
        s.tn.cycle(dt=2)
    st = d.state(s.w["id"])
    assert st["panel"] == "filled" and st.get("position"), st.get("panel")


def test_a_part_filled_is_listed_a_position_its_rest_a_pending_order(tmp_path, sdk_types):
    from openinterests.orders import prepared
    from openinterests.research.momentum_breakout import trades
    s = a_wait(tmp_path, order={"kind": "limit", "price": "3.30", "rests_ms": 48 * 3_600_000})
    d, line = placed_c(s)
    s.tn.book.fill_part(line["cloid"], 4)
    for _ in range(2):
        s.tn.cycle()
    root, approval, now = s.tn.sc.root, s.tn.sc.approval, s.tn.sc.t * 1000
    fiches = pages.wait_fiches(root, approval, now)
    orders = prepared.orders(root, approval, fiches)
    b = trades.book(root, "0x" + "0" * 40, now_ms=now, post=s.tn.book.http, coins=["COINA"])
    b["positions"] = {"COINA": {"size": D("4"), "entry": D("3.30")}}
    b["stops"] = {"COINA": [{"px": D("3.18"), "sz": D("4")}]}
    html = trades.positions_body(fiches, marks={}, capture={"t_ms": now}, book=b, orders=orders, now_ms=now)
    #: THE PART FILLED A POSITION, ITS REST AN ORDER (M3, lot P4), in Portfolio's groups
    assert html.index('data-kind="held"') < html.index("1 pending order")
    assert '<div class="sub">4 COINA' in html                                      # its size, the part filled


def test_b_filled_says_its_target_2r_from_the_fill_on_its_page_and_its_message(tmp_path, sdk_types):
    s = a_wait(tmp_path)
    authorised(s)
    s.trigger(s.tn.sc.t * 1000 + 1000)
    for _ in range(4):
        s.tn.cycle(dt=2)
    [f] = pages.wait_fiches(s.tn.sc.root, s.tn.sc.approval, s.tn.sc.t * 1000)
    assert f["target"]["price"] == "3.99"                                              # 3.45 + 2 × (3.45 − 3.18)
    assert any("Target <b>3.99</b>" in m for m in s.tn.sent), s.tn.sent


def test_a_part_filled_reads_partly_filled_on_its_one_message_until_its_entry_ends(tmp_path, sdk_types):
    from openinterests.research.momentum_breakout import testnet as tnm
    base = {"ask": "3.45", "limit": "3.30", "qty": "416", "tif": "Gtc", "stop_plan": "3.18", "target": "3.62",
            "capital": "10000", "page": None, "avg": "3.30", "filled": "4", "fill_ms": 1_800_000_000_000,
            "stop": "3.18", "target_px": "3.62", "target_qty": "4"}
    assert "Partly filled" in tnm.cycle(7, "COINA", dict(base, stage="protected"))
    assert "Position open" in tnm.cycle(7, "COINA", dict(base, stage="protected", filled="416"))


# -- the independent review of b75f560d (2026-10-20): a part filled is a position; a protection said on facts --------------

def part_filled(tmp_path, n=4, cycles=2):
    s = a_wait(tmp_path, order={"kind": "limit", "price": "3.30", "rests_ms": 48 * 3_600_000})
    d, line = placed_c(s)
    s.tn.book.fill_part(line["cloid"], n)
    for _ in range(cycles):
        s.tn.cycle()
    return s, d, line


def test_a_part_filled_is_a_position_with_its_gestures_and_its_rest_s_cancel(tmp_path, sdk_types):
    s, d, line = part_filled(tmp_path)
    st = d.state(s.w["id"])
    assert st["panel"] == "filled" and st["close"] in ("open", "stalled") and st["cancel"] == "Cancel the rest"
    assert st["fill"]["size"] == "4"
    q = D(str(line["quantity"]))
    assert f"{(q - 4).normalize():f} at $3.3000" in st["position"]                    # the rest, the only order left
    assert "Partly filled" in st["head"]
    #: Positions: the part a position, its rest an order — the count and the rows agree
    orders, html = positions_of(s)
    [o] = orders
    assert o["state"] == "partly" and f"{(q - 4).normalize():f} COINA · Limit $3.3000" in html
    assert '<div class="fig osz">Partly filled</div>' in html


def test_the_stop_is_said_resting_only_on_the_trader_s_own_stop_covering_what_is_held(tmp_path, sdk_types):
    s, d, line = part_filled(tmp_path, cycles=0)                                       # filled, the trader not yet there
    st = d.state(s.w["id"])
    assert st["panel"] == "prepared" and "resting ✓" not in json.dumps(st, ensure_ascii=False)
    for _ in range(2):
        s.tn.cycle()
    st = d.state(s.w["id"])
    assert '<span>Stop</span><b class="">$3.1800 <em>resting ✓</em>' in st["position"]
    assert trade_view.stop_state([{"qty": D("2")}], D("4")) == '<span class="amb">covers 2 of 4</span>'
    assert trade_view.stop_state([], D("4")) == ""


def test_a_stop_moved_during_a_part_is_bounded_on_the_whole_sealed_size(tmp_path, sdk_types):
    s, d, line = part_filled(tmp_path)
    facts = d._move_facts(d._plan(s.w["id"]))
    assert facts["qty"] == D("4") and facts["bound_qty"] == D(str(line["quantity"]))
    #: 3.10: within the budget for the 4 held, beyond it for the whole sealed size — refused on the page
    sheet = d._move_sheet(facts, "stop", D("3.10"))
    assert sheet["refused"]


def test_the_trader_bounds_a_stop_moved_during_a_part_on_the_whole_sealed_size(tmp_path, sdk_types):
    from openinterests.orders import moves as mv
    s, d, line = part_filled(tmp_path)
    w = registry.Writer(d._moves_path())                                              # the register's own writer
    w.append({"event": mv.STOP_MOVE, "intention_id": line["intention_id"], "plan_id": s.w["id"],
              "request_id": "r1", "stop": "3.10", "at_ms": s.tn.sc.t * 1000})
    s.tn.cycle()
    assert s.tn.log("stop_move_refused") and not [l for l in s.tn.log("level") if l.get("set")]


def test_once_triggered_why_says_the_event_and_entry_no_moment_to_come(tmp_path, sdk_types):
    s = a_wait(tmp_path, order={"kind": "limit", "price": "3.30", "rests_ms": 48 * 3_600_000})
    placed_c(s)
    [f] = pages.wait_fiches(s.tn.sc.root, s.tn.sc.approval, s.tn.sc.t * 1000)
    why = trade_view.why(None, "", wait=f["wait"])
    assert "Triggered" in why and "Waits for" not in why and "Invalid" not in why
    assert trade_view.wait_entry(f, D("3.30")) == "$3.3000 · limit"


def test_a_card_replaced_is_folded_and_disarmed_its_confirm_says_its_act(tmp_path, sdk_types):
    s = a_wait(tmp_path)
    d, double = desk(s), s.tn.sc.double
    assert d.press(s.w["id"], "approve")["state"]["confirm_label"] == "Prepare trade"   # the act: prepared, not sent
    first = next(iter(m for m in double.envoyes.values() if "COINA" in m["text"]))
    recs.write_waiting(s.tn.sc.root, dict(s.w, stop="3.10"))                           # its figures moved
    assert d.press(s.w["id"], "approve")["ok"]
    assert "· replaced by #2" in first["text"] and first["reply_markup"] is None


def test_a_prepared_page_or_one_choosing_its_entry_puts_its_trade_first_on_a_phone(tmp_path, sdk_types):
    """ONE PHONE LAYOUT FOR MARKET AND LIMIT (independent review of b70bcb7, Builder lot B): a prepared entry's page and
    a page choosing its entry at the trade, at Market included; a page validated before keeps its own."""
    s = a_wait(tmp_path)
    f = fiche_of(s)
    from openinterests.research.momentum_breakout import telegram as tg
    page = trade_view.decide_page(f, tg.numbers(f, price=None), top={}, p=None, capture=None,
                                  now_ms=s.tn.sc.t * 1000, perps=None, base=None)
    assert page.startswith(trade_view.PREPARED_PHONE)
    plain = trade_view.decide_page({k: v for k, v in f.items() if k != "wait"}, tg.numbers(f, price=None), top={},
                                   p=None, capture=None, now_ms=s.tn.sc.t * 1000, perps=None, base=None)
    assert trade_view.PREPARED_PHONE not in plain
    chosen = trade_view.decide_page(dict({k: v for k, v in f.items() if k != "wait"}, entry_options={"options": []},
                                         entry_choice="Market"), tg.numbers(f, price=None), top={}, p=None,
                                    capture=None, now_ms=s.tn.sc.t * 1000, perps=None, base=None)
    assert chosen.startswith(trade_view.PREPARED_PHONE)


# -- the independent review of 54c1f15a (2026-10-20) ---------------------------------------------------------------------

def test_a_stop_covering_part_of_the_size_shows_no_amount_for_the_whole(tmp_path, sdk_types):
    from openinterests.research.momentum_breakout import web
    s, d, line = part_filled(tmp_path)
    f = d._plan(s.w["id"])
    pos = web.position(f, D("3.45"))
    part = [{"intent": "protect", "open": True, "trigger": D("3.18"), "qty": D("2")}]
    html = trade_view.position_card(f, pos, None, part, None, s.tn.sc.t * 1000)
    assert "covers 2 of 4" in html and "<span>To the stop</span>" not in html
    whole = [dict(part[0], qty=D("4"))]
    html = trade_view.position_card(f, pos, None, whole, None, s.tn.sc.t * 1000)
    assert "<span>To the stop</span>" in html


def test_no_r_multiple_is_said_as_final_while_part_filled(tmp_path, sdk_types):
    s, d, line = part_filled(tmp_path)
    page = d.state(s.w["id"])["position"]
    assert 'data-risk="0"' in page and "R</span>" not in page and "R ·" not in page.split("To the stop")[1][:80]


def test_after_a_cancel_the_card_speaks_in_the_past(tmp_path, sdk_types):
    s = a_wait(tmp_path)
    d, _ = authorised(s)
    st = d.press(s.w["id"], "cancel")["state"]
    assert st["card"]["entry"] == "≤ $3.5333" and st["card"]["stop"] == "$3.1800" and st["card"]["target"] == "2R"
    assert not any("at the fill" in v or "after the" in v for v in st["card"].values())


def test_b_s_leverage_is_not_shown_before_its_order_is_sent(tmp_path, sdk_types):
    s = a_wait(tmp_path)
    d = desk(s)
    assert d.press(s.w["id"], "approve")["state"]["lev"] is None                       # set at its send, by the margin rule
    d.press(s.w["id"], "confirm", quote_at=d.state(s.w["id"])["quote"]["id"])
    assert d.state(s.w["id"])["lev"] is None
    c = a_wait(tmp_path / "c", order={"kind": "limit", "price": "3.30"})
    dc = desk(c)
    assert dc.press(c.w["id"], "approve")["state"]["lev"]                               # C: its confirmed figures' own


def test_the_telegram_list_says_a_limit_s_rr_at_its_limit(tmp_path, sdk_types):
    from openinterests.research import recommendations_telegram as rt
    s = a_wait(tmp_path)
    r = {k: v for k, v in s.w.items() if k != "waiting"}
    a = dict(r, order={"kind": "limit", "price": "3.30"})
    assert rt.list_rr(a, D("3.45")) == ui.rr_now(recs.as_plan(a), D("3.30")) != rt.list_rr(r, D("3.45"))


def test_a_wait_cancelled_says_its_condition_in_the_past_on_its_page(tmp_path, sdk_types):
    s = a_wait(tmp_path)
    d, _ = authorised(s)
    d.press(s.w["id"], "cancel")
    f = fiche_of(s)
    why = trade_view.why(None, "", wait=f["wait"])
    assert "Waits for" not in why and "Invalid" not in why and "Condition" in why
    assert "after the" not in trade_view.wait_entry(f, D("3.5333"))


# -- the independent review of 29cfa67c (2026-10-21): the chart follows the price applied; the condition before the act --

def test_the_chart_draws_the_plan_at_the_price_applied_before_approve(tmp_path, sdk_types):
    import re
    from openinterests.research.momentum_breakout import market
    from openinterests.account import profile
    s = a_wait(tmp_path, order={"kind": "limit", "price": "3.30"})
    d = desk(s)
    used = d.press(s.w["id"], "entry_use", value="3.25")
    assert used["ok"] and used["state"]["plan_entry"] == "3.25"                         # live: the line and the box
    now = s.tn.sc.t * 1000
    bars = [{"t": now - (60 - i) * 14_400_000, "T": now - (59 - i) * 14_400_000 - 1, "o": "3.3", "h": "3.5", "l": "3.2",
             "c": "3.4", "v": "1"} for i in range(60)]
    html = market.plan_view(profile.attach(s.tn.sc.root, fiche_of(s)), candles=bars, capture=None, marks={},
                            account=None, now_ms=now)
    #: rendered: the plan's box and its Entry line at the price applied, never the rule's
    assert re.search(r'"entry":3\.25\b', html) and re.search(r'"held":\[\{"price":3\.25\b', html)


def test_the_page_moves_the_plan_s_line_and_box_on_the_price_applied():
    from openinterests.research.momentum_breakout import chart, web
    js = web.decide_js("Testnet", prepared=True)
    assert "if (s.plan_entry && window.oiPlanEntry) window.oiPlanEntry(+s.plan_entry);" in js
    assert "oiPlanEntry" not in web.decide_js("Testnet")                                # the immediate path's, untouched
    assert "window.oiPlanEntry = oiPlanEntry;" in chart.SWITCH_JS


def test_a_cancelled_wait_s_page_says_its_condition_at_once(tmp_path, sdk_types):
    from openinterests.research.momentum_breakout import web
    s = a_wait(tmp_path)
    d, _ = authorised(s)
    st = d.press(s.w["id"], "cancel")["state"]
    assert st["condition"] == "1H close > 6-candle high"
    assert 'w.textContent === "Invalid if"' in web.decide_js("Testnet", prepared=True)


# -- the user review of 747ab456 (2026-10-21): the chart as certain as the card; Entry's price and condition apart ----------

def test_a_trigger_row_only_for_a_wait_none_once_triggered_none_on_the_immediate_path(tmp_path, sdk_types):
    s = a_wait(tmp_path)
    d, st = authorised(s)
    assert st["card"]["trigger"] == "1H close > 6-candle high"                  # Prepared: still awaited
    s.trigger(s.tn.sc.t * 1000 + 1000)
    from openinterests.account import profile
    from openinterests.research.momentum_breakout import telegram as tg
    f = profile.attach(s.tn.sc.root, fiche_of(s))
    assert trade_view.wait_trigger(f) == ""                                               # its fact is Why's now
    assert "<span>Trigger</span>" not in trade_view.decide_card(f, tg.numbers(f, price=None), base=None)
    w = {k: v for k, v in s.w.items() if k != "waiting"}
    a = profile.attach(s.tn.sc.root, recs.as_fiche(dict(w, status="open", order={"kind": "limit", "price": "3.30"}),
                                                    now_ms=s.tn.sc.t * 1000))
    html = trade_view.decide_card(a, tg.numbers(a, price=(D("3.30"), s.tn.sc.t * 1000)), base=None)
    assert "<span>Trigger</span>" not in html                                              # A: sent at Confirm


def test_b_s_chart_draws_no_target_before_its_fill_as_its_card_says_2r_from_the_fill(tmp_path, sdk_types):
    import re
    from openinterests.research.momentum_breakout import chart, market
    from openinterests.account import profile
    s = a_wait(tmp_path)
    now = s.tn.sc.t * 1000
    bars = [{"t": now - (60 - i) * 14_400_000, "T": now - (59 - i) * 14_400_000 - 1, "o": "3.3", "h": "3.5", "l": "3.2",
             "c": "3.4", "v": "1"} for i in range(60)]
    html = market.plan_view(profile.attach(s.tn.sc.root, fiche_of(s)), candles=bars, capture=None, marks={},
                            account=None, now_ms=now)
    held = re.search(r'"held":(\[[^\]]*\])', html).group(1)
    assert '"title":"Target"' not in held and '"title":"Stop"' in held and '"target_rule":true' in html
    #: no reward box either: its top would be a price not known before the fill
    assert "if (!p.target_rule && known(p.target) && known(e0))" in chart.DRAW_JS
    #: C's Target is its price: drawn
    c = a_wait(tmp_path / "c", order={"kind": "limit", "price": "3.30"})
    html = market.plan_view(profile.attach(c.tn.sc.root, fiche_of(c)), candles=bars, capture=None, marks={},
                            account=None, now_ms=now)
    assert '"title":"Target"' in re.search(r'"held":(\[[^\]]*\])', html).group(1) and '"target_rule"' not in html


# -- the Telegram card and confirmation of a prepared entry say what its page says (found registering UX-P) -----------

def _telegram_screens(tmp_path, order=None):
    s = a_wait(tmp_path, order=order)
    d = desk(s)
    assert d.press(s.w["id"], "approve")["ok"]
    r = s.tn.sc.service.repondeur
    [line] = [l for l in registry.read(s.tn.sc.approval / "intentions.jsonl")["lines"] if l.get("event") == "proposée"]
    [confirm] = [m["text"] for m in s.tn.sc.double.envoyes.values()]
    return r._ecran_initial(line), confirm


def test_b_s_telegram_screens_say_its_condition_its_cap_and_its_target_s_rule(tmp_path, sdk_types):
    for text in _telegram_screens(tmp_path):
        assert "Trigger <b>1H close &gt; 6-candle high</b>\nEntry <b>≤ 3.5333</b>\n" in text, text
        assert "Target <b>2R from the fill</b>" in text and "Max size <b>" in text
        assert "RR" not in text and "≈" not in text and "3.6200" not in text
        #: its leverage is set on the order sent at its trigger: its side alone before (independent review, 04b4952a)
        assert "isolated" not in text


def test_c_s_telegram_screens_say_its_exact_limit_after_its_condition(tmp_path, sdk_types):
    for text in _telegram_screens(tmp_path, order={"kind": "limit", "price": "3.30"}):
        assert "Trigger <b>1H close &gt; 6-candle high</b>\nEntry <b>3.3000</b> · limit\n" in text, text
        assert "≤" not in text and "≈" not in text and "Size <b>" in text
        assert "RR <b>" in text and "at 3.3000" in text
    assert "× isolated" in text                                                        # C's confirmed leverage, kept


def test_a_short_wait_s_telegram_screens_say_its_floor_its_condition_and_its_target_s_rule(tmp_path, sdk_types):
    from openinterests.research import recommendations_telegram as rt
    s = a_wait(tmp_path)
    r = dict(s.w, direction="short", initial_stop="3.80", target=dict(s.w["target"], price="3.20"),
             entry=dict(s.w["entry"], worst_entry="3.40"))
    card = rt.card(r, 1, price=(D("3.45"), s.tn.sc.t * 1000), off="Testnet orders are off")
    assert "Trigger <b>1H close &gt; 6-candle high</b>\nEntry <b>≥ " in card, card
    assert "Target <b>2R from the fill</b>" in card and "RR" not in card and "≈" not in card
    confirm = rt.short_confirmation(r, 1, price=(D("3.45"), s.tn.sc.t * 1000), until_ts=s.tn.sc.t + 60,
                                    quote={"limit_px": 3.40, "qty": 100, "risk_usd": 40, "leverage": 5})
    assert "🔴 Short" in confirm and "isolated" not in confirm
    assert "Trigger <b>1H close &gt; 6-candle high</b>\nEntry <b>≥ 3.4000</b>\n" in confirm, confirm
    assert "Max size <b>100 COINA</b>" in confirm and "Target <b>2R from the fill</b>" in confirm
    #: an immediate short's screens, untouched
    plain = {k: v for k, v in r.items() if k not in ("waiting", "order")}
    assert "Entry <b>≥ " in rt.short_confirmation(plain, 1, price=None, until_ts=None,
                                                    quote={"limit_px": 3.40, "qty": 100, "risk_usd": 40})
    assert "2R from the fill" not in rt.card(plain, 1, price=(D("3.45"), s.tn.sc.t * 1000), off="x")


def test_the_telegram_card_says_the_price_set_on_the_page(tmp_path, sdk_types):
    s = a_wait(tmp_path, order={"kind": "limit", "price": "3.30"})
    d = desk(s)
    assert d.press(s.w["id"], "entry_use", value="3.25")["ok"]
    assert d.press(s.w["id"], "approve")["ok"]
    r = s.tn.sc.service.repondeur
    [line] = [l for l in registry.read(s.tn.sc.approval / "intentions.jsonl")["lines"] if l.get("event") == "proposée"]
    assert "\nEntry <b>3.2500</b> · limit\n" in r._ecran_initial(line)


def test_a_wait_filled_dates_its_entry_at_its_trigger_close_never_at_its_wait(tmp_path, sdk_types):
    """Found preparing N3's screens: a filled wait's Why said « triggered » at the close its wait was written."""
    from openinterests.research.strategies import trade_top
    from openinterests.research.strategies.trade_top import paris_day
    s = a_wait(tmp_path)
    authorised(s)
    close = s.tn.sc.t * 1000 + 1000
    s.trigger(close)
    [f] = pages.wait_fiches(s.tn.sc.root, s.tn.sc.approval, s.tn.sc.t * 1000)
    from tests.test_strategies_arming import b_doc
    doc = b_doc()                                                                     # a version on its units' closes
    f = dict(f, rec_signal=dict(f["rec_signal"], configuration=s.w["configuration"]))
    got = trade_top.of(f, doc)
    assert got["events"][1][2] == f"triggered {paris_day(close)}" and got["entry_ms"] == close
