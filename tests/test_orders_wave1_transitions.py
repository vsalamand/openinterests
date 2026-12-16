"""THE SENSITIVE TRANSITIONS OF THE TESTNET SESSION OF 2026-11-23'S DEFECT FAMILIES, EACH WITH ITS EXPECTED RESULT AS
THE CONTRACT STATES IT, AND THE TESTS THAT HOLD IT. Not an engine over every combination (the owner, 2026-11-23: an
oracle that contradicted the contract — the account held while an outcome is uncertain, a position's stop kept on
purpose — would degrade safety): the rows of wave 1, the contract's own words, the tests over the existing double.

Sources, at adb8f032: the beta Mainnet mandate (`docs/machine/BETA-MAINNET-MANDATE.md`, « M »), the code's own
contract (`src/openinterests/orders/sequences.py` « S », `relay.py` « R »), the decision of 2026-11-23 on « Modify
order » (« Cancel », then the limit placed again — the mandate's §6.4 batchModify ordering rule is superseded by it).

| # | Transition | Expected (the contract) | Source | Tests |
|---|---|---|---|---|
| 1 | « Modify order » of a limit stopped at any step — refused by Hyperliquid, by our budget, by the pause; interrupted; a step past its expiry | The old order WHOLE, or NO order of the change; never a protection sized for another order; said: « Order updated » only once the new order rests, « Order not updated » with the old one whole, « Cancelled — not placed again · <why> » with none; the account free once it ended | S module docstring l. 19–24 (« stopped anywhere, the old order whole or no order of the change »); M §6.4 « "Order updated" ne s'affiche que lorsque tout est relu au plan demandé »; M §6.2 « L'entrée refusée … après des protections acceptées : elles sont retirées dans la même séquence » | test_orders_manage: test_modify_order_interrupted_after_any_step_leaves_the_old_order_or_none_never_a_mismatch[x9], test_a_placement_refused_after_its_cancel_landed_leaves_no_order_and_says_it[x2], test_an_interrupted_placement_says_its_old_order_is_gone; test_orders_entry_reservation: test_a_change_refused_past_its_reservation_ends_and_is_said[x4], test_no_wait_under_a_changes_draw[x2]; HERE: test_row1_a_limit_change_stopped_at_any_step_leaves_the_old_order_whole_or_none (step × event) |
| 2 | The limit filled in part before or while its change cancels it | Never placed again; the rest cancelled as « Cancel » does — the position's stop kept, the position's Target placed —; « Cancelled — not placed again · Filled in part » | M §6.4, « Annuler un ordre » (« Rempli en partie : annuler le reste — le stop de position reste et couvre la part tenue — puis poser la prise de profit de la position ») and « Remplissage pendant une modification » (« le reste de l'entrée est annulé »); R `_put` l. 1181–1205 | test_orders_manage: test_a_limit_filled_in_part_before_its_cancel_is_never_placed_again, test_a_limit_filled_then_stopped_out_during_its_cancel_is_never_placed_again[x2]; HERE: test_row2_a_limit_filled_between_its_cancel_s_fetch_and_relay_is_never_placed_again |
| 3 | AN ENTRY DECIDED OFF ITS HAPPY PATH — refused at its fetch or its relay for any reason (its stop moved or removed elsewhere, the pause, the desk, our budget, the GO), interrupted, decided past its expiry (its answer lost), posted by its page despite a refusal, its position not proven its own | ONE RULE (`sequences.recover`): re-read against its plan — what rests, what filled, the protections really resting; nothing refused and placed as planned: it stands; otherwise its limit's rest on the book is never kept (cancelled), FIRST and read back gone, only then the protections that cover nothing — never a stop removed while an entry of the sequence rests; what filled as its own kept, never closed by us, recorded with the stop actually resting; the reason said (« Cancelled — not placed again · … » for « Modify order »'s placement) | The framing (`65-seance-23/CADRAGE.md`, « Règle de remise en ordre d'une entrée », after Codex adversarial reviews of 556c77f6 and 8a7fc502); contract R7; M §6.2 (an interrupted sequence removes what it placed), §6.4 (checks replayed at the relay), §6.5 (read, never deduced); S `recover`, `_rest`, `action`; R `_recovered` | test_orders_manage: test_an_entry_whose_stop_was_modified_elsewhere_after_its_protect_step_is_never_placed[limit, market], test_modify_order_s_placement_whose_stop_was_modified_elsewhere_is_never_placed, test_a_stop_changed_between_the_entry_s_fetch_and_its_relay_is_undone_and_said[x3], test_an_entry_resting_after_its_page_posted_it_on_a_changed_stop_is_cancelled_and_said[limit, modify], test_an_entry_filled_after_its_page_posted_it_on_a_changed_stop_is_recorded_with_the_stop_resting[market, limit]; test_orders_limit: test_a_limit_undone_when_its_position_is_not_proven_its_own_never_leaves_its_rest_without_a_stop; test_orders_interrupted_held: test_an_entry_posted_by_its_page_after_its_relay_refused_it_and_filled_is_its_own; HERE: test_row3_an_entry_landed_after_its_stop_was_removed_is_cancelled_and_said[limit, modify], test_row3_flat_between_the_attribution_and_the_cleanup_then_interrupted_never_leaves_the_entry_without_its_stop, test_row3_the_cleanup_cancels_the_entry_s_rest_before_any_protection[x3], test_row3_an_entry_whose_answer_was_lost_on_a_moved_stop_is_cancelled_its_rest_first |
| 3c | (rule 4) What filled kept with no valid stop resting | Recorded WITHOUT a stop — the stop observed, never the one confirmed in its place —; the Journal reconciles it with no R; Portfolio and the Journal drawn; the « no stop » banner says it; never a stop put back by us | The framing, « Règle de remise en ordre d'une entrée », rule 4; S `observed_stop`; R `_put` | HERE: test_rule4_a_fill_kept_without_a_valid_stop_is_recorded_without_a_stop |
| 3g | (rule 4) A fill kept as its own, the position closed elsewhere before its rest's cancel, its stop still listed | The cleanup removes every order of the sequence that covers nothing: the rest (its attached children with it, H1), then the stop — never a stop left behind flat; what still covers a position held (its stop, a market entry's Target) kept, read at each step | The framing, rule 4; S `recover` (every cloid in what the cleanup removes), `covers` | HERE: test_rule4_a_kept_fill_closed_elsewhere_before_its_rest_s_cancel_leaves_no_stop_behind |
| 3d | (rule 5) The entry filled during its cleanup, the account flat at its re-read | Attributed once its rest's removal is confirmed, before the cleanup ends: recorded with the stop resting — or, flat again, the stop observed at its re-read — and in the Journal; the reason said | The framing, rule 5; R `_put`, `_rest_filled`, `_continuous` | HERE: test_rule5_a_fill_during_the_cleanup_is_attributed_and_recorded[held, flat again] |
| 3e | (rule 6) « Close » during an entry's recovery | Close takes it over carrying every order of the sequence (its entry's, stop's, Target's cloids): the entry's rest cancelled first — its attached children with it (H1) —, the position closed, the protections cleaned; « Closed » only once none of them rests, never a « done » without the close | The framing, rule 6 and H1 (signed trials of 2026-11-16, cancel-keeps-protected-SUI); R `_step` (the cleanup's pass-through « Close » aside); S `close` | HERE: test_rule6_close_during_a_recovery_takes_over_and_closes[x2], test_rule6_close_takes_every_order_of_the_sequence_it_takes_over, test_rule6_close_during_a_recovery_of_an_own_fill_leaves_nothing_of_the_sequence |
| 3f | (rule 7) Attribution in an abnormal path — its final status unread; its continuity read failed or malformed; an entry filled and closed before its first recovery read | Best effort, no pending state: the cleanup ends (unproven: no record, no R, the stop covering the position kept, the account free); every abnormal end of an entry starts the collection of the account's fills (the pages' share), so the trade is in History all the same, rebuilt from Hyperliquid's fills (D2, `history_figures.round_trips`); what happened said as far as known (« Filled », never « Not filled » for an order that filled) | The framing, rule 7; R `_proven`, `reconcile_soon(fills=True)`, `_put` | HERE: test_rule7_an_unread_final_fill_status_ends_the_cleanup_and_the_trade_is_in_history_without_r, test_rule7_an_entry_filled_and_closed_before_its_first_recovery_read_is_in_history_without_r, test_rule7_a_failed_continuity_read_ends_the_cleanup_as_unproven[x2], test_rule7_an_entry_ended_without_a_record_has_its_trade_collected_into_history |
| 4 | A gesture pressed during a live change; while one of its steps' outcome is uncertain; right after a refused one; « Close » during it | Another press: « One order at a time » while the change lives; HELD while an outcome is uncertain, until it is read (expected, never a failure); free once it ended — a refused change ends at once. « Close » always offered: it takes over, cancels the rest first and ends flat | M §6.6 (« une issue incertaine bloque le marché jusqu'à la relecture … jamais par le temps »; « Les sorties et les protections restent toujours possibles »); M §6.4 (« "Close" reste toujours disponible »; Fermer: « annuler d'abord le reste d'une entrée »); R `_step` l. 1660–1672, the « One order at a time » branch; R `_ended_on_busy` l. 1899 | test_orders_manage: test_cancel_during_a_live_change_is_one_order_at_a_time, test_cancel_right_after_a_change_refused_answers_at_once, test_one_gesture_at_a_time_and_none_on_a_market_without_its_order; HERE: test_row4_a_gesture_while_a_change_s_outcome_is_uncertain_is_held_then_free, test_row4_close_during_a_change_takes_over_and_ends_flat_with_no_order |
| 5 | « Move stop » read back when its cloid answers the order it replaced | « Stop updated » — the stop found among the open orders by its cloid, never « Stop not updated » for a stop moved | M §6.4 « Après une modification, l'ordre porte un nouvel identifiant chez Hyperliquid : c'est lui qui est suivi »; R `_relay_step` l. 2426 (« A STOP MOVED READ BACK BY ITS CLOID ») | test_orders_exit_confirmed: test_a_stop_moved_is_said_updated_when_its_cloid_answers_the_order_it_replaced, test_a_stop_moved_twice_is_found_by_its_cloid_even_when_it_answers_the_order_it_replaced |
| 6 | The relay's read-back against the page's own reads, and against a gesture's checks | A view: the read-back fills only what the page did not give, within KEPT_MS, never across another send. A gesture: always its own fresh reads — never the read-back, never the page's | M §4.3 (« Le serveur ne lit un compte que pour contrôler un geste, sur une lecture fraîche »); R `reading` l. 498, `given` l. 566 (« never for a gesture ») | test_orders_relay: test_a_read_back_serves_every_round_of_its_view, test_a_read_back_never_overrides_what_the_page_gave, test_a_read_back_is_gone_after_kept_ms_and_after_a_send[x2], test_a_gesture_within_the_read_back_s_kept_ms_reads_its_checks_anew; test_orders_speed: test_the_view_after_a_gesture_is_drawn_from_its_last_read_back_a_moment_only |

Pruned, row 1: our budget refuses only an entry's reads and sends (`orders.budget`: an exit's never) — at the change's
cancel steps (0, 1) it cannot refuse; the pause stops entries only — before a cancel step it acts at the placement, which
the row's expected result covers whatever the step."""
from __future__ import annotations

