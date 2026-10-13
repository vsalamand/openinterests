"""The Telegram texts of Momentum Breakout Swing — mandate §7, UX review v4.

Written before the module. Pure bodies, not wired: the buttons and the
two-press flow stay the production ones. Every expected text is read off
the example fiche (`tests/fixtures/momentum/plan_example.json`, the
review's Coin A: entry 3.500, stop 3.180, 1 R $75 at 0.75 % of $10 000,
size 234.37, +2 R 4.140, valid until 2026-10-04 00:00 UTC = Sun 4 Oct
02:00 Paris) and a scan record shaped as `run.py` writes it.
"""
from __future__ import annotations

import copy
import json
import re
from pathlib import Path

import pytest
from decimal import Decimal

from openinterests.research.momentum_breakout import record as rec
from openinterests.research.momentum_breakout import telegram as tg
from tests.profile_scene import budgeted

EXAMPLE = json.loads((Path(__file__).parent / "fixtures" / "momentum" /
                      "plan_example.json").read_text())
ASIA = "Asia open · Fri 2 Oct, 09:00 Tokyo (02:00 Paris)"
LONDON = "London open · Fri 2 Oct, 08:00 London (09:00 Paris)"
#: 2026-10-02 00:15 UTC = 02:15 Paris; 00:08:10 UTC = 02:08:10 Paris.
APPROVE_BY = 1_790_900_100
CONFIRM_BY = 1_790_899_690
FORBIDDEN = re.compile(r"target|\bTP\d?\b|R:R|ratio|distance|take profit", re.I)


def fiche(**over):
    f = copy.deepcopy(EXAMPLE)
    f.update(over)
    return f


def scan(label=ASIA, candidates=(), plans_issued=0):
    return {"scan_id": "asia-2026-10-02", "session": "asia", "label": label,
            "decision_ms": 1_790_899_231_000, "universe": 178,
            "candidates": [{"coin": c} for c in candidates], "excluded": {},
            "counts": {}, "reads": {}, "plans_issued": plans_issued}


def closed(result_state="final", **result):
    f = fiche(status="closed")
    f["execution"] = {"state": "declared",
                      "suggested": f["execution"]["suggested"],
                      "declared": {"at": "2026-10-02T00:09:00.000Z", "entry_price": "3.512",
                                   "size": "250.00", "confirmed_at": "2026-10-02T00:31:00.000Z", "venue": "Hyperliquid Mainnet"},
                      "risk_taken_usd": "83.00", "risk_taken_pct": "0.83", "sales": []}
    base = {"state": result_state,
            "exit": {"reason": "trailing stop", "at": "2026-10-08T04:00:00.000Z",
                     "price": "4.020"},
            "gross_r": None, "fees_usd": None, "funding_usd": None, "net_usd": None,
            "final_r_net": None, "missing": [], "incomplete_from": None,
            "incomplete_reason": None, "target_sale": None}
    base.update(result)
    f["trade_result"] = base
    return f


# The list: the plans one can act on, to compare and open.

def row(coin, number=None, state=None, nonce=None,
        metrics="breakout vol 2.3× · vs BTC +21 pts/7d · ΔOI 24h +8 %"):
    return {"coin": coin, "number": number, "state": state, "nonce": nonce,
            "metrics": metrics, "reason": None,
            "expires_ms": rec.ms(EXAMPLE["signal_expires_at"])}


ROWS = [row("COINA", 21, "to decide", "n1", "breakout vol 2.8× · vs BTC +27 pts/7d · ΔOI 24h +8 %"),
        row("COINB", 22, "to decide", "n2", "breakout vol 2.1× · vs ETH +19 pts/7d · ΔOI 24h n/a"),
        row("COINC")]

