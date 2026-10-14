"""MARKETS, POSITIONS, LONG AND SHORT (Vincent, 2026-10-13 — five points validated):

1. Markets lists only the plans tradable now: no position row; no plan whose stop the price has already
   crossed (a long at or under its stop, a short at or above it); no plan on a market where a position is open
   (one trade per market, any strategy).
2. Positions lists every open position — a recommendation's as a Momentum plan's —, and a short's change is
   the gain of a short (the price down is green).
3. Long and short at a glance: a side pill, « Long » green, « Short » red, on every row and on the trade block;
   🟢 Long / 🔴 Short on the Telegram card and confirmation.
4. The RR of a short is (price − Target) / (stop − price), in neutral white.
5. The leverage only when true: none before Approve; from Approve, the quote's isolated leverage — the margin
   rule's at that moment (2026-10-13: the highest, at most 10×, whose liquidation lies beyond the stop) — which
   the trader sends or refuses (Confirm again), never changes silently."""
from __future__ import annotations

import json
import re
from decimal import Decimal as D

import pytest

from openinterests.research import recommendations as recs
from openinterests.research.momentum_breakout import market, quotes, trades, ui
from tests.test_momentum_ui import AAVE, SCAN, SUN_0601, a_plan, before_the_trade, capture_of, rows
from tests.test_recommendations_surfaces import NOW, rec
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam


def short_plan(coin="AVAX", *, stop="11.5", target="10.5", entry="11.18"):
    r = rec(coin, side="short", stop=stop, target={"price": target, "kind": "2 R"},
            entry={"reference_price": entry, "worst_entry": "11.10", "how": "the signal close"})
    return recs.as_fiche(r, now_ms=NOW)


def short_position(coin="AVAX", *, entry="3.4431"):
    f = short_plan(coin)
    f["execution"] = dict(f["execution"], state="declared",
                          declared={"entry_price": entry, "size": "389", "at": "2026-10-09T12:05:00.000Z"})
    f["approval"] = {"intention_id": "x", "number": 9}
    return f


def screener(fiches, capture, *, now_ms, marks=None, held=()):
    return ui.screener_body(fiches, scan=SCAN, capture=capture, testnet_marks=marks or {}, now_ms=now_ms,
                            held=set(held))


# -- 1. Markets lists only the plans tradable now ---------------------------------------------------------

def test_markets_lists_no_position_any_more():
    body = screener([AAVE], capture_of(AAVE=("182.3", 1e7)), now_ms=SUN_0601, marks={"AAVE": D("182.5")})
    assert rows(body) == [] and 'data-kind="position"' not in body
    assert "No trade candidate." in body


@pytest.mark.parametrize("price, listed", [("177.91", False), ("177.5", False), ("177.92", True)])
def test_a_long_plan_whose_stop_is_crossed_is_not_listed(price, listed):
    body = screener([before_the_trade()], capture_of(AAVE=(price, 1e7)), now_ms=SUN_0601, marks={"AAVE": D(1)})
    assert (rows(body) == ["AAVE"]) is listed


@pytest.mark.parametrize("price, listed", [("11.5", False), ("11.9", False), ("11.49", True)])
def test_a_short_plan_whose_stop_is_crossed_is_not_listed(price, listed):
    body = screener([short_plan()], capture_of(AVAX=(price, 1e7)), now_ms=NOW, marks={"AVAX": D(1)})
    assert (rows(body) == ["AVAX"]) is listed


def test_a_plan_on_a_market_in_position_is_not_listed_whatever_the_strategy():
    """A Momentum position on AAVE hides a short recommendation on AAVE; the account's own position hides a plan."""
    held_rec = short_position("AAVE")
    plan_aave = before_the_trade()
    body = screener([held_rec, plan_aave], capture_of(AAVE=("182.3", 1e7)), now_ms=SUN_0601, marks={"AAVE": D(1)})
    assert rows(body) == []
    sol = a_plan("SOL", stop="118", target="140", price="120")
    body = screener([sol], capture_of(SOL=("120", 1e8)), now_ms=SUN_0601, marks={"SOL": D(1)}, held={"SOL"})
    assert rows(body) == []


def test_the_journal_names_a_plan_ended_by_its_stop_stop_crossed():
    f = before_the_trade()
    f["status"] = "closed"
    f["entry_window"] = dict(f["entry_window"], state="invalidated", triggered_price=None,
                             closed_at="2026-10-04T08:00:00.000Z")
    body = trades.journal_body([f], summary={}, closes={})
    assert "Stop crossed · " in body and "Plan ended · " not in body


# -- 2. Positions shows every open position ------------------------------------------------------------------

def test_positions_lists_a_short_with_the_gain_of_a_short():
    body = trades.positions_body([short_position()], marks={"AVAX": D("3.40")}, capture=None)
    assert rows(body) == ["AVAX"] and 'data-side="short"' in body
    #: (3.40 / 3.4431 − 1) = −1.25 %: a gain for a short
    assert '<div class="fig pos" data-fig>+1.25 %</div>' in body


