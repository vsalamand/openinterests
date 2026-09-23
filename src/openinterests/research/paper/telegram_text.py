"""THE EIGHT PAPER MESSAGES — English, rendered from the model, nothing else.

Pure: values already read become text. The approval service renders the
signal card (initial, confirmation and final screens) through
`machine/l4/rendering.py`, which calls `card` for any fiche whose network is
`paper`; the pilot sends the event messages. Both print numbers through the
display helpers of `model`, so a value reads the same in Telegram and on the
dashboard.

The catalogue: 1 signal card · 2 position opened · 3 closed · 4 rejected
(optional reason) · 5 expired · 6 invalidated · 7 status unknown · 8 system
paused. Every message starts with PAPER; a test signal says TEST as well.
"""
from __future__ import annotations

import re

from .engine import stop_price
from .model import (CONFIRM_S, DISPLAY, EMA_FAST, EMA_SLOW, MARKET, MINUS,
                    REASONS, SIDES, STOP, TARGET, WON, D, fmt_int, fmt_r,
                    fmt_size, fmt_usd, label, local_time, parse_utc,
                    signal_number, stop_sign_text, target_sign_text, usd)

#: HOW THE TARGET TRAVELS IN THE SEALED FICHE. `objective` is written by
#: `derive.fiche_of` in exactly this shape when the driver has a take profit,
#: and holds the plain sentence of a version without one. Reading it back is
#: what keeps the fiche's closed whitelist untouched.
CIBLE = re.compile(r"^take profit (?P<px>[0-9.]+) \((?P<r>[0-9.]+) R\)")

#: THE ESTIMATE, SAID ONCE (Vincent, 2026-09-23). The card carries the
#: prices of the signal; the position opens at the mark of the
#: confirmation. The sentence lives where those prices are, and no other
#: screen repeats it.
ESTIMATE = ("Estimated entry {entry} · simulated fill. Entry, stop{cible} and "
            "size are recalculated from the mark at confirmation.")
#: THE PLANNED SIDE OF A TRADE, SAID ONCE AND EVERYWHERE (Vincent,
#: 2026-09-23): the risk, the potential profit and the ratio are planned
#: BEFORE costs; every result counts fees, funding and slippage.
PLANNED = ("Planned, before costs — fees, funding and slippage are counted "
           "in the result.")
#: THE STOP IS A PAPER STOP, NAMED AS ONE (Vincent, 2026-09-23): nothing
#: rests on Hyperliquid, and no screen may let « stop » read as an order.
PAPER_STOP = "paper stop"
#: WHAT AN APPROVED SCREEN PROMISES, AND WHAT IT DOES NOT. The position
#: opens at the next run of the pilot, with the values of that moment.
OPENS = ("Opening at the next run — the « Open » message carries the final "
         "entry, paper stop and take profit.")
NOT_DURABLE = "Not established as durable yet. Nothing is open."

#: THE FOUR REPLIES TO A PRESS (`answerCallbackQuery`, 200 characters max).
#: They say what has happened, never what has been decided: the durable
#: state is the message itself. `RECEIVED` is answered BEFORE the write —
#: an honest « received, working on it » (Vincent, 2026-09-23).
RECEIVED = "Received — recording your decision…"
WINDOW_CLOSED = ("The 60 s confirmation window closed. Nothing was decided; "
                 "the card is back — press Approve again.")
NOT_WRITTEN = ("⚠ NOT RECORDED — nothing was decided and nothing is open. "
               "The approval service could not write the decision. Press "
               "Approve again, or check the service.")


#: The prefix of an `exposure_after` that carries no other open position.
NO_EXPOSURE = "none"
TEST_PREFIX = "TEST"
_SIDE = {"buy": 1, "sell": -1}


def received_approve(until_ts) -> str:
    """The reply to the first press: what it did, and the exact deadline."""
    return (f"Approve received — nothing decided yet. Confirm before "
            f"{local_time(until_ts, seconds=True)}.")


def _paper(test: bool) -> str:
    return "PAPER · TEST" if test else "PAPER"


def _head(sig_label: str, state: str, test: bool) -> str:
    return f"{_paper(test)} · {sig_label} · {state}"


def signal_reason(side: int, close) -> str:
    """The `reason` of a fiche born from an EMA cross."""
    sens = "above" if side == 1 else "below"
    return (f"EMA {EMA_FAST} crossed {sens} EMA {EMA_SLOW} · 1h close "
            f"{fmt_int(close)}")


def test_reason(close) -> str:
    return f"{TEST_PREFIX} — injected signal · last 1h close {fmt_int(close)}"


# -- 1 · the signal card (the approval service renders it) -------------------

def target_of(proposee: dict) -> tuple:
    """`(target price, target in R)` of a fiche, or `(None, None)` when its
    driver version has no take profit."""
    lu = CIBLE.match(str(proposee.get("objective", "")))
    return (D(lu.group("px")), D(lu.group("r"))) if lu else (None, None)


