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


CARTE = """<b>TO APPROVE · #47</b>
BTC-PERP · LONG · EMA 20/50 (1h)

• Current price: 85 612 (1h close)
• Entry: 85 646 (estimated)
• Stop: 83 933 · −$9.99 (1 R)
• Take profit: 89 072 · +$19.97 (2 R)
• Size: 0.00583 BTC (≈$499)
Exit: target · stop · opposite EMA cross

⏰ Approve by <b>15:01</b>."""

CONFIRMATION = """<b>TO CONFIRM · #47</b>
BTC-PERP · LONG

• Loss at stop: −$9.99 (1 R)
• Gain at target: +$19.97 (2 R)

⏰ Confirm by <b>14:02:33</b>.
Nothing is open for #47 yet."""

APPROUVE = """<b>APPROVED · #47 · 14:04:00</b>
BTC-PERP · LONG

Opening in about a minute."""

REFUSE = """<b>NOT TAKEN · #47 · 14:04:00</b>
BTC-PERP · LONG

Rejected. No position opened."""

NON_DURABLE = """<b>NOT RECORDED · #47 · 14:04:00</b>
Not established as durable yet. Nothing is open."""

OUVERT = """<b>OPEN · #47</b>
BTC-PERP · LONG

• Entry: 85 674
• Stop: 83 961 · −$9.99 (1 R)
• Take profit: 89 101 · +$19.98 (2 R)
• Size: 0.00583 BTC (≈$499)"""

GAGNE = """<b>CLOSED · won · #47</b>
BTC-PERP · LONG

• Result: +$19.55 (+1.96 R) final
• Exit: 89 101 · take profit · 15:01
• Held: 14 h

Flat until the next EMA cross."""

PERDU = """<b>CLOSED · lost · #47</b>
BTC-PERP · LONG

• Result: −$10.99 (−1.10 R) final
• Exit: 83 877 · stop · 14:31
• Held: 5 h

Flat. A SHORT signal follows."""

REGLE = """<b>CLOSED · won · #47</b>
BTC-PERP · LONG

• Result: +$4.17 (+0.42 R) final
• Exit: 86 445 · opposite EMA cross · 14:16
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
                 r="1.955", held_s=14 * 3600, exit_ts=T + 3600)
    assert tt.closed({**s, "recorded": cible}, follower=None) == GAGNE
    stop = dict(rec, exit_kind="stop", exit="83877", net="-10.99", r="-1.099",
                held_s=5 * 3600, exit_ts=T + 1800)
    assert tt.closed({**s, "recorded": stop, "result": "lost"},
                     follower={"side": -1}) == PERDU
    regle = dict(rec, exit_kind="exit rule", exit="86445", net="4.17",
                 r="0.417", held_s=9 * 3600, exit_ts=T + 900)
    assert tt.closed({**s, "recorded": regle}, follower={"side": -1}) == REGLE


def test_2bis_an_open_position_speaks_only_for_itself():
    """La carte de position ouverte portait le nombre de positions et la
    perte cumulée aux stops : inutiles là (Vincent, 2026-09-24). Et le
    lien est séparé du plan par une ligne vide."""
    texte = tt.opened(signal(), next_decision_ts=T + 3600,
                      others=[{"label": "#48", "side": -1, "risk": "9.99"}],
                      url="http://192.168.1.6:8787")
    assert "positions open" not in texte and "Loss at stops" not in texte
    plan, lien = texte.split("\n\n<a href=")
    assert plan.endswith("BTC (≈$499)")
    assert lien.endswith('>View position ›</a>')


def test_only_the_proposal_carries_the_exit_line():
    """La sortie fait partie du plan et ne se déduit pas des quatre chiffres
    (Vincent, 2026-09-24) — mais une seule fois, avant la décision."""
    carte = R.texte_initial(proposee())
    assert "Exit: target · stop · opposite EMA cross" in carte
    assert "Exit: stop · opposite EMA cross" in R.texte_initial(proposee(1))
    p = proposee()
    autres = [R.texte_confirmation(p),
              tt.opened(signal(), next_decision_ts=T + 3600),
              tt.expired(signal()),
              R.texte_final(p, {"event": "approuvée",
                                "intention_id": p["intention_id"], "sha": "x"},
                            {"event": "publiée"})]
    for texte in autres:
        assert "Exit:" not in texte


def test_the_state_is_the_first_thing_every_message_says():
    """L'état domine chaque écran (Vincent, 2026-09-24) : un mot, puis le
    signal, puis des faits — et aucune phrase qui explique l'écran."""
    p = proposee()
    ecrans = [R.texte_initial(p), R.texte_confirmation(p),
              tt.opened(signal(), next_decision_ts=T + 3600),
              tt.expired(signal())]
    for texte in ecrans:
        premiere = texte.split("\n")[0]
        assert premiere.startswith("<b>") and premiere.endswith("</b>")
        assert any(premiere.startswith(f"<b>{etat}") for etat in (
            tt.A_APPROUVER, tt.A_CONFIRMER, tt.OUVERT, tt.NON_PRIS)), premiere
        #: aucune phrase n'explique l'écran
        for interdit in ("simulated position", "No order rests", "planned",
                         "Next check"):
            assert interdit not in texte


