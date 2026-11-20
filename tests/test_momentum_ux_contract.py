"""THE MOMENTUM TELEGRAM UX CONTRACT, STATE BY STATE — on the real HBAR plan.

Vincent, 2026-10-02 (the first real v3 card, HBAR): one mobile reference for
the list, the card, the confirmation and every message after a decision,
with the trader stopped, an order possible, an order sent, a position open
and a plan ended. Reference: docs/machine/MOMENTUM-TELEGRAM-UX.md.

EACH STATE'S EXACT TEXT is a file under tests/fixtures/momentum/ux/, rendered
here from the plan Hyperliquid's data produced (`hbar_plan.json`, issued on
2026-10-02 at 14:36 UTC). A VISIBLE CHANGE OF THE CONTRACT IS VINCENT'S
DECISION: these files change only with it —

    OI_UX_GOLDENS=write pytest tests/test_momentum_ux_contract.py

rewrites them, and the diff is what he validates. An internal correction
leaves them untouched.
"""
from __future__ import annotations

from tests.profile_scene import budgeted
import copy
import json
import os
from decimal import Decimal
from pathlib import Path

import pytest

from openinterests.research.momentum_breakout import facts as why
from openinterests.research.momentum_breakout import record as rec
from openinterests.research.momentum_breakout import telegram as tg
from openinterests.research.momentum_breakout import testnet as tn
from openinterests.research.momentum_breakout import watch as W

D = Decimal
HERE = Path(__file__).parent / "fixtures" / "momentum"
GOLDEN = HERE / "ux"
def _under_the_rule(f, step, mark):
    """The real plan as the 2026-10-03 rule issues it: its buy limit at 2R;
    size, risk (1 %) and stop distance at that limit; its reference price the
    detection's `mark` (the limit when the mark is above it), from which the
    plan's RR, +2R and the obstacles' R are measured — never from B."""
    from decimal import ROUND_DOWN
    from openinterests.research.momentum_breakout import plans, targets
    w = f["entry_window"]
    top, basis = plans.buy_limit(D(w["max_price"]), w["max_basis"], target=f["target"]["price"],
                                 stop=f["initial_stop"], step=D(step))
    stop, distance = D(f["initial_stop"]), top - D(f["initial_stop"])
    szd = max(0, -D(f["size_ref"]).normalize().as_tuple().exponent)
    size = (D(f["reference_capital_usd"]) * D("0.01") / distance).quantize(
        D(10) ** -szd, rounding=ROUND_DOWN)
    f["entry_window"] = dict(w, max_price=str(top), max_basis=basis)
    f["entry"] = dict(f["entry"], price=str(top))
    ref = min(D(str(mark)), top)
    f.update(size_ref=str(size), risk_ref_usd=str(size * distance),
             stop_distance_pct=str((distance / top * 100).quantize(D("0.01"))),
             activation_2r_price=str((ref + 2 * (ref - stop)).quantize(D(step))))
    f["execution"] = dict(f["execution"], suggested=dict(f["execution"]["suggested"],
                                                         entry_price=str(ref), size=str(size)))
    f["target"] = dict(f["target"], r_from_plan=targets.r_at(f["target"]["price"], ref, stop),
                       obstacles=[dict(o, r_from_plan=targets.r_at(o["price"], ref, stop))
                                  for o in f["target"]["obstacles"]])
    return f


SCAN = json.loads((HERE / "hbar_scan.json").read_text())
BTC_SCAN = json.loads((HERE / "btc_scan.json").read_text())


def _mark(scan, coin):
    return next(c["mark"] for c in scan["candidates"] if c["coin"] == coin)


PLAN = _under_the_rule(json.loads((HERE / "hbar_plan.json").read_text()), "0.00001",
                       _mark(SCAN, "HBAR"))