from decimal import Decimal as D

import pytest

from openinterests.orders import budget as B, relay as RL, sequences as SQ
from tests.test_orders_manage import (NOT_AGAIN, _handed_over, _stop_moved_elsewhere, go, placed, play,  # noqa: F401
                                      resting, s)
from tests.test_orders_relay import A, call, fetch, sign, t  # noqa: F401 — the fixture
from tests.test_orders_sequences import Desk, own

OLD = ("10.2", "1.5", "10", "1.5")                          # the limit placed: price, size, its stop, its Target's size
CHANGE = {"key": "stop", "price": "9.9"}                    # its stop moved away: the limit at 10.2 for 1, stop 9.9
NEW = ("10.2", "1", "9.9", "1")
GID = "d" * 32


def _order(s):
    """`(limit price, its size, the stop's trigger, the attached Target's size)` as Hyperliquid holds them, or None."""
    lim = next((v for v in s.hl_.resting.values() if "orig" in v), None)
    if lim is None:
        return None
    stops, tps = resting(s, "sl"), [v for v in resting(s, "tp") if not v.get("pos")]
    return lim["px"], lim["sz"], stops[0]["px"] if stops else None, tps[0]["sz"] if tps else None


def _busy_when(s):
    """Our budget refusing an entry's reads and sends while `s.busy_` is set (never an exit's, never a read-back's)."""
    spend = s.budget.spend

    def refusing(w, urgent=False):
        if getattr(s, "busy_", False) and not urgent and (B.entering() or B.drawing()) and not B._BACKS.get():
            raise B.Busy(5)
        return spend(w, urgent=urgent)
    s.budget.spend = refusing