LIST = """<b>Momentum Breakout · Asia open · 02:00 Paris</b>
⏰ Valid until <b>Sun 4 Oct, 02:00</b>

<b>COINA</b> · breakout vol 2.8× · vs BTC +27 pts/7d · ΔOI 24h +8 %
<b>COINB</b> · breakout vol 2.1× · vs ETH +19 pts/7d · ΔOI 24h n/a

<i>breakout vol: breakout candle vs 20-day average · pts/7d: 7-day outperformance · ΔOI: open interest vs 24 h ago</i>"""


def test_the_list_compares_the_plans_on_the_same_indicators():
    assert tg.scan_list(scan(), ROWS) == LIST


def test_the_list_shows_no_score_no_candidate_and_no_repeated_state():
    text = tg.scan_list(scan(), ROWS)
    assert "/100" not in text and "COINC" not in text and "to decide" not in text


def test_plans_with_different_deadlines_each_say_their_own():
    rows = [ROWS[0], dict(ROWS[1], expires_ms=ROWS[1]["expires_ms"] - 600_000)]
    text = tg.scan_list(scan(), rows)
    assert "⏰" not in text
    assert "ΔOI 24h +8 % · until Sun 4 Oct, 02:00" in text
    assert "ΔOI 24h n/a · until Sun 4 Oct, 01:50" in text


def test_the_list_has_one_open_button_per_plan_to_decide():
    assert tg.list_keyboard(ROWS) == {"inline_keyboard": [[
        {"text": "Open COINA", "callback_data": "o:n1"},
        {"text": "Open COINB", "callback_data": "o:n2"}]]}


def test_a_decided_plan_says_so_and_loses_its_button():
    rows = [dict(ROWS[0], state="approved"), ROWS[1]]
    text = tg.scan_list(scan(), rows)
    assert "⏰ Valid until" in text
    assert "<b>COINA</b> · breakout vol 2.8× · vs BTC +27 pts/7d · ΔOI 24h +8 % · approved" in text
    assert tg.list_keyboard(rows)["inline_keyboard"] == [[
        {"text": "Open COINB", "callback_data": "o:n2"}]]
    done = tg.scan_list(scan(), [dict(ROWS[0], state="approved"), dict(ROWS[1], state="expired")])
    assert "All decided" in done


def test_the_deadline_is_an_hour_alone_on_the_day_it_is_read():
    # 2026-10-02 00:15 UTC = 02:15 Paris, read on the same Paris day
    assert tg._deadline(1_790_900_100_000, 1_790_899_231_000) == "02:15"
    assert tg._deadline(1_790_900_100_000, 1_790_899_231_000 - 86_400_000) == "Fri 2 Oct, 02:15"


def test_the_list_links_the_screener_page_of_its_scan():
    assert tg.scan_list(scan(), ROWS, url="http://h:8787/").endswith(
        '<a href="http://h:8787/scan-asia-2026-10-02.html">Screener ›</a>')


# The card: entry, stop loss, target, risk — then the signal and the plan's page.

CARD = """<b>#21 COINA · LONG</b>
⏰ Valid until <b>Sun 4 Oct, 02:00</b>

Price <b>3.6205</b> at 02:01:40 · +3.44 % vs entry
Entry ≈ <b>3.500</b>
SL <b>3.180</b> (−9.14 %)
Risk −$75 · 0.75 % of allocated capital
+2R <b>4.140</b>: trailing stop starts, nothing sold · exit at the stop or after 14 days
<a href="http://h:8787/plan-mbs-asia-2026-10-02-COINA.html">Plan ›</a>

<b>Market</b>
Vol 24 h $41.2M · price 24 h +12 % · 7 d +31 %

<b>Breakout</b>
Close 3.52 &gt; 20-day high 3.41 · volume 2.3× · body 75 % · upper wick 15 %

<b>Trend</b>
Close &gt; EMA 50 (3.02) · RSI 66 · ADX 29 · beats BTC by +8.1 pts 24 h, +21.0 pts 7 d

<b>Perpetual</b>
OI 72 h +6 % (filter: rising) · funding 0.004 %/h"""


