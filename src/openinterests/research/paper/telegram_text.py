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
#: THE PLANNED SIDE OF A TRADE, IN ONE LINE (Vincent, 2026-09-23): the
#: figures of a card are before costs, and they move at the confirmation.
#: Every result, itself, counts fees, funding and slippage.
CARD_FOOT = "Prices and size update at Confirm. Amounts are before costs."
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


def _titre(test: bool, sig_label: str, prefixe: str = "") -> str:
    """The identity line: what happened, what this is, and which signal.

    ONE BOLD RUN PER LINE: two adjacent bold fragments separated by a thin
    dot read as a stutter on a phone.
    """
    corps = (prefixe + " · " if prefixe else "") + (
        "PAPER · TEST " + sig_label if test else "PAPER " + sig_label)
    return ("🧪 " + _b(corps)) if test else _b(corps)


def _marche(side: int, strategie: bool = False) -> str:
    return (f"{MARKET} · {SIDES[side]}"
            + (f" · EMA {EMA_FAST}/{EMA_SLOW} (1h)" if strategie else ""))


def _etat(glyphe: str, etat: str, sig_label: str, test: bool,
          quand: str = "") -> str:
    """The first line of an event message: what happened, then which signal."""
    return glyphe + " " + _titre(
        test, sig_label, prefixe=etat + ((" " + quand) if quand else ""))


def _montant(valeur, *, signe=True) -> str:
    """A money amount as the product prints it everywhere else."""
    return fmt_usd(valeur) if signe else f"{D(valeur):.2f} $"


# -- 1 · the signal card (the approval service renders it) -------------------

def target_of(proposee: dict) -> tuple:
    """`(target price, target in R)` of a fiche, or `(None, None)` when its
    driver version has no take profit."""
    lu = CIBLE.match(str(proposee.get("objective", "")))
    return (D(lu.group("px")), D(lu.group("r"))) if lu else (None, None)


def _puces(proposee: dict) -> list:
    """The plan, one bullet per figure — read on a phone, in plain text
    (Vincent, 2026-09-23): no code block, no monospace, no badge."""
    side = _SIDE[proposee["side"]]
    fill = D(str(proposee["limit_px"]))
    quantite = D(str(proposee["quantity"]))
    risque = D(proposee["risk_to_stop"])
    cible, cible_r = target_of(proposee)
    puces = [f"• Estimated entry: {fmt_int(fill)}",
             f"• Paper stop: {fmt_int(stop_price(fill, side))} · "
             f"{MINUS}{risque:.2f} $ (1 R)"]
    if cible is not None:
        gain = usd(quantite * abs(cible - fill))
        puces.append(f"• Take profit: {fmt_int(cible)} · +{gain:.2f} $ "
                     f"({cible_r.normalize()} R)")
    puces.append(f"• Size: {fmt_size(quantite)} BTC (about "
                 f"{fmt_int(D(str(proposee['notional_estimate'])))} $)")
    if cible is not None:
        puces.append(f"• Risk/reward: 1:{cible_r.normalize()}")
    return puces


def card(proposee: dict, *, note: str = None) -> str:
    """The card of a paper fiche, from its sealed fields only."""
    side = _SIDE[proposee["side"]]
    test = str(proposee["reason"]).startswith(TEST_PREFIX)
    numero = label(signal_number(proposee["intention_id"]))
    cible, _r = target_of(proposee)
    lignes = ([note, ""] if note else []) + [
        _titre(test, numero), _marche(side, strategie=True), "",
        *[esc(p) for p in _puces(proposee)], ""]
    expo = str(proposee["exposure_after"])
    if not expo.startswith(NO_EXPOSURE):
        #: L'EXPOSITION AVANT LA DÉCISION (Vincent, 2026-09-23) : une fiche
        #: peut arriver alors qu'une position paper est ouverte.
        lignes += [f"⚠️ {esc(expo)}.", ""]
    sortie = ("take profit, paper stop, or an opposite EMA cross"
              if cible is not None else str(proposee["objective"]))
    lignes += [
        f"Signal: {esc(proposee['reason'])}",
        f"Exit: {esc(sortie)}",
        "",
        f"⏰ Approve by {_b(local_time(parse_utc(proposee['not_after'])))}.",
        esc(CARD_FOOT),
    ]
    return "\n".join(lignes)