def _drive(s, gesture, body, hook, gid=GID):
    """The page's loop (`oiWallet.run`) to the gesture's end — `hook(k, phase)` before each prepare, fetch and relay of
    the k-th step relayed; waits passed on the clock. `(status, the last answer)`."""
    k, x = 0, None
    for _ in range(40):
        if x is None:
            hook(k, "prepare")
            status, x, _h = call(s, RL.PREPARE_PATH, {"coin": "AVAX", "gesture": gesture, "gid": gid, **body})
            if status != 200 or x.get("done"):
                return status, x
            if x.get("wait"):
                s.clock_.t += x["wait"] / 1000 + 0.001
                x = None
                continue
        hook(k, "fetch")
        if fetch(s, x["id"])[0] != 200:
            x = None
            s.clock_.t += 0.5
            continue
        hook(k, "relay")
        status, r = call(s, RL.RELAY_PATH, {"id": x["id"], "signature": sign(s, x["id"])})[:2]
        hook(k, "after")
        k += 1
        if status != 200:
            x, s.clock_.t = None, s.clock_.t + 1
            continue
        if r.get("done"):
            return status, r
        if r.get("wait"):
            s.clock_.t += r["wait"] / 1000 + 0.001
        x = r if r.get("id") else None
    raise AssertionError("no end")


def _event(s, name, at):
    """The hook doing `name` at the step `at`."""
    def hook(k, phase):
        if phase == "after":
            s.hl_.refuse, s.hl_.lose, s.busy_ = False, set(), False
        if k != at:
            return
        if name == "refused by Hyperliquid" and phase == "relay":
            s.hl_.refuse = True
        elif name == "answer lost" and phase == "relay":
            s.hl_.lose = {"cancel", "order", "batchModify"}  # applied, its answer and its status unread
        elif name == "refused by our budget" and phase == "relay":
            s.busy_ = True
        elif name == "the pause" and phase == "fetch":
            s.paused = lambda account: RL.PAUSED
        elif name == "past its expiry" and phase == "relay":
            s.clock_.t += 30
    return hook


ROW1 = [(k, e) for k in range(4) for e in ("refused by Hyperliquid", "answer lost", "refused by our budget",
                                            "the pause", "past its expiry")
        if not (e == "refused by our budget" and k < 2)]


@pytest.mark.parametrize("at,event", ROW1, ids=[f"step{k}-{e.replace(' ', '_')}" for k, e in ROW1])
def test_row1_a_limit_change_stopped_at_any_step_leaves_the_old_order_whole_or_none(s, at, event):
    """ROW 1: « Modify order » (its stop moved away) — its steps the limit's rest cancelled (0), its stop removed (1), the
    new stop placed (2), the new limit with its Target (3) —, one transition at one step: ended, the old order whole
    with « Order not updated », or none of the change with « Cancelled — not placed again · … », or the new order whole
    with « Order updated »; the account free at once."""
    placed(s)
    _busy_when(s)
    status, r = _drive(s, "modify", CHANGE, _event(s, event, at))
    said = r.get("say")
    got = _order(s)
    assert status == 200 and r.get("done"), r
    if said == "Order updated":
        assert got == NEW, (said, got)
    elif said == SQ.MOVED["order"][1]:
        assert got == OLD, (said, got)
    else:
        assert said.startswith(NOT_AGAIN) and got is None, (said, got)
        assert not [v for v in s.hl_.resting.values() if not v.get("pos") or v.get("tpsl") == "tp"], s.hl_.resting
    assert own(s).sequence() is None
    assert call(s, RL.PREPARE_PATH, {"coin": "AVAX", "gesture": "cancel", "gid": "7" * 32})[1] != {"say": RL.ONE_AT_A_TIME}


