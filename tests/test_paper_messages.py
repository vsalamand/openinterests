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


CARTE = """<b>PAPER #47</b>
BTC-PERP · LONG · EMA 20/50 (1h)

• Estimated entry: 85 646
• Paper stop: 83 933 · −$9.99 (1 R)
• Take profit: 89 072 · +$19.97 (2 R)
• Size: 0.00583 BTC (≈$499)
• Risk/reward: 1:2
Exit: target, paper stop, or opposite EMA cross

⏰ Approve by <b>15:01</b>.
Prices and size update at Confirm. Amounts are before costs."""

CONFIRMATION = """<b>Confirm · PAPER #47</b>
BTC-PERP · LONG

• Planned loss at stop: −$9.99 (1 R)
• Planned gain at target: +$19.97 (2 R)

⏰ Confirm by <b>14:02:33</b>.
Nothing is open for #47 yet. Prices and size are final at that press."""

APPROUVE = """✅ <b>Approved 14:04:00 · PAPER #47</b>
Opening at the next run. No position is open for #47 yet."""

REFUSE = """❌ <b>Rejected 14:04:00 · PAPER #47</b>
No position opened. The outcome is still simulated from signal time."""

NON_DURABLE = """⚠️ <b>Decision recorded 14:04:00 · PAPER #47</b>
Not established as durable yet. Nothing is open."""

OUVERT = """✅ <b>Position open · PAPER #47</b>
BTC-PERP · LONG

• Entry: 85 674
• Paper stop: 83 961 · planned −$9.99 (1 R)
• Take profit: 89 101 · planned +$19.98 (2 R)
• Size: 0.00583 BTC (≈$499)

Simulated position. No order rests on the exchange.
Next check: <b>15:01</b>."""

GAGNE = """✅ <b>Won +1.96 R · take profit · PAPER #47</b>
BTC-PERP · LONG

• Exit: 89 101 · take profit
• Net: +$19.55 (+1.96 R) after fees, funding and slippage
• Held: 14 h
• Planned at the target: +19.98 $ before costs

Flat until the next EMA cross."""

PERDU = """❌ <b>Lost −1.10 R · paper stop · PAPER #47</b>
BTC-PERP · LONG

• Exit: 83 877 · paper stop
• Net: −$10.99 (−1.10 R) after fees, funding and slippage
• Held: 5 h

Flat. A SHORT signal follows."""

REGLE = """✅ <b>Won +0.42 R · opposite EMA cross · PAPER #47</b>
BTC-PERP · LONG

• Exit: 86 445 · opposite EMA cross
• Net: +$4.17 (+0.42 R) after fees, funding and slippage
• Held: 9 h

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


def test_2bis_an_open_position_states_its_exposure_in_two_lines():
    """Une seule puce cassait après le signe moins sur iPhone et laissait
    le montant à la ligne (Vincent, 2026-09-23). « Planned » reste : c'est
    une perte modélisée, jamais un maximum garanti."""
    texte = tt.opened(signal(), next_decision_ts=T + 3600,
                      others=[{"label": "#48", "side": -1, "risk": "9.99"}])
    assert "• 2 positions open\n• Planned loss at stops: −$19.98" in texte
    assert "• 2 positions open" not in tt.opened(signal(),
                                                 next_decision_ts=T + 3600)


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
        "❌ <b>Rejected · PAPER #47</b>\n"
        "Why? (optional) — it never changes the strategy or its simulated "
        "outcome.")
    assert tt.rejected_with_reason("#47", "Unavailable", test=False) == (
        "❌ <b>Rejected · PAPER #47</b>\nReason: Unavailable.\n"
        "The outcome is still simulated from signal time.")


def test_5_6_expired_and_invalidated():
    assert tt.expired(signal()) == (
        "⌛ <b>Expired 14:04 · PAPER #47</b>\n"
        "No position opened. The outcome is still simulated from signal time.")
    assert tt.invalidated(signal()) == (
        "🚫 <b>Invalidated · PAPER #47</b>\n"
        "The opposite cross came before a decision. No position opened.")


def test_7_8_status_unknown_and_paused():
    assert tt.status_unknown(streak=3, positions=[signal()],
                             next_attempt_ts=T + 3600) == (
        "⚠️ <b>Status unknown · PAPER #47</b>\n"
        "No closed candle for 3 decisions. Position and paper stop kept, "
        "nothing changed.\nNext attempt <b>15:01</b>.")
    assert tt.paused(reason="journal inconsistent") == (
        "⛔ <b>System paused · PAPER</b>\njournal inconsistent.\n"
        "No proposal and no simulation until the maintainer repairs it. "
        "Positions are neither evaluated nor closed.")


def test_a_value_that_looks_like_markup_is_escaped():
    """Un chevron non échappé fait refuser le message par l'API : il
    n'arrive pas. Toute valeur interpolée passe par `esc`."""
    texte = tt.rejected_with_reason("#47", "Risk <b>x</b> & co", test=False)
    assert "Risk &lt;b&gt;x&lt;/b&gt; &amp; co" in texte
    assert "<b>x</b>" not in texte
    carte = tt.card({**proposee(1), "objective": "stop <i>only</i>"})
    assert "stop &lt;i&gt;only&lt;/i&gt;" in carte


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
    assert autre["exposure_after"] == (
        "1 BTC SHORT already open.\n"
        "Planned loss at stops after approval: ~$20.")


def test_every_message_fits_one_telegram_message():
    assert len(R.texte_confirmation(proposee())) < 4000
