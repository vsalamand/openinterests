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


# The list: every instrument that passed the filters, by score, once.

def row(coin, score, number=None, state=None, reason=None, nonce=None):
    return {"coin": coin, "score": score, "number": number, "state": state,
            "reason": reason, "nonce": nonce, "expires_ms": rec.ms(EXAMPLE["signal_expires_at"])}


ROWS = [row("COINA", "54.1", 21, "to decide", nonce="n1"),
        row("COINB", "49.0", 22, "to decide", nonce="n2"),
        row("COINC", "41.0", reason="stop beyond 10 %"),
        row("COIND", "30.2", reason=tg.BEYOND)]

LIST = """<b>Momentum Breakout · Asia open · Fri 2 Oct, 09:00 Tokyo (02:00 Paris)</b>
4 instruments pass the filters · 2 plans to decide

<b>Plans proposed</b>
• #21 COINA · score 54.1
• #22 COINB · score 49.0

<b>Candidates, no plan</b>
• COINC · score 41.0 · stop beyond 10 %
• COIND · score 30.2 · beyond the 6 plans of a scan

Plans valid until Sun 4 Oct, 02:00 Paris."""


def test_the_list_of_a_scan_by_score():
    assert tg.scan_list(scan(), ROWS) == LIST


def test_the_list_has_one_button_per_plan_to_decide():
    assert tg.list_keyboard(ROWS) == {"inline_keyboard": [[
        {"text": "#21 COINA ›", "callback_data": "o:n1"},
        {"text": "#22 COINB ›", "callback_data": "o:n2"}]]}


def test_a_decided_plan_says_so_and_loses_its_button():
    rows = [row("COINA", "54.1", 21, "approved", nonce="n1"),
            row("COINB", "49.0", 22, "expired", nonce="n2")]
    text = tg.scan_list(scan(), rows)
    assert "• #21 COINA · score 54.1 · approved" in text
    assert "• #22 COINB · score 49.0 · expired" in text
    assert "no plan left to decide" in text and "valid until" not in text
    assert tg.list_keyboard(rows) is None


def test_the_list_links_the_screener_page_of_its_scan():
    assert tg.scan_list(scan(), ROWS, url="http://h:8787/").endswith(
        '<a href="http://h:8787/scan-asia-2026-10-02.html">Details in the Screener ›</a>')


# The card: a few lines, the plan of reference, never a target or a ratio.

CARD = """<b>TO APPROVE · #21</b>
COINA-PERP · LONG · score 54.1

Reference entry ≈ 3.500 · Stop 3.180
Risk at stop: 0.75 % of the $10,000 reference capital · 1R $75, before fees and gaps
+2R 4.140 starts the trailing stop
Trailing: from +2R, the stop is the higher of the 4h 10 EMA and the lowest low of the last three closed 4h candles; it is never lowered.
Why: close above its 20-day high on ≈2.3× average volume; beats BTC over 24 h and 7 days; Hyperliquid OI up since D−3.

⏰ Approve before <b>Sun 4 Oct, 02:00</b> Paris."""


def test_the_card_on_the_reviews_example():
    assert tg.card(fiche(), 21) == CARD


def test_the_card_shows_the_effective_risk_after_the_size_was_rounded():
    """Vincent, 2026-09-30: 0.75 % is a ceiling; the card says the plan's own
    risk, from its rounded size, against the reference capital."""
    text = tg.card(fiche(risk_ref_usd="3.7472", risk_pct="0.74",
                         reference_capital_usd="500"), 21)
    assert "Risk at stop: 0.74 % of the $500 reference capital · 1R $3.75" in text


def test_the_card_never_shows_the_size_nor_a_fixed_width_block():
    text = tg.card(fiche(), 21)
    assert "<pre>" not in text and EXAMPLE["size_ref"] not in text


def test_the_comparator_is_the_fiches():
    f = fiche()
    f["score"] = dict(f["score"], comparator="ETH")
    assert "beats ETH over 24 h" in tg.card(f, 21)


# The confirmation: the production screen's content, on this instrument.

def test_the_confirmation_shows_only_the_loss_at_stop():
    assert tg.confirmation(fiche(), 21, until_ts=CONFIRM_BY) == (
        "<b>TO CONFIRM · #21</b>\nCOINA-PERP · LONG\n\n• Loss at stop: −$75.00 (1 R), before fees, funding and gaps\n\n"
        "⏰ Confirm by <b>02:08:10</b>.\nNo decision is recorded for #21 yet.")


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
    return [tg.scan_list(scan(), ROWS), tg.card(fiche(), 21),
            tg.confirmation(fiche(), 21, until_ts=CONFIRM_BY), tg.plus_2r(f2, 21),
            tg.ended(closed("final", net_usd="125.40", final_r_net="1.51"), 21),
            tg.scan_reply(scan())]


def test_no_text_names_a_target_a_ratio_or_the_stop_distance():
    for text in all_texts():
        assert not FORBIDDEN.search(text), text
        assert EXAMPLE["stop_distance_pct"] not in text


def test_instrument_names_are_escaped():
    evil = fiche(instrument="<b>X</b>")
    for text in (tg.card(evil, 1), tg.scan_list(scan(), [row("<b>X</b>", "1", 1, "to decide")]),
                 tg.plus_2r(evil, 1),
                 tg.confirmation(evil, 1, until_ts=CONFIRM_BY)):
        assert "<b>X</b>" not in text and "&lt;b&gt;X&lt;/b&gt;" in text


def test_the_example_fiche_still_conforms():
    assert rec.validate(fiche()) == []



def test_the_risk_is_never_presented_as_a_maximum_net_loss():
    """Vincent, 2026-09-29: 0.75 % is the risk at the stop before fees,
    funding and gaps, not a maximum net loss."""
    assert "before fees and gaps" in tg.card(fiche(), 21)
    assert "before fees, funding and gaps" in tg.confirmation(fiche(), 21, until_ts=CONFIRM_BY)
