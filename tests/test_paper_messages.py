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

import pytest

from openinterests.research.machine.execution import ExecutionRefusal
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


CARTE = """▲ <b>LONG BTC-PERP</b>
PAPER · #47 · 0.00583 BTC ≈ 499 $
<pre>Entry  85 646
Stop   83 933   −9.99 $  1 R
Target 89 072  +19.97 $  2 R</pre>
<b>1:2</b> risk/reward · decide before <b>15:01</b>
<blockquote expandable>Why now: EMA 20 crossed above EMA 50 · 1h close 85 612
Exit: the take profit, the paper stop, or an opposite EMA cross
Entry, stop, target and size are recalculated from the mark when you confirm.
Planned, before costs — fees, funding and slippage are counted in the result.
Strategy: BTC EMA 20/50 — 1h · paper simulation, no order, no capital</blockquote>"""

CONFIRMATION = """▲ <b>Confirm LONG BTC-PERP</b>
PAPER · #47 · risk <b>−9.99 $</b> · target +19.97 $ · 1:2

Nothing is decided yet — the first press wrote nothing.
Press <b>Confirm before 14:02:33</b>, or the card comes back."""

APPROUVE = """✓ <b>Approved 14:04:00</b> · PAPER · #47
▲ LONG BTC-PERP

Opening at the next run — the Open message carries the final entry, paper stop and take profit.
<blockquote expandable>Estimated at signal time: entry 85 646 · paper stop 83 933 · target 89 072</blockquote>"""

REFUSE = """✗ <b>Rejected 14:04:00</b> · PAPER · #47
▲ LONG BTC-PERP

No position opened. The outcome is still simulated from signal time.
<blockquote expandable>Estimated at signal time: entry 85 646 · paper stop 83 933 · target 89 072</blockquote>"""

NON_DURABLE = """⚠ <b>Decision recorded</b> · PAPER · #47
▲ LONG BTC-PERP

Not established as durable yet. Nothing is open.
<blockquote expandable>Estimated at signal time: entry 85 646 · paper stop 83 933 · target 89 072</blockquote>"""

OUVERT = """● <b>Open LONG BTC-PERP</b> · PAPER · #47
<pre>Entry  85 674
Stop   83 961   −9.99 $  1 R
Target 89 101  +19.98 $  2 R</pre>
1:2 risk/reward · 0.00583 BTC ≈ 499 $
Simulated fill from the mark 85 640 +0.04 % · next decision <b>15:01</b>
<blockquote expandable>−2 % from entry for the paper stop · +4 % from entry for the take profit
Planned, before costs — fees, funding and slippage are counted in the result.
Nothing rests on the exchange: this is a simulation.</blockquote>"""

GAGNE = """✓ <b>Won +1.96 R · take profit</b> · PAPER · #47
<pre>Exit     89 101  take profit
Net    +19.55 $  after costs
Held       14 h</pre>
Planned +19.98 $ at the target, before costs. Flat until the next EMA cross."""

PERDU = """✗ <b>Lost −1.10 R · paper stop</b> · PAPER · #47
<pre>Exit     83 877  paper stop
Net    −10.99 $  after costs
Held        5 h</pre>
Flat. A SHORT signal follows."""

REGLE = """✓ <b>Won +0.42 R · opposite EMA cross</b> · PAPER · #47
<pre>Exit    86 445  opposite EMA cross
Net    +4.17 $  after costs
Held       9 h</pre>
Flat. A SHORT signal follows."""


def test_1_the_signal_card_and_its_three_screens():
    """La carte, la confirmation et l'écran décidé, au caractère près.

    LE DESIGN EST DU CONTRAT (Vincent, 2026-09-23) : hiérarchie en gras,
    chiffres alignés dans un bloc monospace, modèle replié derrière une
    citation dépliable. Un chiffre qui bouge de colonne se voit ici.
    """
    p = proposee()
    assert R.texte_initial(p) == CARTE
    assert R.texte_confirmation(p, confirmer_avant=T + 93) == CONFIRMATION
    decision = {"event": "approuvée", "intention_id": p["intention_id"], "sha": "x"}
    quand = "2026-09-22T12:04:00Z"
    assert R.texte_final(p, decision, {"event": "publiée"},
                         instant=quand) == APPROUVE
    assert R.texte_final(p, {**decision, "event": "refusée"},
                         {"event": "publiée"}, instant=quand) == REFUSE
    assert R.texte_final(p, decision, None, instant=quand) == NON_DURABLE


def test_2_position_opened_carries_the_whole_plan():
    assert tt.opened(signal(), next_decision_ts=T + 3600) == OUVERT


def test_3_closed_at_the_target_at_the_stop_and_on_a_cross():
    s = signal()
    rec = s["recorded"]
    cible = dict(rec, exit_kind="take profit", exit=rec["target"], net="19.55",
                 r="1.955", held_s=14 * 3600)
    assert tt.closed({**s, "recorded": cible}, follower=None) == GAGNE
    stop = dict(rec, exit_kind="stop", exit="83877", net="-10.99", r="-1.099",
                held_s=5 * 3600)
    assert tt.closed({**s, "recorded": stop, "result": "lost"},
                     follower={"side": -1}) == PERDU
    regle = dict(rec, exit_kind="exit rule", exit="86445", net="4.17",
                 r="0.417", held_s=9 * 3600)
    assert tt.closed({**s, "recorded": regle}, follower={"side": -1}) == REGLE