def confirmation(proposee: dict, *, until_ts=None) -> str:
    """THE SECOND SCREEN DOES NOT REPEAT THE CARD (Vincent, 2026-09-23): what
    this decision costs and pays, the exposure it adds to, and the exact
    second the 60 s window closes."""
    side = _SIDE[proposee["side"]]
    test = str(proposee["reason"]).startswith(TEST_PREFIX)
    numero = label(signal_number(proposee["intention_id"]))
    fill = D(str(proposee["limit_px"]))
    quantite = D(str(proposee["quantity"]))
    cible, cible_r = target_of(proposee)
    puces = [f"• Planned loss at stop: {MINUS}{D(proposee['risk_to_stop']):.2f} $ "
             f"(1 R)"]
    if cible is not None:
        gain = usd(quantite * abs(cible - fill))
        puces.append(f"• Planned gain at target: +{gain:.2f} $ "
                     f"({cible_r.normalize()} R)")
    lignes = [_titre(test, numero, prefixe="Confirm"),
              _marche(side), "", *[esc(p) for p in puces]]
    expo = str(proposee["exposure_after"])
    if not expo.startswith(NO_EXPOSURE):
        lignes += ["", f"⚠️ {esc(expo)}."]
    limite = (local_time(until_ts, seconds=True) if until_ts is not None
              else f"{CONFIRM_S} s")
    lignes += ["", f"⏰ Confirm by {_b(limite)}.",
               esc(f"No position has opened for {numero}. Final prices and "
                   f"size update when you confirm.")]
    return "\n".join(lignes)


def decided(proposee: dict, *, approved: bool, durable: bool, at_ts=None) -> str:
    """THE ACKNOWLEDGEMENT IS SHORT AND TRUE (Vincent, 2026-09-23): an
    approval is not an open position, and the screen says so."""
    test = str(proposee["reason"]).startswith(TEST_PREFIX)
    numero = label(signal_number(proposee["intention_id"]))
    quand = f" {local_time(at_ts, seconds=True)}" if at_ts is not None else ""
    if not durable:
        return (_etat("⚠️", "Decision recorded", numero, test, quand.strip())
                + "\n" + esc(NOT_DURABLE))
    if approved:
        return (_etat("✅", "Approved", numero, test, quand.strip()) + "\n"
                + esc("Opening at the next run. No position is open for "
                      + numero + " yet."))
    return (_etat("❌", "Rejected", numero, test, quand.strip()) + "\n"
            + esc("No position opened. The outcome is still simulated from "
                  "signal time."))


def card_note_expired(ts) -> str:
    return f"⌛ {_b('Expired ' + local_time(ts))}"


def card_note_invalidated(ts) -> str:
    return f"🚫 {_b('Invalidated ' + local_time(ts))}"


# -- 2 to 8 · the event messages (the pilot sends them) ------------------------

def _exposition(risque, others) -> "str | None":
    """The modelled loss at every paper stop, this position included."""
    autres = list(others)
    if not autres:
        return None
    total = sum((D(o["risk"]) for o in autres), D(risque))
    stops = "both stops" if len(autres) == 1 else "all stops"
    return f"• Modelled loss at {stops}: {MINUS}{total:.2f} $"