BTC = _under_the_rule(json.loads((HERE / "btc_plan.json").read_text()), "1", _mark(BTC_SCAN, "BTC"))
#: The BTC card opened at 10:13:46 Paris on 2026-10-03, as on Vincent's phone.
BTC_NOW = ("84978.0", rec.ms("2026-10-03T08:13:46.000Z"))
BTC_PAGE = "http://192.168.1.6:8787/plan-mbs-BTC-2026100212-2026100216.html"
ACCOUNT = "0x" + "c3" * 20
PAGE = "http://192.168.1.6:8787/plan-mbs-HBAR-2026093012-2026100120.html"
#: The card opened at 16:39:23 Paris (14:39:23 UTC), as on Vincent's phone.
OPENED_MS = rec.ms("2026-10-02T14:39:23.000Z")
NOW = ("0.10532", OPENED_MS)


def plan(**over):
    f = copy.deepcopy(PLAN)
    f.update(over)
    return budgeted(f)


def order(f=None, number=1, szd=0):
    fiche, why_not = tn.fiche_for(f or plan(), number, OPENED_MS // 1000 - 160,
                                  account=ACCOUNT, sz_decimals=szd, page_url=PAGE)
    assert fiche is not None, why_not
    return fiche


def btc():
    return budgeted(copy.deepcopy(BTC))


def rows(no_order, scan=None, f=None, number=1):
    scan, f = scan or SCAN, f or plan()
    c = scan["candidates"][0]
    return [{"coin": f["instrument"], "number": number, "state": "to decide", "reason": None,
             "nonce": "n", "expires_ms": rec.ms(f["signal_expires_at"]), "no_order": no_order,
             "metrics": why.deltas_v3(c, f)}]


def declared(f):
    f["execution"] = dict(f["execution"], state="declared", declared={
        "at": "2026-10-02T14:41:42.000Z", "entry_price": "0.10532", "size": "442",
        "confirmed_at": "2026-10-02T14:41:43.000Z", "venue": "Hyperliquid Testnet",
        "off_plan": []}, risk_taken_usd="1.64", risk_taken_pct="0.33")
    return f


TRADE_PAGE = "http://192.168.1.6:8787/trade/1"
CYCLE = {"ask": "0.10532", "limit": 0.10532, "qty": "1347", "stop_plan": "0.10161",
         "target": "0.13096", "capital": "500", "page": TRADE_PAGE}
FILL = {"avg": "0.10532", "filled": "1347", "fill_ms": OPENED_MS + 140_000}


#: AN HOUR OF FUNDING PAID inside the trade (lot 4: the close is net of it)
HBAR_FUNDING = {"time": 2, "delta": {"type": "funding", "coin": "HBAR", "usdc": "-0.12"}}
def _rule_stalled(resting, left, rule="time exit"):
    """The trader's own words for an incomplete exit by the rule, its Testnet read doubled with `resting`."""
    from openinterests.research.momentum_breakout.trader import Trader
    t = Trader.__new__(Trader)
    t.tx = type("Tx", (), {"_info": lambda self, body: resting})()
    t.account = "0x0"
    return tn.alert(1, "HBAR", t._rule_stalled({"coin": "HBAR"}, rule, D(left)))