def test_row2_a_limit_filled_between_its_cancel_s_fetch_and_relay_is_never_placed_again(s):
    """ROW 2, the transition no other test drives: the limit filled in part after its cancel was given to sign, before its
    relay — the rest cancelled, never placed again, the position's stop kept and its Target placed."""
    placed(s)

    def hook(k, phase):
        if (k, phase) == (0, "relay"):
            s.hl_.fill_rest(D("0.4"))
    status, r = _drive(s, "modify", CHANGE, hook)
    assert (status, r) == (200, {"done": True, "say": NOT_AGAIN + "Filled in part"}), r
    assert s.hl_.position == D("0.4") and _order(s) is None
    assert sorted((v["tpsl"], v["pos"]) for v in s.hl_.resting.values()) == [("sl", True), ("tp", True)]


HELD = ("One order at a time", "a wait", "the step's noop settlement")


def _held(answer) -> "str | None":
    """How another press was held by a change still under way — « One order at a time », a wait, or the noop that settles
    an exit step's unknown outcome, offered to whoever asks (P2, `relay._settle_offer`: it engages nothing) —; None when
    it was given a step of its own gesture, or anything else."""
    status, out = answer
    if (status, out) == (409, {"say": RL.ONE_AT_A_TIME}):
        return HELD[0]
    if status == 200 and "wait" in out and "id" not in out:
        return HELD[1]
    if status == 200 and out.get("step") == RL.SETTLE:
        return HELD[2]
    return None


@pytest.mark.parametrize("at", range(4))
def test_row4_a_gesture_while_a_change_s_outcome_is_uncertain_is_held_then_free(s, at):
    """ROW 4: a step of the change applied at Hyperliquid, its answer lost and its orders' status unread — while the
    change lives, another press is held (`HELD`) — never given a step of its own; once the outcome is read (by the
    orders' cloids at once when they can be read, else past the step's expiry), the change ends as row 1 says; the
    account free after."""
    placed(s)
    held = []

    def hook(k, phase):
        if phase == "after":
            s.hl_.lose = set()
            if k == at:
                live = own(s).sequence() is not None
                held.append((live, call(s, RL.PREPARE_PATH, {"coin": "AVAX", "gesture": "reduce", "gid": "8" * 32,
                                                              "part": "0.25", "shown": "1"})[:2]))
        elif (k, phase) == (at, "relay"):
            s.hl_.lose = {"cancel", "order", "batchModify"}
    status, r = _drive(s, "modify", CHANGE, hook)
    assert held and all(_held(a) for live, a in held if live), held
    assert all(a != (409, {"say": RL.ONE_AT_A_TIME}) for live, a in held if not live), held
    assert status == 200 and r.get("done") and own(s).sequence() is None, r
    assert call(s, RL.PREPARE_PATH, {"coin": "AVAX", "gesture": "cancel", "gid": "7" * 32})[1] != {"say": RL.ONE_AT_A_TIME}


@pytest.mark.parametrize("at", range(4))
def test_row4_close_during_a_change_takes_over_and_ends_flat_with_no_order(s, at):
    """ROW 4: « Close » pressed during the change, before its step `at` is given to sign — always offered, it takes over:
    the rest cancelled first, flat, « Closed »; no order of the change left, its stop removed; the account free."""
    placed(s)
    closed = []

    def hook(k, phase):
        if (k, phase) == (at, "fetch") and not closed:
            closed.append(play(s, "close", gid="9" * 32))
    _drive(s, "modify", CHANGE, hook)
    assert closed and closed[0] == (200, {"done": True, "say": "Closed"}), closed
    assert s.hl_.position == 0 and s.hl_.resting == {} and own(s).sequence() is None


# -- ROW 3, THE ONE RULE OF AN ENTRY DECIDED OFF ITS HAPPY PATH (the framing's « Règle de remise en ordre d'une entrée »,
# -- after Codex adversarial review of 8a7fc502: a stop cancelled before a resting entry; an entry landed after its stop
# -- was removed, recorded as placed with no stop) -----------------------------------------------------------------------

def _never_resting_without_its_stop(s):
    """Every action Hyperliquid applies, the book checked right after: never a limit resting while no stop does — the
    violations kept."""
    seen, exchange = [], s.hl_.exchange

    def watched(payload):
        got = exchange(payload)
        if [v for v in s.hl_.resting.values() if "orig" in v] and not resting(s, "sl"):
            seen.append(payload["action"]["type"])
        return got
    s.hl_.exchange = watched
    return seen


def _first_cancel_is_the_entry_s_rest(s) -> bool:
    """The first cancel sent after the protections' step removed a limit (its `origSz`) — the entry's own rest —, never a
    protection first."""
    sent = [p["action"] for p in s.hl_.sent]
    at = next(i for i, a in enumerate(sent) if a.get("grouping") == "positionTpsl")
    cancel = next(a for a in sent[at + 1:] if a["type"] == "cancel")
    ended = s.hl_.ended.get(cancel["cancels"][0]["o"]) or {}
    return "origSz" in ((ended.get("order") or {}).get("order") or {})