def test_positions_lists_a_long_as_before():
    body = trades.positions_body([AAVE], marks={"AAVE": D("182.565")}, capture=None)
    assert 'data-side="long"' in body and '<div class="fig pos" data-fig>+0.55 %</div>' in body


def test_the_browser_inverts_a_short_s_change_and_computes_its_rr():
    js = ui.LIVE_JS
    assert 'r.dataset.side==="short"' in js
    assert "(p-t)/(s-p)" in js and "(t-p)/(p-s)" in js


def test_positions_lists_a_recommendation_s_position_on_the_page_rendered_every_minute(tmp_path, sdk_types):
    """THE BUG (2026-10-13): `trades.pages` rewrote positions.html with the Momentum plans alone — every
    position since 2026-10-10 is a recommendation's, none showed."""
    from tests.test_parcours_common import Path_
    s = Path_(tmp_path)
    r = s.recs["other"]
    s.propose()
    d = s.desk()
    d.press(r["id"], "approve")
    d.press(r["id"], "confirm", quote_at=d.state(r["id"])["quote"]["id"])
    s.tn.cycle(dt=2)
    s.tn.cycle(dt=11)
    assert any(e["kind"] == "filled" for e in recs.events_of(s.tn.sc.root, r["id"]))
    files = s.site()
    assert re.findall(r'data-coin="([^"]+)" data-kind="position"', files["positions.html"]) == ["COINB"]
    #: and Markets does not list it
    assert 'data-coin="COINB"' not in files["index.html"]


# -- 3. Long and short at a glance ---------------------------------------------------------------------------

def test_every_row_has_its_side_pill():
    body = screener([before_the_trade(), short_plan()],
                    capture_of(AAVE=("182.23", 1e7), AVAX=("11.18", 1e7)), now_ms=SUN_0601,
                    marks={"AAVE": D(1), "AVAX": D(1)})
    assert '<span class="pill side">Long</span>' in body and '<span class="pill side short">Short</span>' in body
    assert body.count('data-side="long"') == 1 and body.count('data-side="short"') == 1


def test_the_trade_block_names_the_side_in_its_colour_and_no_leverage_before_approve():
    from openinterests.research.momentum_breakout import telegram as tg
    f = short_plan()
    n = tg.numbers(f, price=None)
    block = market.plan_block(f, n=n, grey=False)
    assert '<span class="tag short">Short</span>' in block and "×" not in block
    block = market.plan_block(before_the_trade(), n=tg.numbers(before_the_trade(), price=None), grey=False)
    assert '<span class="tag">Long</span>' in block


def test_a_short_tag_is_red():
    assert ".held .tag.short{" in market.CSS and "#FB7185" in market.CSS.split(".held .tag.short{")[1][:80]


# -- 4. The RR, both sides, neutral ----------------------------------------------------------------------------

@pytest.mark.parametrize("price, rr", [("11.18", D("2.1")), ("11.0", D("1.0")), ("11.5", None), ("12", None)])
def test_the_rr_of_a_short(price, rr):
    assert ui.rr_now(short_plan(), price) == rr


def test_the_rr_is_coloured_and_a_grey_row_stays_grey():
    #: coloured again (Vincent, 2026-10-14: « le RR doit être coloré »)
    body = screener([before_the_trade()], capture_of(AAVE=("182.23", 1e7)), now_ms=SUN_0601, marks={"AAVE": D(1)})
    assert '<div class="fig pos" data-fig>RR 5.9</div>' in body
    grey = a_plan("CRV", stop="0.36639", target="0.40706", price="0.37994")
    body = screener([grey], capture_of(CRV=("0.38157", 1e6)), now_ms=SUN_0601, marks={})
    assert '<div class="fig mut" data-fig>RR 1.7</div>' in body


# -- 5. The leverage only when true ------------------------------------------------------------------------------

def test_the_quote_carries_the_isolated_leverage_of_the_margin_rule(tmp_path):
    from tests.test_momentum_profile import _plan, _set
    _set(tmp_path, "400", ("usd", "5"))
    plan = dict(_plan(tmp_path), entry_window={"max_price": "101"})
    #: 0.76 at 100.2 = $76.15, stop 95: 10× puts the liquidation at 94.93, under the stop — 10× ($7.62 of margin)
    q, why = quotes.quote(plan, book="100", sz_decimals=2, limit_px="101", free="50", max_leverage=10)
    assert why == "" and (q["qty"], q["leverage"], q["margin"]) == ("0.76", 10, "isolated")
    assert quotes.sendable(q, plan, book="100", sz_decimals=2, free="50", max_leverage=10) == ""
    #: more free margin never changes it; a contract allowing 5× does
    assert quotes.sendable(q, plan, book="100", sz_decimals=2, free="5000", max_leverage=10) == ""
    assert quotes.sendable(q, plan, book="100", sz_decimals=2, free="50", max_leverage=5) == \
        "the leverage is now 5× isolated, not 10×"
    assert quotes.sendable(q, plan, book="100", sz_decimals=2, free="7", max_leverage=10) == (
        "the free margin $7.00 does not cover the $76.15 position even at 10× isolated, 2 % kept")
    #: none fits: no quote
    q, why = quotes.quote(plan, book="100", sz_decimals=2, limit_px="101", free="5", max_leverage=10)
    assert q is None and why == ("the free margin $5.00 does not cover the $76.15 position even at 10× "
                                 "isolated, 2 % kept")


