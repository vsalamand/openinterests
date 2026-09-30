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


# The announcement: short, and nothing for an empty scan.

def test_one_new_plan_is_announced_in_one_line():
    assert tg.announcement(scan(), [fiche()]) == (
        f"<b>Momentum Breakout · {ASIA}</b>\n"
        "1 new plan: COINA (score 54.1). The card follows.")


def test_several_plans_are_listed_in_rank_order():
    second = fiche(plan_id="mbs-asia-2026-10-02-COINB", instrument="COINB", rank=2)
    second["score"] = dict(second["score"], total="49.0")
    text = tg.announcement(scan(), [second, fiche()])
    assert text.endswith("2 new plans: COINA (score 54.1), COINB (score 49.0). "
                         "The cards follow.")


def test_an_empty_scan_sends_nothing():
    assert tg.announcement(scan(), []) is None


# The card: the plan, no target, no ratio, never the stop distance.

CARD = """<b>TO APPROVE · #21</b>
COINA-PERP · LONG · Momentum Breakout

• Clean close above its 20-day high, volume ≈2.3× average
• Beats BTC over 24 h and 7 days; Hyperliquid OI up since D−3
<pre>Entry        ≈ 3.500
Stop           3.180
Risk at stop   0.75 % · 1R $75
               before fees and gaps
+2R            4.140  trailing starts
Size           234.37</pre>
Trailing from +2R: the higher of the 4h 10 EMA and the lowest low of the last three 4h candles; it never goes down.
<i>Valid until Sun 4 Oct, 02:00 Paris.</i>

⏰ Approve by <b>02:15</b>."""


def test_the_card_on_the_reviews_example():
    assert tg.card(fiche(), 21, approve_by_ts=APPROVE_BY) == CARD


def test_the_card_without_a_deadline_has_no_approve_line():
    assert "Approve by" not in tg.card(fiche(), 21)


def test_a_dollar_risk_with_cents_keeps_its_cents():
    assert "1R $74.70" in tg.card(fiche(risk_ref_usd="74.70"), 21)


def test_the_comparator_is_the_fiches():
    f = fiche()
    f["score"] = dict(f["score"], comparator="ETH")
    assert "Beats ETH over 24 h" in tg.card(f, 21)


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
    return [tg.announcement(scan(), [fiche()]), tg.card(fiche(), 21, approve_by_ts=APPROVE_BY),
            tg.confirmation(fiche(), 21, until_ts=CONFIRM_BY), tg.plus_2r(f2, 21),
            tg.ended(closed("final", net_usd="125.40", final_r_net="1.51"), 21),
            tg.scan_reply(scan())]


def test_no_text_names_a_target_a_ratio_or_the_stop_distance():
    for text in all_texts():
        assert not FORBIDDEN.search(text), text
        assert EXAMPLE["stop_distance_pct"] not in text


def test_instrument_names_are_escaped():
    evil = fiche(instrument="<b>X</b>")
    for text in (tg.card(evil, 1), tg.announcement(scan(), [evil]), tg.plus_2r(evil, 1),
                 tg.confirmation(evil, 1, until_ts=CONFIRM_BY)):
        assert "<b>X</b>" not in text and "&lt;b&gt;X&lt;/b&gt;" in text


def test_the_example_fiche_still_conforms():
    assert rec.validate(fiche()) == []



def test_the_risk_is_never_presented_as_a_maximum_net_loss():
    """Vincent, 2026-09-29: 0.75 % is the risk at the stop before fees,
    funding and gaps, not a maximum net loss."""
    assert "before fees and gaps" in tg.card(fiche(), 21)
    assert "before fees, funding and gaps" in tg.confirmation(fiche(), 21, until_ts=CONFIRM_BY)