@pytest.mark.parametrize("kind", ("limit", "modify"))
def test_row3_an_entry_landed_after_its_stop_was_removed_is_cancelled_and_said(s, kind):
    """CODEX ADVERSARIAL REVIEW OF 8a7fc502 (high): the stop removed elsewhere after the entry was given to sign —
    refused at the relay « Not placed », the page posting it all the same, the limit resting with no stop: recorded as
    placed. One rule: re-read against its plan, a resting entry without a valid protection never kept — cancelled, said."""
    from tests.test_orders_manage import _landed_after_its_stop_changed
    seen = _never_resting_without_its_stop(s)
    status, r = _landed_after_its_stop_changed(s, kind, how="removed")
    assert status == 200 and r.get("done") and r["say"].endswith(SQ.NOT_PLACED), r
    assert s.hl_.resting == {} and own(s).opened("AVAX") is None and own(s).sequence() is None
    assert seen == [] or seen == ["order"], seen          # only the page's own post, before any cleanup of ours


def test_row3_flat_between_the_attribution_and_the_cleanup_then_interrupted_never_leaves_the_entry_without_its_stop(s):
    """CODEX ADVERSARIAL REVIEW OF 8a7fc502 (high): a limit filled in part at once by a fill not named by its order (not
    proven its own), then flat (its stop executed) before its cleanup — its stop no longer covering anything, the lowest
    oid, was cancelled first while the limit rested; the page then gone. The cleanup order fixed: the entry's rest first,
    confirmed gone, then the protections — at every action Hyperliquid applies, never a limit resting without a stop."""
    from tests.test_orders_sequences import step
    seen = _never_resting_without_its_stop(s)
    exchange = s.hl_.exchange

    def filling(payload):
        got = exchange(payload)
        if payload["action"].get("grouping") == "normalTpsl":
            s.hl_.fill_rest(D("0.5"))                       # recorded without its order's cloid
        return got
    s.hl_.exchange = filling
    for _ in range(3):
        status, r = step(s, "enter")
    assert status == 200 and r.get("id") and r["step"] == SQ.UNPROTECT, r          # its cleanup prepared
    s.hl_.position = D(0)                                   # flat — closed elsewhere —, its stop still listed
    stop_px = resting(s, "sl")[0]["px"] if resting(s, "sl") else None
    status, r = step(s, "enter")                            # its first cleanup step, re-read: the entry first
    s.clock_.t += 60                                        # the page gone after it
    play(s, "cancel", gid="7" * 32)                         # the next gesture finishes the cleanup
    assert seen == [], seen
    assert not [v for v in s.hl_.resting.values() if "orig" in v] and own(s).sequence() is None
    assert stop_px is None or not resting(s, "sl")          # flat: the stop, covering nothing, removed last


@pytest.mark.parametrize("cause", ("stop moved, page posted", "stop removed, page posted", "not proven its own"))
def test_row3_the_cleanup_cancels_the_entry_s_rest_before_any_protection(s, cause):
    """THE FIXED ORDER, FOR EACH RECOVERY CAUSE: the first cancel the cleanup sends after the entry is the entry's own
    rest — never a protection first."""
    from tests.test_orders_manage import _landed_after_its_stop_changed
    if cause == "not proven its own":
        exchange = s.hl_.exchange

        def filling(payload):
            got = exchange(payload)
            if payload["action"].get("grouping") == "normalTpsl":
                s.hl_.fill_rest(D("0.5"))                   # recorded without its order's cloid
            return got
        s.hl_.exchange = filling
        from tests.test_orders_sequences import run
        run(s, "enter")
    else:
        _landed_after_its_stop_changed(s, "limit", how="removed" if "removed" in cause else "moved")
    assert _first_cancel_is_the_entry_s_rest(s), [p["action"] for p in s.hl_.sent]
    assert not [v for v in s.hl_.resting.values() if "orig" in v]


def test_row3_an_entry_whose_answer_was_lost_on_a_moved_stop_is_cancelled_its_rest_first(s):
    """THE FOURTH CAUSE: the limit sent by our relay, its answer lost, its stop moved elsewhere meanwhile — landed, decided
    on what Hyperliquid holds: off its happy path, re-read against its plan; resting without a valid stop, cancelled,
    its rest first; « Stop changed - confirm again »."""
    from tests.test_orders_sequences import run
    seen = _never_resting_without_its_stop(s)
    exchange = s.hl_.exchange

    def lost(payload):
        if payload["action"].get("grouping") == "normalTpsl":
            s.hl_.lose = {"order"}
            try:
                return exchange(payload)
            finally:
                s.hl_.lose = set()
                _stop_moved_elsewhere(s)
        return exchange(payload)
    s.hl_.exchange = lost
    status, r = run(s, "enter")
    assert (status, r) == (200, {"done": True, "say": SQ.STOP_CHANGED}), r
    assert _first_cancel_is_the_entry_s_rest(s) and s.hl_.resting == {} and own(s).opened("AVAX") is None
    assert seen == [], seen


def _refused_posted_resting(s, gid="d" * 32):
    """A limit refused at its relay (the desk's checks), posted by its page all the same — resting, the account flat —,
    decided past its expiry: its cleanup begun (the one rule), its first step (the limit's rest) prepared, unsent."""
    from tests.test_orders_limit import LimitDesk
    from tests.test_orders_sequences import step
    s.desk = LimitDesk()
    step(s, "enter", gid=gid), step(s, "enter", gid=gid)
    x = call(s, RL.PREPARE_PATH, {"coin": "AVAX", "gesture": "enter", "quote": "q1", "gid": gid})[1]
    assert x["step"] == SQ.ENTRY
    given = fetch(s, x["id"])[1]
    s.desk.why = "Refused at its relay"
    s.hl_._apply(given["action"])                           # the page posts it all the same
    call(s, RL.RELAY_PATH, {"id": x["id"], "signature": sign(s, x["id"])})
    s.clock_.t += 27
    status, x = call(s, RL.PREPARE_PATH, {"coin": "AVAX", "gesture": "enter", "quote": "q1", "gid": gid})[:2]
    assert status == 200 and x.get("step") == SQ.UNPROTECT, x
    return x