def opened(sig: dict, *, next_decision_ts: int, others=()) -> str:
    rec = sig["recorded"]
    side = sig["side"]
    signe = "+" if side == 1 else MINUS
    puces = [f"• Entry: {fmt_int(rec['fill'])}",
             f"• Paper stop: {fmt_int(rec['stop'])} · planned "
             f"{MINUS}{D(rec['stop_loss_gross']):.2f} $ (1 R)"]
    if rec.get("target") is not None:
        cible_r = D(rec["target_r"])
        puces.append(f"• Take profit: {fmt_int(rec['target'])} · planned "
                     f"+{D(rec['target_gain_gross']):.2f} $ "
                     f"({cible_r.normalize()} R)")
    puces.append(f"• Size: {fmt_size(rec['size'])} BTC (about "
                 f"{fmt_int(rec['notional'])} $)")
    expo = _exposition(rec["stop_loss_gross"], others)
    if expo:
        puces.append(expo)
    return "\n".join([
        _etat("✅", "Position open", sig["label"], sig["source"] == "test"),
        _marche(side), "", *[esc(p) for p in puces], "",
        esc(f"Simulated fill from the mark {fmt_int(rec['start_price'])} "
            f"({signe}0.04 %). No order rests on the exchange."),
        f"Next check: {_b(local_time(next_decision_ts))}.",
        esc("Final P&L includes fees, funding and slippage."),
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
    puces = [f"• Exit: {fmt_int(rec['exit'])} · {CAUSES[rec['exit_kind']]}"]
    if rec["net"] is None:
        puces.append("• Net: pending — the fee rate or the funding is not "
                     "recorded yet")
    else:
        puces.append(f"• Net: {fmt_usd(rec['net'])} ({fmt_r(rec['r'])}) after "
                     f"fees, funding and slippage")
    puces.append(f"• Held: {_held(rec['held_s'])}")
    if rec["exit_kind"] == TARGET and rec.get("target_gain_gross"):
        puces.append(f"• Planned at the target: "
                     f"+{D(rec['target_gain_gross']):.2f} $ before costs")
    restent = ", ".join(f"{s['label']} {SIDES[s['side']]}" for s in others)
    if restent:
        suite = f"Still open: {restent}."
        if follower is not None:
            suite += f" A {SIDES[follower['side']]} signal follows."
    elif follower is not None:
        suite = f"Flat. A {SIDES[follower['side']]} signal follows."
    else:
        suite = "Flat until the next EMA cross."
    tete = (f"{'Won' if gagne else 'Lost'} "
            f"{fmt_r(rec['r']) if rec['net'] is not None else ''}".strip()
            + f" · {CAUSES[rec['exit_kind']]}")
    return "\n".join([
        _etat("✅" if gagne else "❌", tete, sig["label"],
              sig["source"] == "test"),
        _marche(sig["side"]), "", *[esc(p) for p in puces], "", esc(suite)])


def rejected_prompt(sig: dict) -> str:
    return "\n".join([
        _etat("❌", "Rejected", sig["label"], sig["source"] == "test"),
        esc("Why? (optional) — it never changes the strategy or its "
            "simulated outcome.")])


def rejected_with_reason(sig_label: str, reason: str, *, test: bool) -> str:
    return "\n".join([
        _etat("❌", "Rejected", sig_label, test),
        esc(f"Reason: {reason}."),
        esc("The outcome is still simulated from signal time.")])


def reason_keyboard(nonce: str) -> dict:
    boutons = [{"text": motif, "callback_data": f"m:{nonce}:{k}"}
               for k, motif in enumerate(REASONS)]
    return {"inline_keyboard": [boutons[i:i + 2] for i in range(0, len(boutons), 2)]}


def expired(sig: dict) -> str:
    return "\n".join([
        _etat("⌛", "Expired", sig["label"], sig["source"] == "test",
              local_time(sig["decided_at"])),
        esc("No position opened. The outcome is still simulated from signal "
            "time.")])


def invalidated(sig: dict) -> str:
    return "\n".join([
        _etat("🚫", "Invalidated", sig["label"], sig["source"] == "test"),
        esc("The opposite cross came before a decision. No position "
            "opened.")])


def status_unknown(*, streak: int, positions: list, next_attempt_ts: int) -> str:
    if positions:
        noms = ", ".join(p["label"] for p in positions)
        tete = "⚠️ " + _b("Status unknown · PAPER " + noms)
        corps = f"Position and {PAPER_STOP} kept, nothing changed."
    else:
        tete = "⚠️ " + _b("Status unknown · PAPER")
        corps = "No new signal until data returns."
    return "\n".join([tete, esc(f"No closed candle for {streak} decisions. "
                                f"{corps}"),
                       f"Next attempt {_b(local_time(next_attempt_ts))}."])


def paused(*, reason: str) -> str:
    return "\n".join([
        "⛔ " + _b("System paused · PAPER"),
        esc(f"{reason}."),
        "No proposal and no simulation until the maintainer repairs it. "
        "Positions are neither evaluated nor closed."])
