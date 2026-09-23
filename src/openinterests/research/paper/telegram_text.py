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
from html import escape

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
OPENS = ("Opening at the next run — the Open message carries the final "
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
#: The direction, as one sober glyph — no colour exists in a Telegram text.
FLECHES = {1: "▲", -1: "▼"}
#: The two sentences about the recalculation, folded in the card's details.
RECALCULATED = ("Entry, stop, target and size are recalculated from the mark "
                "when you confirm.")
RECALCULATED_NO_TARGET = ("Entry, stop and size are recalculated from the "
                          "mark when you confirm.")
TEST_PREFIX = "TEST"
_SIDE = {"buy": 1, "sell": -1}


def received_approve(until_ts) -> str:
    """The reply to the first press: what it did, and the exact deadline."""
    return (f"Approve received — nothing decided yet. Confirm before "
            f"{local_time(until_ts, seconds=True)}.")


def _paper(test: bool) -> str:
    return "PAPER · TEST" if test else "PAPER"


def signal_reason(side: int, close) -> str:
    """The `reason` of a fiche born from an EMA cross."""
    sens = "above" if side == 1 else "below"
    return (f"EMA {EMA_FAST} crossed {sens} EMA {EMA_SLOW} · 1h close "
            f"{fmt_int(close)}")


def test_reason(close) -> str:
    return f"{TEST_PREFIX} — injected signal · last 1h close {fmt_int(close)}"


# -- the shapes the design is made of ------------------------------------------

def esc(valeur) -> str:
    """Any interpolated value, safe in an HTML message. Telegram refuses a
    message whose `<` is not escaped, and the message never arrives."""
    return escape(str(valeur), quote=False)


def _b(texte) -> str:
    return f"<b>{esc(texte)}</b>"


def _notes(montants, rs) -> list:
    """The money column of a ticket, aligned on its own width: −9.99 $ and
    +19.97 $ must end on the same character, or the eye reads two scales."""
    large = max(len(m) for m in montants)
    return [f"{m:>{large}}  {r}" for m, r in zip(montants, rs)]


def _ticket(lignes) -> str:
    """THE NUMBERS, ALIGNED. A proportional font cannot line up a price
    under a price; a monospace block can, and it is what makes a trading
    card readable at a glance on a phone (Vincent, 2026-09-23)."""
    valeurs = max(len(v) for _n, v, _c in lignes)
    corps = "\n".join(
        (f"{nom:<7}{valeur:>{valeurs}}  {note}").rstrip()
        for nom, valeur, note in lignes)
    return f"<pre>{esc(corps)}</pre>"


def _details(lignes) -> str:
    """The model, folded away: one tap opens it, and the decision above it
    stays short."""
    return ("<blockquote expandable>"
            + "\n".join(esc(l) for l in lignes) + "</blockquote>")


def _etat(glyphe: str, etat: str, sig_label: str, test: bool,
          quand: str = "") -> str:
    """The first line of every event message: what happened, then where."""
    return (f"{glyphe} {_b(etat + (' ' + quand if quand else ''))} · "
            f"{_paper(test)} · {esc(sig_label)}")


# -- 1 · the signal card (the approval service renders it) -------------------

def target_of(proposee: dict) -> tuple:
    """`(target price, target in R)` of a fiche, or `(None, None)` when its
    driver version has no take profit."""
    lu = CIBLE.match(str(proposee.get("objective", "")))
    return (D(lu.group("px")), D(lu.group("r"))) if lu else (None, None)


def _plan(proposee: dict) -> str:
    """Entry, stop and target of a fiche, aligned."""
    side = _SIDE[proposee["side"]]
    fill = D(str(proposee["limit_px"]))
    quantite = D(str(proposee["quantity"]))
    cible, cible_r = target_of(proposee)
    risque = D(proposee["risk_to_stop"])
    montants, rs = [f"{MINUS}{risque:.2f} $"], ["1 R"]
    if cible is not None:
        gain = usd(quantite * abs(cible - fill))
        montants.append(f"+{gain:.2f} $")
        rs.append(f"{cible_r.normalize()} R")
    notes = _notes(montants, rs)
    lignes = [("Entry", fmt_int(fill), ""),
              ("Stop", fmt_int(stop_price(fill, side)), notes[0])]
    if cible is not None:
        lignes.append(("Target", fmt_int(cible), notes[1]))
    return _ticket(lignes)


def card(proposee: dict, *, note: str = None) -> str:
    """The card of a paper fiche, from its sealed fields only.

    THE DECISION FIRST, THE MODEL FOLDED (Vincent, 2026-09-23): side and
    market, the plan as a ticket, what it risks and pays, the deadline —
    and everything about the model behind one tap.
    """
    side = _SIDE[proposee["side"]]
    test = str(proposee["reason"]).startswith(TEST_PREFIX)
    numero = signal_number(proposee["intention_id"])
    quantite = D(str(proposee["quantity"]))
    cible, cible_r = target_of(proposee)
    lignes = []
    if note:
        lignes.append(note)
    lignes += [
        f"{FLECHES[side]} {_b(SIDES[side] + ' ' + MARKET)}",
        f"{_paper(test)} · {esc(label(numero))} · "
        f"{esc(fmt_size(quantite))} BTC ≈ "
        f"{esc(fmt_int(D(str(proposee['notional_estimate']))))} $",
        _plan(proposee),
    ]
    if cible is not None:
        lignes.append(f"{_b('1:' + str(cible_r.normalize()))} risk/reward · "
                      f"decide before "
                      f"{_b(local_time(parse_utc(proposee['not_after'])))}")
    else:
        lignes.append(f"Decide before "
                      f"{_b(local_time(parse_utc(proposee['not_after'])))}")
    expo = str(proposee["exposure_after"])
    if not expo.startswith(NO_EXPOSURE):
        #: L'EXPOSITION D'ABORD, AVANT LA DÉCISION (Vincent, 2026-09-23) :
        #: une fiche peut arriver alors qu'une position paper est ouverte.
        lignes.append(f"Already open: {esc(expo)}")
    sortie = (f"the take profit, the {PAPER_STOP}, or an opposite EMA cross"
              if cible is not None else str(proposee["objective"]))
    lignes.append(_details([
        f"Why now: {proposee['reason']}",
        f"Exit: {sortie}",
        RECALCULATED if cible is not None else RECALCULATED_NO_TARGET,
        PLANNED,
        f"Strategy: {DISPLAY} · paper simulation, no order, no capital",
    ]))
    return "\n".join(lignes)


def confirmation(proposee: dict, *, until_ts=None) -> str:
    """THE SECOND SCREEN DOES NOT REPEAT THE CARD (Vincent, 2026-09-23):
    what is being confirmed, in two lines, and the exact second the 60 s
    window closes."""
    side = _SIDE[proposee["side"]]
    test = str(proposee["reason"]).startswith(TEST_PREFIX)
    numero = signal_number(proposee["intention_id"])
    fill = D(str(proposee["limit_px"]))
    quantite = D(str(proposee["quantity"]))
    cible, cible_r = target_of(proposee)
    risque = f"{MINUS}{D(proposee['risk_to_stop']):.2f} $"
    chiffres = [f"risk {_b(risque)}"]
    if cible is not None:
        gain = usd(quantite * abs(cible - fill))
        chiffres.append(f"target +{gain:.2f} $ · 1:{cible_r.normalize()}")
    limite = (local_time(until_ts, seconds=True) if until_ts is not None
              else f"{CONFIRM_S} s")
    return "\n".join([
        f"{FLECHES[side]} {_b('Confirm ' + SIDES[side] + ' ' + MARKET)}",
        f"{_paper(test)} · {esc(label(numero))} · " + " · ".join(chiffres),
        "",
        "Nothing is decided yet — the first press wrote nothing.",
        f"Press {_b('Confirm before ' + limite)}, or the card comes back.",
    ])


def decided(proposee: dict, *, approved: bool, durable: bool, at_ts=None) -> str:
    """THE DECIDED SCREEN SEPARATES THE ESTIMATE FROM THE POSITION (Vincent,
    2026-09-23): the decision, where the final values come from, and the
    signal's prices folded away, named as estimates."""
    test = str(proposee["reason"]).startswith(TEST_PREFIX)
    numero = signal_number(proposee["intention_id"])
    side = _SIDE[proposee["side"]]
    fill = D(str(proposee["limit_px"]))
    cible, _r = target_of(proposee)
    quand = local_time(at_ts, seconds=True) if at_ts is not None else ""
    estime = (f"Estimated at signal time: entry {fmt_int(fill)} · "
              f"{PAPER_STOP} {fmt_int(stop_price(fill, side))}"
              + (f" · target {fmt_int(cible)}" if cible is not None else ""))
    if not durable:
        tete, suite = _etat("⚠", "Decision recorded", label(numero), test), NOT_DURABLE
    elif approved:
        tete = _etat("✓", "Approved", label(numero), test, quand)
        suite = OPENS
    else:
        tete = _etat("✗", "Rejected", label(numero), test, quand)
        suite = ("No position opened. The outcome is still simulated from "
                 "signal time.")
    return "\n".join([tete,
                       f"{FLECHES[side]} {esc(SIDES[side])} {esc(MARKET)}",
                       "", esc(suite), _details([estime])])


def card_note_expired(ts) -> str:
    return f"⌛ {_b('Expired ' + local_time(ts))}"


def card_note_invalidated(ts) -> str:
    return f"⊘ {_b('Invalidated ' + local_time(ts))}"


# -- 2 to 8 · the event messages (the pilot sends them) ------------------------

def opened(sig: dict, *, next_decision_ts: int) -> str:
    rec = sig["recorded"]
    side = sig["side"]
    signe = "+" if side == 1 else MINUS
    montants, rs = [f"{MINUS}{D(rec['stop_loss_gross']):.2f} $"], ["1 R"]
    ratio = ""
    if rec.get("target") is not None:
        cible_r = D(rec["target_r"])
        montants.append(f"+{D(rec['target_gain_gross']):.2f} $")
        rs.append(f"{cible_r.normalize()} R")
        ratio = f"1:{cible_r.normalize()} risk/reward · "
    notes = _notes(montants, rs)
    lignes = [("Entry", fmt_int(rec["fill"]), ""),
              ("Stop", fmt_int(rec["stop"]), notes[0])]
    if rec.get("target") is not None:
        lignes.append(("Target", fmt_int(rec["target"]), notes[1]))
    return "\n".join([
        _etat("●", f"Open {SIDES[side]} {MARKET}", sig["label"],
              sig["source"] == "test"),
        _ticket(lignes),
        f"{ratio}{esc(fmt_size(rec['size']))} BTC ≈ "
        f"{esc(fmt_int(rec['notional']))} $",
        f"Simulated fill from the mark {esc(fmt_int(rec['start_price']))} "
        f"{signe}0.04 % · next decision "
        f"{_b(local_time(next_decision_ts))}",
        _details([stop_sign_text(side) + " for the paper stop"
                  + (f" · {target_sign_text(side, D(rec['target_r']))} for the "
                     f"take profit" if rec.get("target") is not None else ""),
                  PLANNED,
                  "Nothing rests on the exchange: this is a simulation."]),
    ])


def _held(seconds: int) -> str:
    if seconds < 3600:
        return f"{max(1, round(seconds / 60))} min"
    return f"{round(seconds / 3600)} h"


#: What closed a trade, in plain words.
CAUSES = {TARGET: "take profit", STOP: PAPER_STOP,
          "exit rule": "opposite EMA cross"}


def closed(sig: dict, *, follower: "dict | None", others=()) -> str:
    """A CLOSE SPEAKS FOR ITS OWN POSITION, NOT FOR THE BOOK (Vincent,
    2026-09-23): « Flat until the next EMA cross » while another paper
    position was open said the opposite of what was true. `others` are the
    paper positions still open at that instant; when there is one, the
    message names it instead of claiming to be flat.
    """
    rec = sig["recorded"]
    gagne = sig.get("result") == WON
    lignes = [("Exit", fmt_int(rec["exit"]), CAUSES[rec["exit_kind"]])]
    if rec["net"] is None:
        lignes.append(("Net", "pending", "fee rate or funding not recorded"))
        resume = "Net pending: the fee rate or the funding is not recorded yet."
    else:
        lignes.append(("Net", fmt_usd(rec["net"]), "after costs"))
        resume = ""
    lignes.append(("Held", _held(rec["held_s"]), ""))
    restent = ", ".join(f"{esc(s['label'])} {SIDES[s['side']]}" for s in others)
    if restent:
        suite = f"Still open: {restent}."
        if follower is not None:
            suite += f" A {SIDES[follower['side']]} signal follows."
    elif follower is not None:
        suite = f"Flat. A {SIDES[follower['side']]} signal follows."
    else:
        suite = "Flat until the next EMA cross."
    if rec["exit_kind"] == TARGET and rec.get("target_gain_gross"):
        suite = (f"Planned +{D(rec['target_gain_gross']):.2f} $ at the target, "
                 f"before costs. " + suite)
    corps = [_etat("✓" if gagne else "✗",
                   f"{'Won' if gagne else 'Lost'} "
                   f"{fmt_r(rec['r']) if rec['net'] is not None else ''}".strip()
                   + f" · {CAUSES[rec['exit_kind']]}",
                   sig["label"], sig["source"] == "test"),
             _ticket(lignes), esc(suite)]
    if resume:
        corps.append(esc(resume))
    return "\n".join(corps)


def rejected_prompt(sig: dict) -> str:
    return "\n".join([
        _etat("✗", "Rejected", sig["label"], sig["source"] == "test"),
        "Why? (optional) — it never changes the strategy or its simulated "
        "outcome."])


def rejected_with_reason(sig_label: str, reason: str, *, test: bool) -> str:
    return "\n".join([
        _etat("✗", "Rejected", sig_label, test),
        f"Reason: {esc(reason)}.",
        "The outcome is still simulated from signal time."])


def reason_keyboard(nonce: str) -> dict:
    boutons = [{"text": motif, "callback_data": f"m:{nonce}:{k}"}
               for k, motif in enumerate(REASONS)]
    return {"inline_keyboard": [boutons[i:i + 2] for i in range(0, len(boutons), 2)]}


def expired(sig: dict) -> str:
    return "\n".join([
        _etat("⌛", "Expired", sig["label"], sig["source"] == "test",
              local_time(sig["decided_at"])),
        "No position opened. The outcome is still simulated from signal time."])


def invalidated(sig: dict) -> str:
    return "\n".join([
        _etat("⊘", "Invalidated", sig["label"], sig["source"] == "test"),
        "The opposite cross came before a decision. No position opened."])


def status_unknown(*, streak: int, positions: list, next_attempt_ts: int) -> str:
    if positions:
        noms = ", ".join(p["label"] for p in positions)
        tete = f"⚠ {_b('Status unknown')} · PAPER · {esc(noms)}"
        corps = f"Position and {PAPER_STOP} kept, nothing changed."
    else:
        tete = f"⚠ {_b('Status unknown')} · PAPER · system"
        corps = "No new signal until data returns."
    return "\n".join([tete, esc(f"No closed candle for {streak} decisions. "
                                f"{corps}"),
                       f"Next attempt {_b(local_time(next_attempt_ts))}."])


def paused(*, reason: str) -> str:
    return "\n".join([
        f"⛔ {_b('System paused')} · PAPER · system",
        esc(f"{reason}."),
        "No proposal and no simulation until the maintainer repairs it. "
        "Positions are neither evaluated nor closed."])