def test_an_open_and_a_closed_message_link_to_that_trade():
    """Le lien mène à la fiche de CE trade, et dit qu'il répond sur le même
    réseau. Sans adresse configurée, aucun lien — jamais un lien mort."""
    s = signal()
    rec = dict(s["recorded"], exit_kind="stop", exit="83877", exit_ts=T + 60,
               net="-10.99", r="-1.099", held_s=3600)
    ouvert = tt.opened({**s, "n": 47}, next_decision_ts=T + 3600,
                       url="http://192.168.1.6:8787/")
    ferme = tt.closed({**s, "n": 47, "recorded": rec, "result": "lost"},
                      follower=None, url="http://192.168.1.6:8787")
    for texte in (ouvert, ferme):
        assert '<a href="http://192.168.1.6:8787/trade-47.html">' in texte
        assert "View position ›" in texte or "View trade ›" in texte
    assert "<a href" not in tt.opened({**s, "n": 47}, next_decision_ts=T + 3600)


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
        "<b>NOT TAKEN · #47</b>\nRejected. Why? (optional) — it never "
        "changes the strategy or its simulated outcome.")
    assert tt.rejected_with_reason("#47", "Unavailable", test=False) == (
        "<b>NOT TAKEN · #47</b>\nRejected · Unavailable.")


def test_5_6_expired_and_invalidated():
    assert tt.expired(signal()) == (
        "<b>NOT TAKEN · #47 · expired 14:04</b>\n"
        "No position opened.")
    assert tt.invalidated(signal()) == (
        "<b>NOT TAKEN · #47 · invalidated</b>\n"
        "The opposite cross came first. No position opened.")


def test_7_8_status_unknown_and_paused():
    assert tt.status_unknown(streak=3, positions=[signal()],
                             next_attempt_ts=T + 3600) == (
        "<b>NO PRICE DATA · #47</b>\n"
        "No closed candle for 3 decisions. Positions and stops kept, "
        "nothing closed.\nNext attempt <b>15:01</b>.")
    assert tt.paused(reason="journal inconsistent") == (
        "<b>PAUSED</b>\njournal inconsistent.\n"
        "No proposal and no simulation until the maintainer repairs it. "
        "Positions are neither evaluated nor closed.")