@pytest.mark.parametrize("after", ("held", "flat again"))
def test_rule5_a_fill_during_the_cleanup_is_attributed_and_recorded(s, after):
    """CODEX ADVERSARIAL REVIEW OF a2eaeca9 (high; the framing's rule 5): the refused limit resting while the account was
    flat at its first re-read, then filled 0.5 before its cancel — the cleanup's re-reads kept its stop (it covers the
    position) but never attributed the fill: 0.5 held, unrecorded. Read and attributed after its rest's removal is
    confirmed, before the cleanup ends: recorded with the stop resting (« flat again »: recorded all the same, for the
    Journal); the refusal's reason said."""
    from tests.test_orders_sequences import run
    gid = "d" * 32
    _refused_posted_resting(s, gid)
    lim = next(v for v in s.hl_.resting.values() if "orig" in v)
    s.hl_.fill_rest(D("0.5"))                               # filled in part before its cancel
    s.hl_.fills[-1]["cloid"] = lim["c"]                      # its fill named by its order, as Hyperliquid names it
    if after == "flat again":
        s.hl_.position = D(0)
    status, r = run(s, "enter", gid=gid, quote="q1")
    assert (status, r) == (200, {"done": True, "say": "Refused at its relay"}), r
    assert not [v for v in s.hl_.resting.values() if "orig" in v]
    rec = own(s).opened("AVAX")
    assert rec is not None and rec["stop"] == "10", rec
    from openinterests.orders import state as ST
    entries, _live = ST.State(s.root, A, "testnet").journaled()
    assert any(k.startswith("AVAX@") for k in entries)


@pytest.mark.parametrize("at", ("before its first step", "after its rest's cancel"))
def test_rule6_close_during_a_recovery_takes_over_and_closes(s, at):
    """CODEX ADVERSARIAL REVIEW OF a2eaeca9 (high; the framing's rule 6): « Close » pressed during an entry's recovery,
    a position held — absorbed by the cleanup, « done » with the entry's reason, the position still open. Close takes
    the recovery over: the entry's rest cancelled, the position closed, the protections cleaned — « Closed », flat,
    nothing resting."""
    from tests.test_orders_sequences import step
    gid = "d" * 32
    x = _refused_posted_resting(s, gid)
    s.hl_.fill_rest(D("0.5"))                               # a position held during the recovery
    if at == "after its rest's cancel":
        assert fetch(s, x["id"])[0] == 200
        call(s, RL.RELAY_PATH, {"id": x["id"], "signature": sign(s, x["id"])})
    assert play(s, "close", gid="9" * 32) == (200, {"done": True, "say": "Closed"})
    assert s.hl_.position == 0 and s.hl_.resting == {} and own(s).sequence() is None


def test_rule4_a_fill_kept_without_a_valid_stop_is_recorded_without_a_stop(s):
    """CODEX ADVERSARIAL REVIEW OF a2eaeca9 (medium; the framing's rule 4): a fill kept as the entry's own while no stop
    rests — the record took the planned stop (10, the cloid of a stop that is not there) and the Journal's R used it.
    Recorded WITHOUT a stop — the stop confirmed is not the stop observed —; the Journal reconciles it with no R, never a
    fictitious one; never a stop put back by us."""
    from tests.test_orders_manage import _landed_after_its_stop_changed
    from openinterests.orders import journal
    status, r = _landed_after_its_stop_changed(s, "market", how="removed")
    assert status == 200 and r.get("done"), r
    rec = own(s).opened("AVAX")
    assert s.hl_.position == D("1.5") and rec is not None and rec["stop"] is None, rec
    assert not resting(s, "sl")
    from openinterests.account import files as af
    from openinterests.app import pages
    started = []
    s.insights_soon = lambda account, root=None: started.append((account, root))   # its history pass not run here
    with af.serving(A):                                     # its Portfolio and its Journal drawn with it, no stop
        assert all(pages.account_page(s.root, which, address=A, now_ms=s._ms(), trading=s)[0] == 200
                   for which in ("portfolio", "journal"))
    s.hl_._fill(-s.hl_.position, reduce=True)               # closed elsewhere: its trade to the Journal
    s.hl_.fills[-1]["cloid"] = None
    got = journal.reconcile(s.root, A, "testnet", now_ms=s._ms() + 10 * 60_000, read=s._info)
    (t,) = [t for t in got.values() if t.get("coin") == "AVAX"]
    assert t.get("r") is None and t.get("r_net") is None, t


def test_rule6_close_takes_every_order_of_the_sequence_it_takes_over(s):
    """CODEX ADVERSARIAL REVIEW OF 78610d8a (the framing's rule 6): the recovery of an entry whose fill is its own removes
    only its rest — Close, taking it over, copied that reduced set and could say « Closed » with a Target of the entry
    still resting. Close carries every cloid of the sequence (its entry, its stop, its Target), so that « Closed » is said
    only once none of them rests."""
    entry = SQ.entry({"coin": "AVAX", "long": True, "qty": "1.5", "limit": "10.2", "stop": "10", "target": "12",
                      "leverage": 3, "quote": "q1", "gtc": True}, 0)
    recovering = dict(entry, step=SQ.UNPROTECT, placed=[entry["cloids"]["entry"]], keep=True)
    close = SQ.close("AVAX", 1, prior=recovering)
    assert set(entry["cloids"].values()) <= set(close["placed"]), close["placed"]
    assert close["cloids"]["rest"] == entry["cloids"]["entry"] and close["step"] == SQ.REST


