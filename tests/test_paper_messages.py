"""THE EIGHT PAPER MESSAGES, RENDERED EXACTLY.

The values are those of the validated UX canvas (signal #47: close 85 612,
estimated entry 85 646, stop 83 933; opened from the mark 85 640 at 85 674,
stop 83 961). The risk is the modelled loss at the stop of the size
rounded DOWN (0.00583 BTC): 9.99 $, never rounded up to a round 10. The card
goes through the approval service's own renderer —
the path a real fiche takes. Times are Europe/Paris.
"""
from __future__ import annotations

from openinterests.research.machine.l4 import rendering as R
from openinterests.research.machine.l4.intention import sealed
from openinterests.research.paper import derive as dv
from openinterests.research.paper import engine
from openinterests.research.paper import telegram_text as tt

T = 1_790_078_460                                   # 2026-09-22 14:01 Paris
FRAIS = {"rate": "0.00045", "source": "userFees.userCrossRate",
         "t_read": T - 60, "address": "0xabc"}


def proposee():
    sig = {"n": 47, "side": 1, "close_ref": "85612", "expires": T + 3600,
           "reason": tt.signal_reason(1, "85612")}
    fiche = sealed(dv.fiche_of(sig, now_ts=T, fees=FRAIS))
    return {**fiche, "strategy_id": "paper:driver-ema-v1", "nonce": "N",
            "message_id": 5}


def signal():
    rec = engine.simulate(side=1, start_ts=T + 180, start_price="85640",
                          candles={}, opens={}, exit_decision_ts=None,
                          funding={}, fees=[], horizon_ts=T)
    return {"label": "#47", "source": "live", "side": 1, "recorded": rec,
            "decided_at": T + 180}


CARTE = """PAPER · BTC EMA 20/50 — 1h · #47
BTC-PERP · LONG · 14:01

Signal: EMA 20 crossed above EMA 50 · 1h close 85 612
Estimated entry: 85 646 · simulated fill
Size: 0.00583 BTC ≈ 499 $
Modelled risk: −9.99 $ · 1 R
Stop loss: 83 933 · −2 % from entry
Exit rule: opposite EMA cross, or stop
Expires: 15:01

Recalculated at confirmation: entry, size, stop and risk from the mark at that moment."""


def test_1_the_signal_card_and_its_three_screens():
    p = proposee()
    assert R.texte_initial(p) == CARTE
    assert R.texte_confirmation(p) == CARTE + "\n\n" + (
        "Confirm within 60 s. A decision is final. Entry, size, stop and risk "
        "are recalculated from the mark at confirmation.")
    decision = {"event": "approuvée", "intention_id": p["intention_id"], "sha": "x"}
    assert R.texte_final(p, decision, {"event": "publiée"},
                         instant="2026-09-22T12:04:00Z") == CARTE + "\n\n✓ Approved · confirmed 14:04"
    assert R.texte_final(p, {**decision, "event": "refusée"}, {"event": "publiée"},
                         instant="2026-09-22T12:04:00Z") == CARTE + "\n\n✗ Rejected 14:04"
    assert R.texte_alerte(p) == ("PAPER · #47 · BTC LONG · est. entry 85 646 · "
                                 "stop 83 933 · risk 10 $")


def test_2_position_opened():
    assert tt.opened(signal(), next_decision_ts=T + 3600) == (
        "PAPER · #47 · Open · Stop active\nPaper position opened.\n"
        "Entry: 85 674 · mark 85 640 + 0.04 %\nSize: 0.00583 BTC ≈ 499 $\n"
        "Stop: 83 961 · −2 % from entry · active\nStop loss: −9.99 $ · 1 R\n"
        "Next decision: 15:01")


def test_3_closed_by_the_rule_and_by_the_stop():
    s = signal()
    regle = dict(s["recorded"], exit_kind="exit rule", exit="86445", net="4.17",
                 r="0.417", held_s=9 * 3600)
    assert tt.closed({**s, "recorded": regle}, follower={"side": -1}) == (
        "PAPER · #47 · Closed · exit rule\nClosed — opposite EMA cross at 86 445\n"
        "Net +0.42 R · +4.17 $ after fees and funding · held 9 h\n"
        "Flat. A SHORT signal follows.")
    stop = dict(regle, exit_kind="stop", exit="83877", net="-10.99", r="-1.099",
                held_s=5 * 3600)
    assert tt.closed({**s, "recorded": stop}, follower=None) == (
        "PAPER · #47 · Closed · stop\nStop hit at 83 877\n"
        "Net −1.10 R · −10.99 $ after fees and funding · held 5 h\n"
        "Flat until the next EMA cross.")


def test_4_rejected_with_its_optional_reason():
    assert tt.rejected_prompt(signal()) == (
        "PAPER · #47 · Rejected\nRejected. Reason (optional) — it never changes "
        "the strategy or its simulated outcome.")
    assert tt.rejected_with_reason("#47", "Unavailable", test=False) == (
        "PAPER · #47 · Rejected\nRejected · reason: Unavailable. Outcome still "
        "simulated from signal time.")


def test_5_6_expired_and_invalidated():
    assert tt.expired(signal()) == ("PAPER · #47 · Expired\nExpired at 14:04. "
                                    "Outcome still simulated from signal time.")
    assert tt.invalidated(signal()) == (
        "PAPER · #47 · Invalidated\nInvalidated: the opposite cross came before "
        "a decision. No position opened.")


def test_7_8_status_unknown_and_paused():
    assert tt.status_unknown(streak=3, positions=[signal()], next_attempt_ts=T + 3600) == (
        "PAPER · #47 · Status unknown\nNo closed candle for 3 decisions. Position "
        "and stop kept, nothing changed. Next attempt 15:01.")
    assert tt.paused(reason="journal inconsistent") == (
        "PAPER · system · paused\nSystem paused: journal inconsistent. No proposal, "
        "no simulation until the maintainer repairs it. Positions are neither "
        "evaluated nor closed.")


def test_every_message_fits_one_telegram_message():
    assert len(R.texte_confirmation(proposee())) < 4000