def test_a_short_s_quote_steps_its_leverage_down_until_the_liquidation_is_above_its_stop(tmp_path):
    from tests.test_momentum_profile import _plan, _set
    _set(tmp_path, "400", ("usd", "5"))
    plan = dict(_plan(tmp_path, short=True, stop="105"), entry_window={"max_price": "99"})
    #: sold at 99.8 (0.2 % under the bid 100): 10× puts the liquidation at 104.55, 9× at 105.61 — above 105
    q, why = quotes.quote(plan, book="100", sz_decimals=2, limit_px="99", free="50", max_leverage=10)
    assert why == "" and (q["side"], q["leverage"]) == ("short", 9)


def _quote_lines(tn, event):
    return [l for l in map(json.loads, (tn.sc.approval / quotes.FILE).read_text().splitlines()) if l["event"] == event]


def test_confirm_with_another_leverage_shows_a_new_quote(tmp_path, sdk_types):
    from tests.momentum_v3_example import PID
    from tests.test_momentum_testnet_trader import TN
    tn = TN(tmp_path)
    tn.notify()
    assert tn.sc.press("a", PID)["verdict"] == "confirmation_demandee"
    [shown] = _quote_lines(tn, "shown")
    assert (shown["leverage"], shown["margin"]) == (7, "isolated")
    tn.book.max_leverage["COINA"] = 5                  # the contract now allows 5×: its liquidation 3.07280
    out = tn.sc.press("c", PID)
    assert out["condition"] == "cotation" and _quote_lines(tn, "confirmed") == []
    assert [q["leverage"] for q in _quote_lines(tn, "shown")] == [7, 5]
    assert "5× isolated" in tn.sc.double.envoyes[tn.sc.card(PID)]["text"]


def test_the_trader_refuses_a_quote_whose_leverage_no_longer_holds(tmp_path, sdk_types):
    from tests.test_momentum_testnet_trader import TN
    tn = TN(tmp_path)
    tn.notify()
    tn.confirm()
    tn.book.max_leverage["COINA"] = 5
    tn.cycle(dt=2)
    assert tn.orders() == [] and not [c for c in tn.book.calls if c["verb"] == "update_leverage"]
    assert tn.log("no_trade")[-1]["why"] == "the leverage is now 5× isolated, not 7× — confirm again"


def test_the_order_is_sent_at_the_quote_s_leverage_in_isolated(tmp_path, sdk_types):
    from tests.test_momentum_testnet_trader import opened
    tn = opened(tmp_path)
    [q] = _quote_lines(tn, "confirmed")
    assert [(c["leverage"], c["cross"]) for c in tn.book.calls if c["verb"] == "update_leverage"] == \
        [(q["leverage"], False)]
    assert tn.held() == 361


def test_the_telegram_confirmation_names_the_side_and_the_quote_s_leverage(tmp_path, sdk_types):
    from tests.momentum_v3_example import PID
    from tests.test_momentum_testnet_trader import TN
    tn = TN(tmp_path)
    tn.notify()
    tn.sc.open(PID)
    card = tn.sc.double.envoyes[tn.sc.card(PID)]["text"]
    assert "COINA · 🟢 Long</b>" in card and "LONG" not in card
    tn.sc.press("a", PID)
    text = tn.sc.double.envoyes[tn.sc.card(PID)]["text"]
    assert "🟢 Long · 7× isolated" in text.splitlines()


def test_the_short_confirmation_names_the_side_and_the_quote_s_leverage(tmp_path, sdk_types):
    from openinterests.research.machine.l4 import registry
    from tests.test_recommendations_trader import ShortTN
    s = ShortTN(tmp_path)
    s.tap("o", s.proposal()["message_id"])
    card = registry.read(s.tn.sc.approval / "cartes.jsonl")["lines"][-1]["message_id"]
    assert "COINA · 🔴 Short</b>" in s.tn.sc.double.envoyes[card]["text"]
    s.tap("a", card)
    text = s.tn.sc.double.envoyes[card]["text"]
    assert "🔴 Short · 7× isolated" in text.splitlines()


def test_the_page_s_block_names_the_leverage_from_the_quote_shown_at_approve(tmp_path, sdk_types):
    from tests.test_parcours_common import Path_
    s = Path_(tmp_path)
    r = s.recs["other"]
    s.propose()
    d = s.desk()
    before = d.state(r["id"])
    assert before["panel"] == "to_decide" and before["side"] == "Long"
    d.press(r["id"], "approve")
    at_confirm = d.state(r["id"])
    assert at_confirm["panel"] == "confirming" and at_confirm["side"] == "Long · 7× isolated"
    assert "s.side" in __import__("openinterests.research.momentum_breakout.web", fromlist=["DECIDE_JS"]).DECIDE_JS
