"""THE PAPER MESSAGES, RENDERED EXACTLY.

The values are those of the validated mobile canvas (signal #47: close
85 612, estimated entry 85 646, stop 83 933, take profit 89 072; opened from
the mark 85 640 at 85 674, stop 83 961, target 89 101). The risk is the
modelled loss at the stop of the size rounded DOWN (0.00583 BTC): 9.99 $,
never rounded up to a round 10; the potential profit is its 2 R counterpart,
planned before costs. The card goes through the approval service's own
renderer — the path a real fiche takes.
"""
from __future__ import annotations

from openinterests.research.machine.l4 import rendering as R
from openinterests.research.machine.l4.intention import sealed
from openinterests.research.paper import derive as dv
from openinterests.research.paper import engine
from openinterests.research.paper import telegram_text as tt
from openinterests.research.paper.model import driver

T = 1_790_078_460                                   # 2026-09-22 14:01 Paris
FRAIS = {"rate": "0.00045", "source": "userFees.userCrossRate",
         "t_read": T - 60, "address": "0xabc"}


def proposee(version=None):
    sig = {"n": 47, "side": 1, "close_ref": "85612", "expires": T + 3600,
           "reason": tt.signal_reason(1, "85612"),
           "driver": driver() if version is None else driver(version)}
    fiche = sealed(dv.fiche_of(sig, now_ts=T, fees=FRAIS))
    return {**fiche, "strategy_id": "paper:driver-ema-v1", "nonce": "N",
            "message_id": 5}


def signal(result="won"):
    rec = engine.simulate(side=1, start_ts=T + 180, start_price="85640",
                          candles={}, opens={}, exit_decision_ts=None,
                          funding={}, fees=[], horizon_ts=T,
                          target_r=driver()["target_r"])
    return {"label": "#47", "source": "live", "side": 1, "recorded": rec,
            "decided_at": T + 180, "result": result}


CARTE = """PAPER · BTC EMA 20/50 — 1h · #47
BTC-PERP · LONG · 14:01

Signal: EMA 20 crossed above EMA 50 · 1h close 85 612
Estimated entry: 85 646 · simulated fill
Stop Loss: 83 933 · −2 % from entry
Take Profit: 89 072 · +4 % from entry
Risk: −9.99 $ · 1 R
Potential profit: +19.97 $ · 2 R
Risk/Reward: 1:2
Size: 0.00583 BTC ≈ 499 $
Exit rule: take profit, stop, or an opposite EMA cross
Expires: 15:01

Planned, before costs — fees, funding and slippage are counted in the result.
Recalculated at confirmation: entry, Stop Loss, Take Profit, size and Risk/Reward, from the mark at that moment."""


def test_1_the_signal_card_and_its_three_screens():
    p = proposee()
    assert R.texte_initial(p) == CARTE
    assert R.texte_confirmation(p) == CARTE + "\n\n" + (
        "Confirm within 60 s. A decision is final. Entry, Stop Loss, Take "
        "Profit, size and Risk/Reward are recalculated from the mark at "
        "confirmation.")
    decision = {"event": "approuvée", "intention_id": p["intention_id"], "sha": "x"}
    assert R.texte_final(p, decision, {"event": "publiée"},
                         instant="2026-09-22T12:04:00Z") == CARTE + "\n\n✓ Approved · confirmed 14:04"
    assert R.texte_final(p, {**decision, "event": "refusée"}, {"event": "publiée"},
                         instant="2026-09-22T12:04:00Z") == CARTE + "\n\n✗ Rejected 14:04"
    assert R.texte_alerte(p) == ("PAPER · #47 · BTC LONG · est. entry 85 646 · "
                                 "stop 83 933 · target 89 072 · risk −9.99 $")


def test_2_position_opened_carries_the_whole_plan():
    assert tt.opened(signal(), next_decision_ts=T + 3600) == (
        "PAPER · #47 · Open\nPaper position opened.\n"
        "Entry: 85 674 · mark 85 640 + 0.04 %\n"
        "Stop Loss: 83 961 · −2 % from entry · −9.99 $ · 1 R\n"
        "Take Profit: 89 101 · +4 % from entry · +19.98 $ · 2 R\n"
        "Risk/Reward: 1:2\nSize: 0.00583 BTC ≈ 499 $\n"
        "Planned, before costs — fees, funding and slippage are counted in the result.\n"
        "Next decision: 15:01")


def test_3_closed_at_the_target_at_the_stop_and_on_a_cross():
    s = signal()
    rec = s["recorded"]
    cible = dict(rec, exit_kind="take profit", exit=rec["target"], net="19.55",
                 r="1.955", held_s=14 * 3600)
    assert tt.closed({**s, "recorded": cible}, follower=None) == (
        "PAPER · #47 · Won · take profit\nTake Profit reached at 89 101\n"
        "Net +1.96 R · +19.55 $ after fees and funding · held 14 h\n"
        "Planned +19.98 $ at the target, before costs. Flat until the next EMA cross.")
    stop = dict(rec, exit_kind="stop", exit="83877", net="-10.99", r="-1.099",
                held_s=5 * 3600)
    assert tt.closed({**s, "recorded": stop, "result": "lost"}, follower={"side": -1}) == (
        "PAPER · #47 · Lost · stop\nStop Loss hit at 83 877\n"
        "Net −1.10 R · −10.99 $ after fees and funding · held 5 h\n"
        "Flat. A SHORT signal follows.")
    regle = dict(rec, exit_kind="exit rule", exit="86445", net="4.17", r="0.417",
                 held_s=9 * 3600)
    assert tt.closed({**s, "recorded": regle}, follower={"side": -1}) == (
        "PAPER · #47 · Won · exit rule\nClosed on an opposite EMA cross at 86 445\n"
        "Net +0.42 R · +4.17 $ after fees and funding · held 9 h\n"
        "Flat. A SHORT signal follows.")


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


def test_a_version_without_a_target_says_nothing_about_one():
    """A `driver-ema-v1` fiche keeps its own card: no target, no ratio."""
    texte = R.texte_initial(proposee(1))
    assert "Take Profit" not in texte and "Risk/Reward" not in texte
    assert "Exit rule: opposite EMA cross, or stop" in texte
    assert "target" not in R.texte_alerte(proposee(1))


def test_every_message_fits_one_telegram_message():
    assert len(R.texte_confirmation(proposee())) < 4000
