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

from .engine import stop_price
from .model import (DISPLAY, EMA_FAST, EMA_SLOW, MARKET, MINUS, REASONS,
                    SIDES, D, fmt_int, fmt_r, fmt_size, fmt_usd, label,
                    local_time, parse_utc, signal_number, stop_sign_text)

RECALCULATED = ("Recalculated at confirmation: entry, size, stop and risk "
                "from the mark at that moment.")
CONFIRM_NOTE = ("Confirm within 60 s. A decision is final. Entry, size, stop "
                "and risk are recalculated from the mark at confirmation.")
TEST_PREFIX = "TEST"
_SIDE = {"buy": 1, "sell": -1}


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

def card(proposee: dict, *, note: str = None) -> str:
    """The card of a paper fiche, from its sealed fields only."""
    side = _SIDE[proposee["side"]]
    test = str(proposee["reason"]).startswith(TEST_PREFIX)
    numero = signal_number(proposee["intention_id"])
    fill = D(str(proposee["limit_px"]))
    lignes = [
        f"{_paper(test)} · {DISPLAY} · {label(numero)}",
        f"{MARKET} · {SIDES[side]} · {local_time(parse_utc(proposee['not_before']))}",
        "",
        f"Signal: {proposee['reason']}",
        f"Estimated entry: {fmt_int(fill)} · simulated fill",
        f"Size: {fmt_size(D(str(proposee['quantity'])))} BTC ≈ "
        f"{fmt_int(D(str(proposee['notional_estimate'])))} $",
        f"Modelled risk: {MINUS}{D(proposee['risk_to_stop']):.2f} $ · 1 R",
        f"Stop loss: {fmt_int(stop_price(fill, side))} · {stop_sign_text(side)}",
        f"Exit rule: {proposee['objective']}",
        f"Expires: {local_time(parse_utc(proposee['not_after']))}",
        "",
        RECALCULATED,
    ]
    if note:
        lignes += ["", note]
    return "\n".join(lignes)


def confirmation(proposee: dict) -> str:
    return card(proposee, note=CONFIRM_NOTE)


def decided(proposee: dict, *, approved: bool, durable: bool, at_ts=None) -> str:
    quand = f" {local_time(at_ts)}" if at_ts is not None else ""
    if not durable:
        note = "Decision recorded, not yet established as durable."
    elif approved:
        note = f"✓ Approved · confirmed{quand}"
    else:
        note = f"✗ Rejected{quand}"
    return card(proposee, note=note)


def alert(proposee: dict) -> str:
    """The pop-up at Confirm: facts of the registry, under 200 characters."""
    side = _SIDE[proposee["side"]]
    fill = D(str(proposee["limit_px"]))
    return (f"PAPER · {label(signal_number(proposee['intention_id']))} · BTC "
            f"{SIDES[side]} · est. entry {fmt_int(fill)} · stop "
            f"{fmt_int(stop_price(fill, side))} · risk 10 $")


def card_note_expired(ts) -> str:
    return f"⌛ Expired {local_time(ts)}"


def card_note_invalidated(ts) -> str:
    return f"⊘ Invalidated {local_time(ts)}"


# -- 2 to 8 · the event messages (the pilot sends them) ------------------------

def opened(sig: dict, *, next_decision_ts: int) -> str:
    rec = sig["recorded"]
    side = sig["side"]
    signe = "+" if side == 1 else MINUS
    return "\n".join([
        _head(sig["label"], "Open · Stop active", sig["source"] == "test"),
        "Paper position opened.",
        f"Entry: {fmt_int(rec['fill'])} · mark {fmt_int(rec['start_price'])} "
        f"{signe} 0.04 %",
        f"Size: {fmt_size(rec['size'])} BTC ≈ {fmt_int(rec['notional'])} $",
        f"Stop: {fmt_int(rec['stop'])} · {stop_sign_text(side)} · active",
        f"Stop loss: {MINUS}{D(rec['stop_loss_gross']):.2f} $ · 1 R",
        f"Next decision: {local_time(next_decision_ts)}",
    ])


def _held(seconds: int) -> str:
    if seconds < 3600:
        return f"{max(1, round(seconds / 60))} min"
    return f"{round(seconds / 3600)} h"


def closed(sig: dict, *, follower: "dict | None") -> str:
    rec = sig["recorded"]
    stop = rec["exit_kind"] == "stop"
    tete = _head(sig["label"], "Closed · " + ("stop" if stop else "exit rule"),
                 sig["source"] == "test")
    premiere = (f"Stop hit at {fmt_int(rec['exit'])}" if stop else
                f"Closed — opposite EMA cross at {fmt_int(rec['exit'])}")
    if rec["net"] is None:
        net = "Net pending: fee rate or funding not yet recorded"
    else:
        net = (f"Net {fmt_r(rec['r'])} · {fmt_usd(rec['net'])} after fees and "
               f"funding · held {_held(rec['held_s'])}")
    if follower is not None:
        suite = f"Flat. A {SIDES[follower['side']]} signal follows."
    else:
        suite = "Flat until the next EMA cross."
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
        corps = "Position and stop kept, nothing changed."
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