def test_the_card_on_the_reviews_example():
    assert tg.card(budgeted(fiche()), 21, "http://h:8787/plan-mbs-asia-2026-10-02-COINA.html",
                   price=(Decimal("3.6205"), 1_790_899_300_000)) == CARD


def test_without_a_fresh_price_the_card_says_so():
    assert "\nPrice unavailable\nEntry ≈" in tg.card(budgeted(fiche()), 21)


def test_the_card_names_no_target_and_states_what_plus_2r_does():
    """Vincent, 2026-09-30: the target is a separate chantier; the exit stays
    as decided — +2R starts the trailing stop and sells nothing."""
    text = tg.card(budgeted(fiche()), 21)
    assert "TP" not in text and "Target" not in text
    assert "+2R <b>4.140</b>: trailing stop starts, nothing sold" in text


def test_the_card_shows_the_plans_own_risk_after_the_size_was_rounded():
    text = tg.card(budgeted(fiche(risk_ref_usd="3.52", risk_pct="0.70", reference_capital_usd="500")), 21)
    assert "SL <b>3.180</b> (−9.14 %)\nRisk −$3.52 · 0.70 % of allocated capital" in text


def test_the_card_never_shows_the_size_a_score_or_a_fixed_width_block():
    text = tg.card(budgeted(fiche()), 21)
    assert "<pre>" not in text and EXAMPLE["size_ref"] not in text and "/100" not in text
    assert "Plan ›" not in text                         # no address, no link


def test_a_declared_execution_turns_the_card_into_its_position():
    f = closed()
    assert tg.position_view(f, 21, journal_url="http://h/fiche-p.html") == (
        "<b>#21 COINA · Position open</b> · Hyperliquid Mainnet\n\n"
        "Entry <b>3.512</b> · size <b>250.00</b>\n\n"
        '<a href="http://h/fiche-p.html">View position ›</a>')


def test_decided_and_expired_cards_fold_to_one_line():
    v = tg.view_from_fiche(fiche())
    assert tg.decided_view(v, 21, approved=True, durable=True) == (
        "<b>#21 COINA · approved</b>\n"
        "No order sent. Once traded, declare it in the Journal.")
    linked = dict(v, journal_url="http://h/fiche-p.html")
    assert tg.decided_view(linked, 21, approved=True, durable=True).endswith(
        'No order sent. <a href="http://h/fiche-p.html">Declare it once traded ›</a>')
    assert tg.decided_view(v, 21, approved=False, durable=True) == (
        "<b>#21 COINA · rejected</b> · no position")
    assert tg.expired_view(v, 21, at_ts=1_790_900_100) == (
        "<b>#21 COINA · expired 02:15</b> · no position")


# The confirmation: the production screen's content, on this instrument.

def test_the_confirmation_shows_only_the_loss_at_stop():
    assert tg.confirmation(fiche(), 21, until_ts=CONFIRM_BY) == (
        "<b>Confirm #21 COINA?</b>\nLoss at stop −$75.00 (1R), before fees, funding and gaps\n"
        "⏰ Confirm within 60 s, by <b>02:08:10</b>\nNo decision is recorded for #21 yet.")


# +2R reached, for a taken trade.

def test_plus_2r_says_the_trailing_level_and_that_raises_are_silent():
    f = fiche()
    f["trailing"] = dict(f["trailing"], active=True, level="3.980",
                         updated_at="2026-10-05T12:00:00.000Z")
    assert tg.plus_2r(f, 21) == (
        "<b>+2R REACHED · #21</b>\nCOINA-PERP · LONG\n\n"
        "Trailing stop active, now 3.980. It only moves up; "
        "you won't get a message each time it does.")


def test_plus_2r_before_the_first_trailing_level():
    assert "from the next 4h close" in tg.plus_2r(fiche(), 21)


# The end of a taken trade.