def _decision_lines(proposee: dict) -> tuple:
    """WHAT THE DECISION NEEDS, IN ORDER (Vincent, 2026-09-23): market and
    side with the notional, what the stop costs, what the target pays with
    the ratio, the deadline. The model comes after, and says nothing twice.
    """
    side = _SIDE[proposee["side"]]
    fill = D(str(proposee["limit_px"]))
    quantite = D(str(proposee["quantity"]))
    cible, cible_r = target_of(proposee)
    lignes = [
        f"{MARKET} · {SIDES[side]} · {fmt_size(quantite)} BTC ≈ "
        f"{fmt_int(D(str(proposee['notional_estimate'])))} $",
        f"Risk: {MINUS}{D(proposee['risk_to_stop']):.2f} $ · 1 R · "
        f"{PAPER_STOP} {fmt_int(stop_price(fill, side))}",
    ]
    if cible is not None:
        gain = usd(quantite * abs(cible - fill))
        lignes.append(f"Take Profit: {fmt_int(cible)} · +{gain:.2f} $ · "
                      f"{cible_r.normalize()} R · Risk/Reward "
                      f"1:{cible_r.normalize()}")
    lignes.append(f"Expires: {local_time(parse_utc(proposee['not_after']))}")
    return lignes, cible, cible_r


def card(proposee: dict, *, note: str = None) -> str:
    """The card of a paper fiche, from its sealed fields only."""
    test = str(proposee["reason"]).startswith(TEST_PREFIX)
    numero = signal_number(proposee["intention_id"])
    lignes, cible, _r = _decision_lines(proposee)
    lignes = [f"{_paper(test)} · {label(numero)} · approval required"] + lignes
    expo = str(proposee["exposure_after"])
    if not expo.startswith(NO_EXPOSURE):
        #: L'EXPOSITION D'ABORD, AVANT LA DÉCISION (Vincent, 2026-09-23) :
        #: une fiche peut arriver alors qu'une position paper est ouverte.
        lignes.append(f"Already open: {expo}")
    sortie = (f"the take profit, the {PAPER_STOP}, or an opposite EMA cross"
              if cible is not None else str(proposee["objective"]))
    lignes += [
        "",
        ESTIMATE.format(entry=fmt_int(D(str(proposee["limit_px"]))),
                        cible=", target" if cible is not None else ""),
        f"Why now: {proposee['reason']}",
        f"Exit: {sortie}",
        PLANNED,
        f"Strategy {DISPLAY}",
    ]
    if note:
        lignes += ["", note]
    return "\n".join(lignes)


def confirmation(proposee: dict, *, until_ts=None) -> str:
    """THE SECOND SCREEN DOES NOT REPEAT THE CARD (Vincent, 2026-09-23):
    what is being confirmed, in one line, and the exact deadline of the
    60 s window — the whole fiche is one screen up, unchanged."""
    test = str(proposee["reason"]).startswith(TEST_PREFIX)
    numero = signal_number(proposee["intention_id"])
    lignes, _cible, _r = _decision_lines(proposee)
    limite = (f"before {local_time(until_ts, seconds=True)}"
              if until_ts is not None else f"within {CONFIRM_S} s")
    return "\n".join([
        f"{_paper(test)} · {label(numero)} · confirm",
        #: LES SEULES LIGNES DE DÉCISION, sans l'échéance de la fiche : le
        #: délai qui compte ici est celui de la confirmation.
        *lignes[:-1],
        "",
        "Nothing has been decided yet. The first press wrote nothing.",
        f"Press Confirm {limite}, or the approval lapses and the card comes "
        f"back.",
    ])


def decided(proposee: dict, *, approved: bool, durable: bool, at_ts=None) -> str:
    """THE DECIDED SCREEN SEPARATES THE ESTIMATE FROM THE POSITION (Vincent,
    2026-09-23): it states the decision, says where the final values come
    from, and keeps the signal's prices named as estimates."""
    test = str(proposee["reason"]).startswith(TEST_PREFIX)
    numero = signal_number(proposee["intention_id"])
    side = _SIDE[proposee["side"]]
    fill = D(str(proposee["limit_px"]))
    cible, _r = target_of(proposee)
    quand = f" {local_time(at_ts, seconds=True)}" if at_ts is not None else ""
    estime = (f"Estimated at signal time: entry {fmt_int(fill)} · "
              f"{PAPER_STOP} {fmt_int(stop_price(fill, side))}"
              + (f" · target {fmt_int(cible)}" if cible is not None else ""))
    if not durable:
        tete, suite = "Decision recorded", [NOT_DURABLE]
    elif approved:
        tete = f"✓ Approved{quand}"
        suite = [OPENS]
    else:
        tete = f"✗ Rejected{quand}"
        suite = ["No position opened. The outcome is still simulated from "
                 "signal time."]
    return "\n".join([f"{_paper(test)} · {label(numero)} · "
                      f"{MARKET} {SIDES[side]}", tete] + suite + [estime])