def test_3bis_a_close_never_claims_a_flat_book_while_another_is_open():
    """« Flat until the next EMA cross » alors qu'une autre position paper
    est ouverte dit le contraire de ce qui est vrai (Vincent, 2026-09-23)."""
    s = signal()
    rec = dict(s["recorded"], exit_kind="stop", exit="83877", net="-10.99",
               r="-1.099", held_s=5 * 3600)
    autre = {"label": "#48", "side": -1}
    assert tt.closed({**s, "recorded": rec, "result": "lost"}, follower=None,
                     others=[autre]).endswith("Still open: #48 SHORT.")
    assert tt.closed({**s, "recorded": rec, "result": "lost"},
                     follower={"side": -1}, others=[autre]).endswith(
        "Still open: #48 SHORT. A SHORT signal follows.")
    assert tt.closed({**s, "recorded": rec, "result": "lost"},
                     follower=None, others=[]).endswith(
        "Flat until the next EMA cross.")


def test_4_rejected_with_its_optional_reason():
    assert tt.rejected_prompt(signal()) == (
        "✗ <b>Rejected</b> · PAPER · #47\n"
        "Why? (optional) — it never changes the strategy or its simulated "
        "outcome.")
    assert tt.rejected_with_reason("#47", "Unavailable", test=False) == (
        "✗ <b>Rejected</b> · PAPER · #47\nReason: Unavailable.\n"
        "The outcome is still simulated from signal time.")


def test_5_6_expired_and_invalidated():
    assert tt.expired(signal()) == (
        "⌛ <b>Expired 14:04</b> · PAPER · #47\n"
        "No position opened. The outcome is still simulated from signal time.")
    assert tt.invalidated(signal()) == (
        "⊘ <b>Invalidated</b> · PAPER · #47\n"
        "The opposite cross came before a decision. No position opened.")


def test_7_8_status_unknown_and_paused():
    assert tt.status_unknown(streak=3, positions=[signal()],
                             next_attempt_ts=T + 3600) == (
        "⚠ <b>Status unknown</b> · PAPER · #47\n"
        "No closed candle for 3 decisions. Position and paper stop kept, "
        "nothing changed.\nNext attempt <b>15:01</b>.")
    assert tt.paused(reason="journal inconsistent") == (
        "⛔ <b>System paused</b> · PAPER · system\njournal inconsistent.\n"
        "No proposal and no simulation until the maintainer repairs it. "
        "Positions are neither evaluated nor closed.")


def test_a_value_that_looks_like_markup_is_escaped():
    """Un chevron non échappé fait refuser le message par l'API : il
    n'arrive pas. Toute valeur interpolée passe par `esc`."""
    p = {**proposee(), "reason": "TEST <b>injected</b> & co"}
    texte = tt.card(p)
    assert "TEST &lt;b&gt;injected&lt;/b&gt; &amp; co" in texte
    assert "<b>injected</b>" not in texte


def test_1bis_a_paper_fiche_has_no_blocking_alert():
    """Elle montrerait les prix du signal comme ceux de la position ouverte
    (Vincent, 2026-09-23) : le répondeur répond en texte court, avant
    l'écriture. Le canary, lui, garde la sienne."""
    with pytest.raises(ExecutionRefusal):
        R.texte_alerte(proposee())


def test_1ter_the_replies_to_a_press_fit_the_api_bound():
    """`answerCallbackQuery` borne son texte à 200 caractères."""
    limite = R.LIMITE_ALERTE
    assert len(tt.received_approve(T)) <= limite
    assert all(len(t) <= limite for t in (tt.RECEIVED, tt.WINDOW_CLOSED,
                                          tt.NOT_WRITTEN))
    assert "14:01:00" in tt.received_approve(T)


def test_a_version_without_a_target_says_nothing_about_one():
    """A `driver-ema-v1` fiche keeps its own card: no target, no ratio."""
    texte = R.texte_initial(proposee(1))
    assert "Take Profit" not in texte and "Risk/Reward" not in texte
    assert "Exit: opposite EMA cross, or stop" in texte
    assert "target" not in tt.decided(proposee(1), approved=True, durable=True)


def test_a_fiche_alone_says_so_and_its_card_stays_silent_about_exposure():
    """`exposure_after` porte l'exposition paper ouverte ; sans autre
    position, la fiche le dit et la carte n'en parle pas."""
    p = proposee()
    assert p["exposure_after"] == "none — no other paper position open"
    assert "Already open" not in R.texte_initial(p)
    autre = dv.fiche_of(
        {"n": 47, "side": 1, "close_ref": "85612", "expires": T + 3600,
         "reason": tt.signal_reason(1, "85612"), "driver": driver()},
        now_ts=T, fees=FRAIS,
        open_positions=[{"label": "#12", "side": -1, "risk": "9.98"}])
    assert autre["exposure_after"] == ("#12 SHORT · total risk at stop "
                                       "−19.97 $ with this signal")


def test_every_message_fits_one_telegram_message():
    assert len(R.texte_confirmation(proposee())) < 4000