def test_a_final_result_is_in_dollars_and_r():
    f = closed("final", net_usd="125.40", final_r_net="1.51")
    assert tg.ended(f, 21) == (
        "<b>ENDED · Trailing stop · #21</b>\nCOINA-PERP · LONG · Momentum Breakout\n\n"
        "Result: +$125.40 (+1.51 R)\n"
        "Trailing stop at 4.020 · 06:00:00 · held 6 d")


def test_a_provisional_result_is_pending_as_in_production():
    assert "Result: pending — fee rate or funding not recorded yet" in \
        tg.ended(closed("provisional", missing=["funding 2026-10-08T03:00Z"]), 21)


def test_an_incomplete_result_says_why_and_no_r():
    text = tg.ended(closed("incomplete", incomplete_from="2026-10-06T10:00:00.000Z",
                           incomplete_reason="interruption, order of events unknown"), 21)
    assert "Result: incomplete — interruption, order of events unknown" in text
    assert " R)" not in text


def test_the_link_to_the_trade_page_when_the_dashboard_url_is_known():
    text = tg.ended(closed("final", net_usd="1", final_r_net="0.01"), 21,
                    url="https://example.test/")
    assert text.endswith('\n\n<a href="https://example.test/trade-21.html">View trade ›</a>')


@pytest.mark.parametrize("seconds,text", [(1800, "30 min"), (7200, "2 h"),
                                          (47 * 3600, "47 h"), (6 * 86400 + 5000, "6 d")])
def test_held_reads_in_minutes_hours_then_days(seconds, text):
    assert tg.held(seconds) == text


# /scan.

def test_scan_reply_for_an_empty_scan():
    assert tg.scan_reply(scan(LONDON)) == (
        f"Latest scan: {LONDON} · no candidate. Details on the dashboard.")


def test_scan_reply_with_candidates_and_plans():
    assert tg.scan_reply(scan(candidates=("A", "B", "C"), plans_issued=2)) == (
        f"Latest scan: {ASIA} · 3 candidates, 2 plans. Details on the dashboard.")


def test_scan_reply_before_any_scan():
    assert tg.scan_reply(None) == "No scan yet. The first runs at the next opening."


# Safety of every text.

def all_texts():
    f2 = fiche()
    f2["trailing"] = dict(f2["trailing"], active=True, level="3.980",
                          updated_at="2026-10-05T12:00:00.000Z")
    return [tg.scan_list(scan(), ROWS), tg.card(budgeted(fiche()), 21),
            tg.confirmation(fiche(), 21, until_ts=CONFIRM_BY), tg.plus_2r(f2, 21),
            tg.ended(closed("final", net_usd="125.40", final_r_net="1.51"), 21),
            tg.scan_reply(scan())]


def test_no_text_names_a_target_a_ratio_or_the_stop_distance():
    """No target in any text (Vincent, 2026-09-30); the SL's distance is
    shown, as trading platforms show it."""
    for text in all_texts():
        assert not FORBIDDEN.search(text), text


def test_instrument_names_are_escaped():
    evil = fiche(instrument="<b>X</b>")
    for text in (tg.card(evil, 1), tg.scan_list(scan(), [row("<b>X</b>", 1, "to decide")]),
                 tg.plus_2r(evil, 1),
                 tg.confirmation(evil, 1, until_ts=CONFIRM_BY)):
        assert "<b>X</b>" not in text and "&lt;b&gt;X&lt;/b&gt;" in text


def test_the_example_fiche_still_conforms():
    assert rec.validate(fiche()) == []



def test_the_risk_is_never_presented_as_a_maximum_net_loss():
    """Vincent, 2026-09-29: the loss at the stop is before fees, funding and
    gaps, not a maximum net loss. 2026-09-30: the card says « Loss » as
    trading platforms do, without the caveat; the confirmation — where the
    decision is taken — keeps it."""
    assert "Risk −$75 · 0.75 % of allocated capital" in tg.card(budgeted(fiche()), 21)
    assert "before fees, funding and gaps" in tg.confirmation(fiche(), 21, until_ts=CONFIRM_BY)