def card_note_expired(ts) -> str:
    return f"⌛ Expired {local_time(ts)}"


def card_note_invalidated(ts) -> str:
    return f"⊘ Invalidated {local_time(ts)}"


# -- 2 to 8 · the event messages (the pilot sends them) ------------------------

def opened(sig: dict, *, next_decision_ts: int) -> str:
    rec = sig["recorded"]
    side = sig["side"]
    signe = "+" if side == 1 else MINUS
    lignes = [
        _head(sig["label"], "Open", sig["source"] == "test"),
        "Paper position opened.",
        f"Entry: {fmt_int(rec['fill'])} · mark {fmt_int(rec['start_price'])} "
        f"{signe} 0.04 %",
        f"Paper stop: {fmt_int(rec['stop'])} · {stop_sign_text(side)} · "
        f"{MINUS}{D(rec['stop_loss_gross']):.2f} $ · 1 R",
    ]
    if rec.get("target") is not None:
        cible_r = D(rec["target_r"])
        lignes += [
            f"Take Profit: {fmt_int(rec['target'])} · "
            f"{target_sign_text(side, cible_r)} · "
            f"+{D(rec['target_gain_gross']):.2f} $ · {cible_r.normalize()} R",
            f"Risk/Reward: 1:{cible_r.normalize()}",
        ]
    lignes += [
        f"Size: {fmt_size(rec['size'])} BTC ≈ {fmt_int(rec['notional'])} $",
        PLANNED,
        f"Next decision: {local_time(next_decision_ts)}",
    ]
    return "\n".join(lignes)


def _held(seconds: int) -> str:
    if seconds < 3600:
        return f"{max(1, round(seconds / 60))} min"
    return f"{round(seconds / 3600)} h"


#: What closed a trade, in plain words.
CAUSES = {TARGET: "Take Profit reached at", STOP: "Paper stop hit at",
          "exit rule": "Closed on an opposite EMA cross at"}


def closed(sig: dict, *, follower: "dict | None") -> str:
    rec = sig["recorded"]
    issue = "Won" if sig.get("result") == WON else "Lost"
    tete = _head(sig["label"], f"{issue} · {rec['exit_kind']}",
                 sig["source"] == "test")
    premiere = f"{CAUSES[rec['exit_kind']]} {fmt_int(rec['exit'])}"
    if rec["net"] is None:
        net = "Net pending: fee rate or funding not yet recorded"
    else:
        net = (f"Net {fmt_r(rec['r'])} · {fmt_usd(rec['net'])} after fees and "
               f"funding · held {_held(rec['held_s'])}")
    if follower is not None:
        suite = f"Flat. A {SIDES[follower['side']]} signal follows."
    else:
        suite = "Flat until the next EMA cross."
    if rec["exit_kind"] == TARGET and rec.get("target_gain_gross"):
        suite = (f"Planned +{D(rec['target_gain_gross']):.2f} $ at the target, "
                 f"before costs. " + suite)
    return "\n".join([tete, premiere, net, suite])


def rejected_prompt(sig: dict) -> str:
    return "\n".join([
        _head(sig["label"], "Rejected", sig["source"] == "test"),
        "Rejected. Reason (optional) — it never changes the strategy or its "
        "simulated outcome."])


def rejected_with_reason(sig_label: str, reason: str, *, test: bool) -> str:
    return "\n".join([_head(sig_label, "Rejected", test),
                      f"Rejected · reason: {reason}. Outcome still simulated "
                      f"from signal time."])


def reason_keyboard(nonce: str) -> dict:
    boutons = [{"text": motif, "callback_data": f"m:{nonce}:{k}"}
               for k, motif in enumerate(REASONS)]
    return {"inline_keyboard": [boutons[i:i + 2] for i in range(0, len(boutons), 2)]}


def expired(sig: dict) -> str:
    return "\n".join([
        _head(sig["label"], "Expired", sig["source"] == "test"),
        f"Expired at {local_time(sig['decided_at'])}. Outcome still simulated "
        f"from signal time."])


def invalidated(sig: dict) -> str:
    return "\n".join([
        _head(sig["label"], "Invalidated", sig["source"] == "test"),
        "Invalidated: the opposite cross came before a decision. No position "
        "opened."])


def status_unknown(*, streak: int, positions: list, next_attempt_ts: int) -> str:
    if positions:
        noms = ", ".join(p["label"] for p in positions)
        tete = f"PAPER · {noms} · Status unknown"
        corps = f"Position and {PAPER_STOP} kept, nothing changed."
    else:
        tete = "PAPER · system · Status unknown"
        corps = "No new signal until data returns."
    return "\n".join([tete, f"No closed candle for {streak} decisions. {corps} "
                            f"Next attempt {local_time(next_attempt_ts)}."])


def paused(*, reason: str) -> str:
    return "\n".join([
        "PAPER · system · paused",
        f"System paused: {reason}. No proposal, no simulation until the "
        f"maintainer repairs it. Positions are neither evaluated nor closed."])
