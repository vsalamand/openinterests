"""THE TESTNET TRADER'S WATCH — what an operator must know when it is stopped.

Vincent, 2026-10-02: the Testnet agent key lives in /run for a campaign and
is gone after a reboot of the VPS; the trader then stays stopped. The stops
and the Target sale rest on Testnet and keep working; the reconciliation
and the messages wait for the trader. This watch runs every
minute WITHOUT any key: it reads the trader's state file, and when the
trader stopped answering it reads the Testnet account publicly — positions
and resting orders — and says, once per stop of the trader, what is held and
whether a stop protects it, then once more when the trader runs again.

Pure but for `run`, which reads, sends and remembers.
"""
from __future__ import annotations

import hashlib
import json
import os
from decimal import Decimal
from pathlib import Path

from openinterests.research.paper.model import local_time
from openinterests.research.paper.telegram_text import _b, esc

from . import trader as T
from .testnet import qty_text


def _said() -> str:
    """« Testnet » or « Mainnet »: the circuit's network, as the pages and the messages say it (Mainnet readiness
    plan, M1)."""
    from openinterests.research.momentum_breakout import network
    return network.label(network.current())


def _shown() -> "str | None":
    """« Testnet » on Testnet, None on Mainnet: Mainnet is never named (Vincent, 2026-10-19)."""
    from openinterests.research.momentum_breakout import network
    return network.shown()


def _where() -> str:
    """Where an order goes, in a sentence: « Testnet », or « Hyperliquid » on Mainnet."""
    from openinterests.research.momentum_breakout import network
    return network.where()


def _pre() -> str:
    """« Testnet » before a noun on Testnet, nothing on Mainnet."""
    from openinterests.research.momentum_breakout import network
    return network.prefix()

D = Decimal
WATCH = "watch.json"


def protection(state: dict, orders: list) -> list:
    """Per contract held on Testnet: `{coin, held, stops: [(trigger, size)],
    sales: [(price, size)]}` from the public `clearinghouseState` and
    `frontendOpenOrders` of the account."""
    out = []
    for p in state.get("assetPositions", []):
        coin, held = p["position"]["coin"], D(str(p["position"]["szi"]))
        if not held:
            continue
        mine = [o for o in orders if o.get("coin") == coin and o.get("reduceOnly")]
        out.append({"coin": coin, "held": held,
                    "stops": [(D(str(o["triggerPx"])), D(str(o["sz"]))) for o in mine
                              if o.get("isTrigger")],
                    "sales": [(D(str(o["limitPx"])), D(str(o["sz"]))) for o in mine
                              if not o.get("isTrigger")]})
    return out


def _line(p: dict) -> str:
    covered = sum((s for _, s in p["stops"]), D(0))
    stops = " · ".join(f"stop at {t} for {qty_text(s)}" for t, s in p["stops"])
    sales = " · ".join(f"Target sale at {px} for {qty_text(s)}" for px, s in p["sales"])
    if covered >= abs(p["held"]):
        state = "protected: " + stops
    elif p["stops"]:
        state = f"⚠️ PARTLY protected ({qty_text(covered)} of {qty_text(abs(p['held']))}): " + stops
    else:
        state = "⚠️ NOT protected: no stop resting"
    return f"{p['coin']} {qty_text(p['held'])} held — {state}" + (f" · {sales}" if sales else "")


def stopped_text(since_ms: int, held: "list | None") -> str:
    lines = ["⚠️ " + _b(f"{_shown()} trader stopped" if _shown() else "Trader stopped")
             + esc(f" · since {local_time(since_ms // 1000, seconds=True)}")]
    if held is None:
        lines.append(esc("The exchange could not be read: the protection is not checked."))
    elif not held:
        lines.append(esc("No position held."))
    else:
        lines += [esc(_line(p)) for p in held]
        lines.append(esc("The stops and the Target sale stay on the exchange; the messages "
                         "wait for the trader."))
    lines.append(esc("To resume: put the key back in /run, then start the trader."))
    return "\n".join(lines)


def resumed_text() -> str:
    return _b(f"{_shown()} trader running again" if _shown() else "Trader running again") + esc(" · it reconciles and resumes the follow.")


def run(root, *, read, send, now_ms: int) -> "str | None":
    """One look: the message sent, or None. `read(body)` is Testnet's public
    info; `send(text)` Telegram. The trader never ran: nothing."""
    p = T.paths(root)
    try:
        state = json.loads(p["state"].read_text())
    except (OSError, ValueError):
        return None
    mine = p["dir"] / WATCH
    try:
        memory = json.loads(mine.read_text())
    except (OSError, ValueError):
        memory = {}
    stale = now_ms - int(state.get("at_ms", 0)) > T.FRESH_MS
    text = None
    if not stale:
        if memory.get("stopped"):
            text = resumed_text()
        memory = {}
    else:
        try:
            held = protection(read({"type": "clearinghouseState", "user": state["account"]}),
                              read({"type": "frontendOpenOrders", "user": state["account"]}))
        except Exception:                               # noqa: BLE001
            held = None
        seen = hashlib.sha256(json.dumps(
            None if held is None else [_line(x) for x in held]).encode()).hexdigest()
        if memory.get("stopped") != state["at_ms"] or memory.get("seen") != seen:
            text = stopped_text(int(state["at_ms"]), held)
        memory = {"stopped": state["at_ms"], "seen": seen}
    #: NOTED BEFORE IT IS SENT is not wanted here: an alert lost to a crash is
    #: sent again at the next look, a minute later — a repeat is harmless.
    if text is not None:
        send(text)
    tmp = mine.with_name(WATCH + ".tmp")
    tmp.write_text(json.dumps(memory))
    os.replace(tmp, mine)
    return text