def test_rule6_close_during_a_recovery_of_an_own_fill_leaves_nothing_of_the_sequence(s):
    """The reviewer's case on the double: a limit refused at its relay, posted by its page, filled 0.5 — its own (named by
    its order) — its recovery keeping that fill, its rest to remove; « Close » pressed then: its rest cancelled, the
    position closed, « Closed » with nothing of the sequence resting."""
    from tests.test_orders_limit import LimitDesk
    from tests.test_orders_sequences import step
    s.desk = LimitDesk()
    gid = "d" * 32
    step(s, "enter", gid=gid), step(s, "enter", gid=gid)
    x = call(s, RL.PREPARE_PATH, {"coin": "AVAX", "gesture": "enter", "quote": "q1", "gid": gid})[1]
    given = fetch(s, x["id"])[1]
    s.desk.why = "Refused at its relay"
    s.hl_._apply(given["action"])                           # posted all the same
    lim = next(v for v in s.hl_.resting.values() if "orig" in v)
    s.hl_.fill_rest(D("0.5"))
    s.hl_.fills[-1]["cloid"] = lim["c"]                      # its own fill
    call(s, RL.RELAY_PATH, {"id": x["id"], "signature": sign(s, x["id"])})
    s.clock_.t += 27
    status, r = call(s, RL.PREPARE_PATH, {"coin": "AVAX", "gesture": "enter", "quote": "q1", "gid": gid})[:2]
    assert own(s).sequence().get("keep"), (status, r)       # its recovery keeps the fill, its rest to remove
    assert play(s, "close", gid="9" * 32) == (200, {"done": True, "say": "Closed"})
    assert s.hl_.position == 0 and s.hl_.resting == {} and own(s).sequence() is None


def _history_of(s) -> list:
    """The asset's History as the app draws it: the round trips rebuilt from the account's fills at Hyperliquid
    (`history_figures.round_trips`, D2) — never from the app's records."""
    from openinterests.app import history_figures
    from tests.test_orders_history import _dir
    fills = [dict(x, dir=x.get("dir") or _dir(x)) for x in getattr(s.hl_, "fills", ())]
    return [t for t in history_figures.round_trips(fills) if t["coin"] == "AVAX"]


def test_rule7_an_unread_final_fill_status_ends_the_cleanup_and_the_trade_is_in_history_without_r(s):
    """THE FRAMING'S RULE 7 (attribution in an abnormal path is best effort, no pending state): the refused limit filled
    during its cleanup, then stopped out — and its final status unreadable when the cleanup ends: the cleanup ends, no
    crash, nothing recorded (no R); the trade is in History all the same, rebuilt from Hyperliquid's fills."""
    from tests.test_orders_sequences import run
    gid = "d" * 32
    _refused_posted_resting(s, gid)
    lim = next(v for v in s.hl_.resting.values() if "orig" in v)
    s.hl_.fill_rest(D("0.5"))
    s.hl_.fills[-1]["cloid"] = lim["c"]
    s.hl_._fill(-s.hl_.position, reduce=True)               # its stop executed: flat again
    info = s.hl_.info

    def unread(body):
        if body["type"] == "orderStatus" and body.get("oid") == lim["c"] and not [
                v for v in s.hl_.resting.values() if "orig" in v]:
            s.unread_ += 1
            raise OSError("its final status unread")
        return info(body)
    s.hl_.info = unread
    s.unread_ = 0
    status, r = run(s, "enter", gid=gid, quote="q1")
    assert (status, r) == (200, {"done": True, "say": "Refused at its relay"}), r
    assert s.unread_ and s.hl_.resting == {} and own(s).sequence() is None and own(s).opened("AVAX") is None
    (trip,) = _history_of(s)
    assert D(str(trip["size"])) == D("0.5")


def test_rule7_an_entry_filled_and_closed_before_its_first_recovery_read_is_in_history_without_r(s):
    """RULE 7: a market entry sent, its answer and its status lost, filled — then closed (its stop) before its outcome is
    read: decided flat, nothing of it to keep (no record, no R); the trade in History all the same, from the fills."""
    from tests.test_orders_sequences import Desk, run
    s.desk = Desk()
    exchange = s.hl_.exchange

    def lost(payload):
        if payload["action"].get("grouping") == "na":
            s.hl_.lose = {"order"}
            try:
                return exchange(payload)
            finally:
                s.hl_.lose = set()
                s.hl_._fill(-s.hl_.position, reduce=True)   # its stop executed before any read of it
        return exchange(payload)
    s.hl_.exchange = lost
    status, r = run(s, "enter", quote="q1")
    #: SAID WHAT HAPPENED, AS FAR AS KNOWN (review of 94ec11d4): its order filled — « Filled », the Orders tab's own word
    #: (`web_decide.order_status`) —, never « Not filled »
    assert (status, r) == (200, {"done": True, "say": SQ.FILLED}), r
    assert s.hl_.position == 0 and s.hl_.resting == {} and own(s).opened("AVAX") is None and own(s).sequence() is None
    (trip,) = _history_of(s)
    assert D(str(trip["size"])) == D("1.5")


