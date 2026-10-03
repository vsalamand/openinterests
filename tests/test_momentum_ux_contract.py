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
def _under_the_rule(f, step):
    """The real plan as the 2026-10-03 rule issues it: its buy limit at 2R,
    and every figure measured at that limit — size and risk (1 %), stop
    distance, +2R, the Target's and the obstacles' R — never from B."""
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
    f.update(size_ref=str(size), risk_ref_usd=str(size * distance),
             stop_distance_pct=str((distance / top * 100).quantize(D("0.01"))),
             activation_2r_price=str((top + 2 * distance).quantize(D(step))))
    f["target"] = dict(f["target"], r_from_plan=targets.r_at(f["target"]["price"], top, stop),
                       obstacles=[dict(o, r_from_plan=targets.r_at(o["price"], top, stop))
                                  for o in f["target"]["obstacles"]])
    return f


PLAN = _under_the_rule(json.loads((HERE / "hbar_plan.json").read_text()), "0.00001")
SCAN = json.loads((HERE / "hbar_scan.json").read_text())
BTC = _under_the_rule(json.loads((HERE / "btc_plan.json").read_text()), "1")
BTC_SCAN = json.loads((HERE / "btc_scan.json").read_text())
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
    return f


def order(f=None, number=1, szd=0):
    fiche, why_not = tn.fiche_for(f or plan(), number, OPENED_MS // 1000 - 160,
                                  account=ACCOUNT, sz_decimals=szd, page_url=PAGE)
    assert fiche is not None, why_not
    return fiche


def btc():
    return copy.deepcopy(BTC)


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
        testnet={"proposee": order(), "busy": "a trade (#1) is active on HBAR"}),
    "card-above-max-price": lambda: tg.plan_card(
        plan(), 1, page_url=PAGE, price=("0.11312", OPENED_MS),
        testnet={"proposee": order(), "busy": None}),
    "card-no-price": lambda: tg.plan_card(plan(), 1, page_url=PAGE, price=None,
                                          testnet={"proposee": order(), "busy": None}),
    "card-plan-closed": lambda: tg.closed_view(plan(entry_window=dict(
        PLAN["entry_window"], state="target reached", closed_at="2026-10-03T09:12:00.000Z",
        closed_price="0.13101")), 1),
    # -- the confirmation and the card after a decision -------------------------------------
    "confirmation": lambda: tn.confirmation(plan(), order(), 1, price=NOW,
                                            until_ts=OPENED_MS // 1000 + 60),
    "decided-confirmed": lambda: tn.decided(order(), 1, approved=True),
    "decided-rejected": lambda: tn.decided(order(), 1, approved=False),
    "expired": lambda: tg.expired_view(tg.view_from_fiche(plan()), 1,
                                       at_ts=rec.ms(PLAN["signal_expires_at"]) // 1000),
    "position-open": lambda: tg.position_view(declared(plan()), 1, journal_url=PAGE),
    # -- the order's real cycle ----------------------------------------------------------------
    "order-sent": lambda: tn.sent(1, "HBAR", qty=442.0, limit_px="0.11290"),
    "filled": lambda: tn.filled(1, "HBAR", qty=D(442), requested=D(442), avg=D("0.10532"),
                                stop="0.10161", at_ms=OPENED_MS + 140_000),
    "partly-filled": lambda: tn.filled(1, "HBAR", qty=D(300), requested=D(442),
                                       avg=D("0.10532"), stop="0.10161",
                                       at_ms=OPENED_MS + 140_000),
    "not-executed": lambda: tn.not_filled(1, "HBAR", limit_px="0.11290"),
    "rejected": lambda: tn.rejected(1, "HBAR", why_text="Insufficient margin to place order."),
    "no-trade": lambda: tn.no_trade(1, "HBAR", why_text=(
        "a position is already open on HBAR: one trade at a time")),
    "protected": lambda: tn.protected(1, "HBAR", trigger=0.10161, qty=442.0),
    "target-sale-placed": lambda: tn.target_sale_placed(1, "HBAR", qty=D(147),
                                                        price=0.13096),
    "a-third-sold": lambda: tn.target_sold(1, "HBAR", qty=D(147), avg=D("0.13096")),
    "exit": lambda: tn.exited(1, "HBAR", reason="trailing stop", res=tn.result([
        {"side": "B", "px": "0.10532", "sz": "442", "fee": "0.0209"},
        {"side": "A", "px": "0.13096", "sz": "147", "fee": "0.0087"},
        {"side": "A", "px": "0.12410", "sz": "295", "fee": "0.0165"}], stop="0.10161")),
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


def test_the_card_holds_the_seven_slots_in_their_order_and_nothing_else():
    card = STATES["btc-card-order-possible"]()
    slots = [l.split(" ")[0] for l in card.splitlines()[3:10]]
    assert slots == ["Price", "Entry", "Stop", "Target", "RR", "Size", "Risk"]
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
    from openinterests.research.momentum_breakout import pages
    page = pages.render_plan(plan(), rendered_ms=OPENED_MS)
    for needed in ("Structure (4h)", "Context (Daily)", "EMA 50 (0.084209)", "RSI 60",
                   "ADX 52", "Target", "+2R"):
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