STATES = {
    # -- BTC, 2026-10-03: a Target close above the pivot, the limit at 2R ----------------
    "btc-list-orders-on": lambda: tg.scan_list(BTC_SCAN, rows(None, BTC_SCAN, btc(), 2),
                                               url="http://192.168.1.6:8787"),
    "btc-card-order-possible": lambda: tg.plan_card(
        btc(), 2, page_url=BTC_PAGE, price=BTC_NOW,
        testnet={"proposee": order(btc(), 2, szd=5), "busy": None}),
    "btc-card-orders-off": lambda: tg.plan_card(btc(), 2, page_url=BTC_PAGE, price=BTC_NOW,
                                                off="Testnet orders are off"),
    "btc-confirmation": lambda: tn.confirmation(btc(), order(btc(), 2, szd=5), 2, price=BTC_NOW,
                                                until_ts=BTC_NOW[1] // 1000 + 60),
    # -- the list --------------------------------------------------------------------------
    "list-orders-off": lambda: tg.scan_list(SCAN, rows("Testnet orders are off"),
                                            url="http://192.168.1.6:8787"),
    "list-orders-on": lambda: tg.scan_list(SCAN, rows(None), url="http://192.168.1.6:8787"),
    # -- the card ------------------------------------------------------------------------
    "card-orders-off": lambda: tg.plan_card(plan(), 1, page_url=PAGE, price=NOW,
                                            off="Testnet orders are off"),
    "card-order-possible": lambda: tg.plan_card(
        plan(), 1, page_url=PAGE, price=NOW, testnet={"proposee": order(), "busy": None}),
    "card-contract-busy": lambda: tg.plan_card(
        plan(), 1, page_url=PAGE, price=NOW,
        testnet={"proposee": order(), "busy": "one trade per market · #1 open on HBAR"}),
    "card-above-max-price": lambda: tg.plan_card(
        plan(), 1, page_url=PAGE, price=("0.11312", OPENED_MS),
        testnet={"proposee": order(), "busy": None}),
    "card-no-price": lambda: tg.plan_card(plan(), 1, page_url=PAGE, price=None,
                                          testnet={"proposee": order(), "busy": None}),
    "card-plan-closed": lambda: tg.closed_view(plan(entry_window=dict(
        PLAN["entry_window"], state="target reached", closed_at="2026-10-03T09:12:00.000Z",
        closed_price="0.13101")), 1),
    #: Vincent, 2026-10-04: a recommendation proposed anew as a Testnet order
    "card-replaced": lambda: tg.replaced_view(PLAN, 4, 5),
    #: Vincent, 2026-10-04 (BRENTOIL): Testnet's price under the plan's stop
    "card-testnet-refuses": lambda: tg.plan_card(plan(), 1, page_url=PAGE,
                                                 price=("0.10100", OPENED_MS),
                                                 testnet={"proposee": order(), "busy": None}),
    "card-plan-withdrawn": lambda: tg.closed_view(plan(entry_window=dict(
        PLAN["entry_window"], state="withdrawn", closed_at="2026-10-03T14:00:00.000Z",
        closed_price="0.10400")), 1),
    # -- the confirmation and the card after a decision -------------------------------------
    "confirmation": lambda: tn.confirmation(plan(), order(), 1, price=NOW,
                                            until_ts=OPENED_MS // 1000 + 60),
    "decided-confirmed": lambda: tn.decided(order(), 1, approved=True),
    "decided-rejected": lambda: tn.decided(order(), 1, approved=False),
    "expired": lambda: tg.expired_view(tg.view_from_fiche(plan()), 1,
                                       at_ts=rec.ms(PLAN["signal_expires_at"]) // 1000),
    "position-open": lambda: tg.position_view(declared(plan()), 1, journal_url=PAGE),
    # -- the order's real cycle: ONE message, edited (Vincent, 2026-10-04) ----------------------
    #: the Testnet ask 0.10532 read when the order leaves, the limit sent there,
    #: 1 % of $500 between it and the stop 0.10161: 5 / 0.00371 → 1347
    "cycle-order-sent": lambda: tn.cycle(1, "HBAR", dict(CYCLE, stage="sent")),
    "cycle-filled": lambda: tn.cycle(1, "HBAR", {**CYCLE, **FILL, "stage": "filled"}),
    "cycle-partly-filled": lambda: tn.cycle(1, "HBAR", {**CYCLE, **FILL, "filled": "900",
                                                       "stage": "filled"}),
    "cycle-position-open": lambda: tn.cycle(1, "HBAR", {
        **CYCLE, **FILL, "stop": 0.10161, "target_qty": "449", "target_px": 0.13096,
        "stage": "target_sale"}),
    #: ONE OBJECT PER TRADE (2026-10-06): a third sold and the exit edit the same message
    "cycle-closed": lambda: tn.cycle(1, "HBAR", dict(
        CYCLE, **FILL, stage="closed", reason="trailing stop", pnl_usd="9.26", r="5.6",
        fees_usd="0.0461", bought="1347", sold="1347", avg_entry="0.10532", avg_exit="0.12638",
        #: HISTORY'S NET AND R, THE FUNDING APART (Vincent, 2026-11-13, D2; it replaces the net with funding of 2026-10-14)
        funding_usd="-0.12", net_usd="9.14", r_net="5.57")),
    "cycle-not-executed": lambda: tn.cycle(1, "HBAR", dict(CYCLE, stage="not_filled")),
    "cycle-rejected": lambda: tn.cycle(1, "HBAR", dict(
        CYCLE, why="Insufficient margin to place order.", stage="rejected")),
    #: ONE TRADE PER MARKET, NAMED (Vincent, 2026-10-14, « ok sur tout »)
    "no-trade": lambda: tn.no_trade(1, "HBAR", why_text="one trade per market · #1 open on HBAR"),
    "exit": lambda: tn.exited(1, "HBAR", reason="trailing stop", res=tn.net_result([
        {"side": "B", "px": "0.10532", "sz": "442", "fee": "0.0209", "time": 1},
        {"side": "A", "px": "0.13096", "sz": "147", "fee": "0.0087", "time": 3},
        {"side": "A", "px": "0.12410", "sz": "295", "fee": "0.0165", "time": 4}], [HBAR_FUNDING],
        coin="HBAR", stop="0.10161"), page=TRADE_PAGE),
    #: CLOSE POSITION, pressed on the web (2026-10-05): the exit, and the close
    #: that found no buyer after its attempts.
    "exit-closed-by-you": lambda: tn.exited(1, "HBAR", reason="closed by you", res=tn.net_result([
        {"side": "B", "px": "0.10532", "sz": "442", "fee": "0.0209", "time": 1},
        {"side": "A", "px": "0.11020", "sz": "442", "fee": "0.0219", "time": 4}], [HBAR_FUNDING],
        coin="HBAR", stop="0.10161"), page=TRADE_PAGE),
    "alert-close-not-complete": lambda: tn.alert(1, "HBAR", (
        "the close is not complete after 5 attempts — 221 still held, under its stop; "
        "press Close position again")),
    #: THE RULE AFTER THE FILL (lot 6b, validated by Vincent 2026-10-14): its exit said by its reason, and an
    #: incomplete exit said as it is — what remains open, the stop Testnet holds, a human check
    "exit-time-exit": lambda: tn.exited(1, "HBAR", reason="time exit", res=tn.net_result([
        {"side": "B", "px": "0.10532", "sz": "442", "fee": "0.0209", "time": 1},
        {"side": "A", "px": "0.11020", "sz": "442", "fee": "0.0219", "time": 4}], [HBAR_FUNDING],
        coin="HBAR", stop="0.10161"), page=TRADE_PAGE),
    "exit-thesis-exit": lambda: tn.exited(1, "HBAR", reason="thesis exit", res=tn.net_result([
        {"side": "B", "px": "0.10532", "sz": "442", "fee": "0.0209", "time": 1},
        {"side": "A", "px": "0.10390", "sz": "442", "fee": "0.0206", "time": 4}], [HBAR_FUNDING],
        coin="HBAR", stop="0.10161"), page=TRADE_PAGE),
    "alert-rule-exit-stop-resting": lambda: _rule_stalled([{"coin": "HBAR", "reduceOnly": True, "isTrigger": True,
                                                           "triggerPx": "0.10161", "sz": "221"}], "221"),
    "alert-rule-exit-no-stop": lambda: _rule_stalled([], "221"),
    "alert-not-protected": lambda: tn.alert(1, "HBAR", (
        "position NOT protected — the stop at 0.10161 was not accepted (rejected); "
        "retrying")),
    "trader-stopped": lambda: W.stopped_text(OPENED_MS + 3_600_000, [
        {"coin": "HBAR", "held": D(442), "stops": [(D("0.10161"), D(442))],
         "sales": [(D("0.13096"), D(147))]}]),
}


@pytest.mark.parametrize("state", sorted(STATES))
def test_each_state_reads_exactly_as_the_reference(state):
    text = STATES[state]()
    path = GOLDEN / f"{state}.html"
    if os.environ.get("OI_UX_GOLDENS") == "write":
        path.write_text(text + "\n", encoding="utf-8")
    assert text + "\n" == path.read_text(encoding="utf-8"), (
        f"the visible contract of « {state} » changed — Vincent's decision")


# -- what the contract says beyond the texts ---------------------------------------------

def test_no_card_tells_to_enter_by_hand_above_the_pivot():
    """The entry is the order at Confirm, at the price then executable — no
    crossing of B, no manual entry (Vincent, 2026-10-02)."""
    for state, render in STATES.items():
        text = render().lower()
        assert "by hand" not in text and "enter above" not in text, state
        assert "declare your fill" not in text, state


def test_the_card_holds_the_six_slots_in_their_order_and_nothing_else():
    """No Risk line since 2026-10-13 (Vincent): the stop loss states it."""
    card = STATES["btc-card-order-possible"]()
    slots = [l.split(" ")[0] for l in card.splitlines()[3:10]]
    assert slots == ["Price", "Entry", "Stop", "Target", "RR", "Size", ""]
    for moved in ("Structure (4h)", "Context (Daily)", "EMA 50", "RSI", "Before it:",
                  "+2R", "convention", "weekly swing", "R to the Target", "Risk ≤"):
        assert moved not in card, f"{moved} belongs to the plan's page"


#: THE GRAMMAR, checked on every message the bot sends (Vincent, 2026-10-03).
GRAMMAR = [
    (r"\d{3,}\.0(?!\d)", "a « .0 » after a price"),
    (r"(?<![\d,.])\d{5,}(?![\d])", "a large number without its thousands separator"),
    (r"RR <b>(−|-|0\.0)", "an RR of zero or less"),
]


@pytest.mark.parametrize("state", sorted(STATES))
def test_every_message_keeps_the_grammar(state):
    import re
    text = STATES[state]()
    shown = re.sub(r'href="[^"]*"', "", text)            # what the reader sees
    for pattern, what in GRAMMAR:
        assert not re.search(pattern, shown), f"{state}: {what}"
    lines = text.splitlines()
    for k, line in enumerate(lines):
        if line.startswith("<a href") and k > 0:
            assert lines[k - 1] == "", f"{state}: a link right under text"
    assert shown.count("Testnet") <= 1, f"{state}: « Testnet » said twice"
    assert len(lines) <= 14, f"{state}: {len(lines)} lines"


def test_without_any_possible_order_the_absence_is_said_before_any_action():
    assert "⛔ No order can be sent: Testnet orders are off." in STATES["card-orders-off"]()
    assert "Recommendations only: no order can be sent (Testnet orders are off)." in \
        STATES["list-orders-off"]()
    assert "Recommendations only" not in STATES["list-orders-on"]()


def test_the_plan_page_holds_the_criteria_with_useful_rounded_numbers():
    """The card decides; the plan's page holds the detail (Vincent,
    2026-10-02) — never a raw 0.084208798693623339… on screen."""
    import re
    from openinterests.app import pages
    page = pages.render_plan(plan(), rendered_ms=OPENED_MS)
    for needed in ("Structure (4h)", "Context (Daily)", "EMA 50 (0.084209)", "RSI 60",
                   "ADX 52", "Target", "Why this plan"):
        assert needed in page, needed
    assert not re.search(r"\d\.\d{9,}", page), "a raw number reached the plan's page"


def test_no_visible_text_changes_without_vincent_s_validation():
    """Vincent, 2026-10-03: « un changement doit être validé, toujours ». Each
    reference text is pinned by its sha256 in VALIDATED.json; a visible
    change — wanted or not — fails here until he validates it and the file is
    updated with it. docs/LIVRAISON.md keeps that file out of any autonomous
    merge."""
    import hashlib
    manifest = json.loads((GOLDEN / "VALIDATED.json").read_text())
    got = {p.stem: hashlib.sha256(p.read_bytes()).hexdigest()
           for p in sorted(GOLDEN.glob("*.html"))}
    assert got == manifest["states"], "a visible text changed without Vincent's validation"


# -- one RR per plan (Vincent, 2026-10-03) ----------------------------------------------------

def test_one_rr_per_plan_on_the_list_the_card_and_the_plan_page():
    """The list, the card and the plan's page show the same RR, measured from
    the same price, named on the card."""
    from openinterests.research.momentum_breakout import facts, targets
    from openinterests.app import pages
    rr = targets.plan_rr(BTC)
    assert (rr["rr"], rr["price"], rr["basis"]) == (D("3.5"), D("84658.0"), "detection")
    assert facts.deltas_v3(BTC_SCAN["candidates"][0], BTC).startswith("RR 3.5 · ")
    card = tg.trade_lines(BTC, tg.numbers(BTC, price=BTC_NOW), network=None)
    assert [x for x in card if x.startswith("RR")] == [
        "RR <b>3.5</b> · from the detection price 84,658"]
    assert "RR 3.5 from the detection price 84,658" in "".join(pages._target_rows(BTC))


def test_the_buy_limit_keeps_two_r_without_being_the_rr_shown():
    """At the buy limit, and so at any fill under it, the exact RR is ≥ 2; the
    RR shown is the plan's, measured elsewhere — 2.0 only when the detection
    price was above the limit."""
    from openinterests.research.momentum_breakout import plans, targets
    for f in (BTC, PLAN):
        t, s, lim = (D(str(x)) for x in (f["target"]["price"], f["initial_stop"],
                                         f["entry_window"]["max_price"]))
        assert (t - lim) / (lim - s) >= 2
    for target, stop, top, step in ((87471, 83845, 92000, 1), (0.13096, 0.10161, 0.2, 0.00001),
                                    (101, 99, 100.9, 0.01), (5000, 1, 10000, 1)):
        lim, _ = plans.buy_limit(D(str(top)), "10% stop limit", target=target, stop=stop,
                                 step=D(str(step)))
        assert (D(str(target)) - lim) / (lim - D(str(stop))) >= plans.MIN_R_AT_LIMIT
    above = copy.deepcopy(BTC)
    above["execution"]["suggested"]["entry_price"] = above["entry_window"]["max_price"]
    assert targets.plan_rr(above)["basis"] == "buy limit"
    assert targets.plan_rr(above)["rr"] == D("2.0")


def test_the_fill_replaces_the_plan_rr():
    from openinterests.research.momentum_breakout import targets
    filled = declared(plan())
    rr = targets.plan_rr(filled)
    assert rr["basis"] == "fill"
    assert rr["rr"] == targets.rr(PLAN["target"]["price"],
                                  filled["execution"]["declared"]["entry_price"],
                                  PLAN["initial_stop"])
    assert f"RR <b>{rr['rr']}</b>" in tg.position_view(filled, 1)


def test_a_withdrawn_plan_stays_closed_and_refuses_approve():
    """Vincent, 2026-10-03: BTC #2, issued under the rule that measured from B,
    is withdrawn by hand; no replay of the marks reopens it, Approve is refused."""
    from openinterests.research.momentum_breakout import follow
    w = follow.withdraw(copy.deepcopy(BTC), at_ms=rec.ms("2026-10-03T14:00:00.000Z"),
                        mark="84900", why="issued under the superseded B rule")
    assert w["status"] == "closed" and w["entry_window"]["state"] == "withdrawn"
    assert w["events"][-1]["detail"] == "withdrawn: issued under the superseded B rule"
    assert rec.validate(w) == []
    entry = follow.ConditionalEntry(w)
    assert entry.observe(rec.ms("2026-10-03T14:05:00.000Z"), "84800") == []
    assert entry.window(w["entry_window"])["state"] == "withdrawn"
    assert tg.approval_refusal(w, ("84800", 0)).startswith("Closed: the plan was withdrawn")
    with pytest.raises(ValueError):
        follow.withdraw(w, at_ms=0, mark="1", why="twice")
