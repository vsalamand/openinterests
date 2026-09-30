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

from openinterests.research.momentum_breakout import record as rec
from openinterests.research.momentum_breakout import telegram as tg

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
                      "risk_taken_usd": "83.00", "risk_taken_pct": "0.83"}
    base = {"state": result_state,
            "exit": {"reason": "trailing stop", "at": "2026-10-08T04:00:00.000Z",
                     "price": "4.020"},
            "gross_r": None, "fees_usd": None, "funding_usd": None, "net_usd": None,
            "final_r_net": None, "missing": [], "incomplete_from": None,
            "incomplete_reason": None}
    base.update(result)
    f["trade_result"] = base
    return f


# The list: every instrument that passed the filters; the plans by setup quality.

def row(coin, score, number=None, state=None, reason=None, nonce=None, rank=None, of=None,
        facts=()):
    return {"coin": coin, "score": score, "number": number, "state": state,
            "reason": reason, "nonce": nonce, "rank": rank, "of": of, "facts": list(facts),
            "expires_ms": rec.ms(EXAMPLE["signal_expires_at"])}


ROWS = [row("COINA", "54.1", 21, "to decide", nonce="n1", rank=1, of=2,
            facts=["volume 2.9×"]),
        row("COINB", "49.0", 22, "to decide", nonce="n2", rank=2, of=2,
            facts=["trend ADX 38"]),
        row("COINC", "41.0", reason="stop beyond 10 %"),
        row("COIND", "30.2", reason=tg.BEYOND)]

LIST = """<b>Momentum Breakout</b>
Asia open · 02:00 Paris

2 plans · 2 to decide · ⏰ by <b>Sun 4 Oct, 02:00</b>

<b>Plans, ranked by setup quality</b>

<b>1 · COINA</b> · 54/100
volume 2.9× · to decide

<b>2 · COINB</b> · 49/100
trend ADX 38 · to decide

<b>No plan</b>
COINC · stop &gt; 10 %
COIND · beyond the top 6"""


def test_the_list_is_for_choosing_what_to_open():
    assert tg.scan_list(scan(), ROWS) == LIST


def test_the_list_never_says_best_nor_shows_points():
    text = tg.scan_list(scan(), ROWS)
    assert "best" not in text.lower() and "pts" not in text and "expected R" not in text


def test_plans_with_different_deadlines_each_say_their_own():
    rows = [ROWS[0], dict(ROWS[1], expires_ms=ROWS[1]["expires_ms"] - 600_000)]
    text = tg.scan_list(scan(), rows)
    assert "2 plans · 2 to decide\n" in text and "⏰" not in text
    assert "volume 2.9× · to decide by Sun 4 Oct, 02:00" in text
    assert "trend ADX 38 · to decide by Sun 4 Oct, 01:50" in text


def test_the_list_has_one_open_button_per_plan_to_decide_in_rank_order():
    assert tg.list_keyboard(list(reversed(ROWS))) == {"inline_keyboard": [[
        {"text": "Open COINA", "callback_data": "o:n1"},
        {"text": "Open COINB", "callback_data": "o:n2"}]]}


def test_a_decided_plan_says_so_and_loses_its_button():
    rows = [dict(ROWS[0], state="approved"), dict(ROWS[1], state="expired")]
    text = tg.scan_list(scan(), rows)
    assert "volume 2.9× · approved\n" in text and "no order" not in text
    assert "trend ADX 38 · expired" in text
    assert "2 plans · all decided" in text
    assert tg.list_keyboard(rows) is None


def test_the_deadline_is_an_hour_alone_on_the_day_it_is_read():
    # 2026-10-02 00:15 UTC = 02:15 Paris, read on the same Paris day
    assert tg._deadline(1_790_900_100_000, 1_790_899_231_000) == "02:15"
    assert tg._deadline(1_790_900_100_000, 1_790_899_231_000 - 86_400_000) == "Fri 2 Oct, 02:15"


def test_the_list_links_the_screener_page_of_its_scan():
    assert tg.scan_list(scan(), ROWS, url="http://h:8787/").endswith(
        '<a href="http://h:8787/scan-asia-2026-10-02.html">Screener ›</a>')


# The card: at what price, for what risk, what next — then the deadline.

EXPLAINED = {"rank": 1, "of": 2, "facts": ["volume 2.9×"]}

CARD = """<b>#21 COINA · LONG</b>
Rank 1/2 · 54/100 · volume 2.9×

Ref. entry 3.500 · Stop 3.180
Risk $75 · 0.75 % of $10,000
<i>before fees and gaps</i>

+2R 4.140: trailing stop starts, nothing sold

⏰ Decide by <b>Sun 4 Oct, 02:00</b> · <a href="http://h:8787/strategy.html">Trailing rule ›</a>"""


def test_the_card_on_the_reviews_example():
    assert tg.card(fiche(), 21, EXPLAINED, "http://h:8787/strategy.html") == CARD


def test_the_card_shows_the_plans_own_risk_after_the_size_was_rounded():
    """Vincent, 2026-09-30: 0.75 % is a ceiling; the card says the plan's own
    risk, from its rounded size, against the reference capital."""
    text = tg.card(fiche(risk_ref_usd="3.52", risk_pct="0.70",
                         reference_capital_usd="500"), 21, EXPLAINED)
    assert "Risk $3.52 · 0.70 % of $500\n<i>before fees and gaps</i>" in text


def test_the_card_never_shows_the_size_the_rule_in_full_or_a_fixed_width_block():
    text = tg.card(fiche(), 21, EXPLAINED)
    assert "<pre>" not in text and EXAMPLE["size_ref"] not in text
    assert "EMA" not in text and "Trailing rule" not in text      # no address, no link


def test_decided_and_expired_cards_fold_to_one_line():
    v = tg.view_from_fiche(fiche())
    assert tg.decided_view(v, 21, approved=True, durable=True) == (
        "<b>#21 COINA · approved</b>\n"
        "No order sent. Once traded, declare it in the Journal.")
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
    return [tg.scan_list(scan(), ROWS), tg.card(fiche(), 21, EXPLAINED),
            tg.confirmation(fiche(), 21, until_ts=CONFIRM_BY), tg.plus_2r(f2, 21),
            tg.ended(closed("final", net_usd="125.40", final_r_net="1.51"), 21),
            tg.scan_reply(scan())]


def test_no_text_names_a_target_a_ratio_or_the_stop_distance():
    for text in all_texts():
        assert not FORBIDDEN.search(text), text
        assert EXAMPLE["stop_distance_pct"] not in text


def test_instrument_names_are_escaped():
    evil = fiche(instrument="<b>X</b>")
    for text in (tg.card(evil, 1), tg.scan_list(scan(), [row("<b>X</b>", "1", 1, "to decide",
                                                             rank=1, of=1)]),
                 tg.plus_2r(evil, 1),
                 tg.confirmation(evil, 1, until_ts=CONFIRM_BY)):
        assert "<b>X</b>" not in text and "&lt;b&gt;X&lt;/b&gt;" in text


def test_the_example_fiche_still_conforms():
    assert rec.validate(fiche()) == []



def test_the_risk_is_never_presented_as_a_maximum_net_loss():
    """Vincent, 2026-09-29: 0.75 % is the risk at the stop before fees,
    funding and gaps, not a maximum net loss."""
    assert "before fees and gaps" in tg.card(fiche(), 21, EXPLAINED)
    assert "before fees, funding and gaps" in tg.confirmation(fiche(), 21, until_ts=CONFIRM_BY)