@pytest.mark.parametrize("how", ("unavailable", "malformed"))
def test_rule7_a_failed_continuity_read_ends_the_cleanup_as_unproven(s, how):
    """CODEX ADVERSARIAL REVIEW OF 94ec11d4 (high; the framing's rule 7): the fill during the cleanup confirmed by its
    order, then the read that proves the position its own (`_continuous`, the account's fills) unavailable or malformed —
    it raised out of `_put` before the write that ends the sequence: the cleanup stuck, the account held. A failed final
    read ENDS the cleanup as an unproven attribution: no record (no R), the stop covering the position kept, the account
    free, no crash."""
    from tests.test_orders_sequences import run
    gid = "d" * 32
    _refused_posted_resting(s, gid)
    lim = next(v for v in s.hl_.resting.values() if "orig" in v)
    s.hl_.fill_rest(D("0.5"))
    s.hl_.fills[-1]["cloid"] = lim["c"]
    info = s.hl_.info

    def failing(body):
        if body["type"] == "userFillsByTime":
            if how == "unavailable":
                raise OSError("its fills unread")
            return {"not": "a list"}
        return info(body)
    s.hl_.info = failing
    status, r = run(s, "enter", gid=gid, quote="q1")
    assert (status, r) == (200, {"done": True, "say": "Refused at its relay"}), r
    assert own(s).sequence() is None and own(s).opened("AVAX") is None
    assert s.hl_.position == D("0.5") and [(v["tpsl"], v["pos"]) for v in s.hl_.resting.values()] == [("sl", True)]
    assert call(s, RL.PREPARE_PATH, {"coin": "AVAX", "gesture": "cancel", "gid": "7" * 32})[1] != {"say": RL.ONE_AT_A_TIME}


def test_rule7_an_entry_ended_without_a_record_has_its_trade_collected_into_history(s):
    """CODEX ADVERSARIAL REVIEW OF 94ec11d4 (medium; rule 7): an entry ending abnormally without a record never started a
    collection of the account's fills — History reads the fills kept (`account_history.kept_fills`), so the trade was
    missing. Every abnormal end of an entry starts the background collection (the pages' share), record or not: History
    (`asset_page.closed_of`, what the asset's page draws), its cache older than the trade and no app record, has it."""
    import threading
    from openinterests.account import files as af, history as AH
    from openinterests.app import asset_page
    from tests.test_orders_history import _dir
    from tests.test_orders_sequences import Desk, run
    info = s.hl_.info

    def answering(body):
        if body["type"] in ("userFills", "userFillsByTime") and not body.get("startTime"):
            return [dict(x, dir=_dir(x)) for x in getattr(s.hl_, "fills", ())]
        if body["type"] == "userFillsByTime":
            return [dict(x, dir=_dir(x)) for x in getattr(s.hl_, "fills", ()) if int(x["time"]) >= body["startTime"]]
        return info(body)
    s.hl_.info = answering
    with af.account(A):                                     # History's cache, read a while before the trade
        AH.account_fills(s.root, "testnet", A, now_ms=s._ms() - 120_000, read=s._info)

    def joined(job):
        thread = threading.Thread(target=job)
        thread.start()
        thread.join()
    s.later = joined
    s.desk = Desk()
    exchange = s.hl_.exchange

    def lost(payload):
        if payload["action"].get("grouping") == "na":
            s.hl_.lose = {"order"}
            try:
                return exchange(payload)
            finally:
                s.hl_.lose = set()
                s.hl_._fill(-s.hl_.position, reduce=True)   # its stop executed before any read of it
        return exchange(payload)
    s.hl_.exchange = lost
    status, r = run(s, "enter", quote="q1")
    assert status == 200 and r.get("done") and own(s).opened("AVAX") is None, r
    with af.serving(A):
        trips, _numbers = asset_page.closed_of(s.root, "AVAX", "testnet")
    assert len(trips) == 1, trips


def test_rule4_a_kept_fill_closed_elsewhere_before_its_rest_s_cancel_leaves_no_stop_behind(s):
    """CODEX ADVERSARIAL REVIEW OF f91ba37c (high): a recovery keeping a fill of its own removed only the entry's rest
    (`placed` = its limit alone); the position then closed elsewhere before that rest's cancel, its stop still listed —
    the cleanup ended without removing that stop, which no longer covered anything. Every cloid of the sequence kept in
    what the cleanup removes, its stop (and a position's Target) kept by `covers` only while they cover a position held:
    flat, the parent cancelled (its attached children with it, H1), then the stop removed before the sequence ends."""
    from tests.test_orders_limit import LimitDesk
    from tests.test_orders_sequences import run, step
    s.desk = LimitDesk()
    gid = "d" * 32
    step(s, "enter", gid=gid), step(s, "enter", gid=gid)
    x = call(s, RL.PREPARE_PATH, {"coin": "AVAX", "gesture": "enter", "quote": "q1", "gid": gid})[1]
    given = fetch(s, x["id"])[1]
    s.desk.why = "Refused at its relay"
    s.hl_._apply(given["action"])                           # posted all the same
    lim = next(v for v in s.hl_.resting.values() if "orig" in v)
    s.hl_.fill_rest(D("0.5"))
    s.hl_.fills[-1]["cloid"] = lim["c"]                      # its own fill
    call(s, RL.RELAY_PATH, {"id": x["id"], "signature": sign(s, x["id"])})
    s.clock_.t += 27
    status, r = call(s, RL.PREPARE_PATH, {"coin": "AVAX", "gesture": "enter", "quote": "q1", "gid": gid})[:2]
    assert own(s).sequence().get("keep"), (status, r)       # its fill kept, its rest to remove
    s.hl_.position = D(0)                                   # closed elsewhere; its stop still listed
    assert resting(s, "sl")
    s.pending_ = {gid: r} if r.get("id") else {}
    status, r = run(s, "enter", gid=gid, quote="q1")
    assert status == 200 and r.get("done"), r
    assert s.hl_.resting == {} and own(s).sequence() is None, s.hl_.resting