def test_a_value_that_looks_like_markup_is_escaped():
    """Un chevron non échappé fait refuser le message par l'API : il
    n'arrive pas. Toute valeur interpolée passe par `esc`."""
    texte = tt.rejected_with_reason("#47", "Risk <b>x</b> & co", test=False)
    assert "Risk &lt;b&gt;x&lt;/b&gt; &amp; co" in texte
    assert "<b>x</b>" not in texte
    alerte = tt.paused(reason="journal <b>broken</b>")
    assert "journal &lt;b&gt;broken&lt;/b&gt;" in alerte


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
    """A `driver-ema-v1` fiche keeps its own card: no target at all."""
    texte = R.texte_initial(proposee(1))
    assert "Take Profit" not in texte and "Risk/Reward" not in texte
    assert "Risk/reward" not in texte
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
        "All stops: −$19.97")


def test_every_message_fits_one_telegram_message():
    assert len(R.texte_confirmation(proposee())) < 4000


def test_no_card_carries_a_context_word_any_more():
    """« PREVIEW » a quitté le dashboard, puis les cartes (Vincent,
    2026-09-24) : la ligne marché ne porte que le marché et le sens."""
    p = proposee()
    for texte in (R.texte_initial(p), R.texte_confirmation(p),
                  tt.decided(p, approved=True, durable=True, at_ts=T),
                  tt.opened({**signal(), "n": 47}, next_decision_ts=T + 3600),
                  tt.expired(signal())):
        assert "PREVIEW" not in texte and "Preview" not in texte
    assert "BTC-PERP · LONG · EMA" in R.texte_initial(p)


def test_the_card_starts_from_the_price_it_was_built_on():
    """« Il manque le prix au moment de la carte » (Vincent, 2026-09-24).
    Il est relu dans `reason`, jamais ajouté à la liste blanche fermée de
    la fiche — et il est dit pour ce qu'il est, une clôture 1h."""
    p = proposee()
    assert tt.price_of(p) == "85 612"
    carte = R.texte_initial(p)
    assert "• Current price: 85 612 (1h close)" in carte
    assert carte.index("Current price") < carte.index("Entry")
    #: et ce qui se déduit des chiffres n'y est plus
    assert "Risk/reward" not in carte and "All stops" not in carte
    #: le risque cumulé reste là où la décision se confirme
    autre = dv.fiche_of(
        {"n": 47, "side": 1, "close_ref": "85612", "expires": T + 3600,
         "reason": tt.signal_reason(1, "85612"), "driver": driver()},
        now_ts=T, fees=FRAIS,
        open_positions=[{"label": "#12", "side": -1, "risk": "9.98"}])
    assert "All stops" in R.texte_confirmation(
        {**sealed(autre), "strategy_id": "s", "nonce": "N", "message_id": 5})


def test_no_message_borrows_the_vocabulary_of_an_execution():
    """LE PRODUIT EST MAINNET, CE PILOTE EST UN BANC D'ESSAI (Vincent,
    2026-09-24, §0 du contrat produit) : un ordre non envoyé n'est jamais
    dit « filled », et rien ici ne parle d'un ordre posé sur le marché.
    Les mots d'exécution reviendront avec le contrat mainnet, qui dira
    market ou limit et quels états réels sont montrés."""
    p = proposee()
    s = signal()
    rec = dict(s["recorded"], exit_kind="stop", exit="83877", exit_ts=T + 60,
               net="-10.99", r="-1.099", held_s=3600)
    ecrans = [R.texte_initial(p), R.texte_confirmation(p),
              tt.decided(p, approved=True, durable=True, at_ts=T),
              tt.decided(p, approved=False, durable=True, at_ts=T),
              tt.opened({**s, "n": 47}, next_decision_ts=T + 3600),
              tt.closed({**s, "n": 47, "recorded": rec, "result": "lost"},
                        follower=None),
              tt.expired(s), tt.invalidated(s),
              tt.paused(reason="journal inconsistent"),
              tt.status_unknown(streak=3, positions=[], next_attempt_ts=T)]
    for texte in ecrans:
        bas = texte.lower()
        for mot in ("filled", "fill ", "order sent", "resting", "on the book",
                    "limit order", "market order", "partially"):
            assert mot not in bas, (mot, texte)
