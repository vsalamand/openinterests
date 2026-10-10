"""THE MOMENTUM TESTNET CAMPAIGN — open only by Vincent's GO, on this code.

Vincent, 2026-10-02: no Testnet order before his GO on this campaign; no
Mainnet order and no automatic switch. The gate reuses the canary's pieces,
never a second set of them:

- THE CIRCUIT BREAKER of the execution journal is armed by default; only
  the operator command (`scripts/machine/probe_unblock.py`) disarms it, in
  the name of the strategy and of the campaign the GO names. The trader
  reads it; it never disarms anything.
- THE GO is a closed-field file naming the campaign, the network (Testnet
  only), the account, the digest of the code that runs and its window. A
  module changed under an unchanged GO runs code nobody authorized.
- THE WITHDRAWAL GATE (`prelive.PreLiveGate`) is replayed when the
  campaign opens: the agent key must be refused a withdrawal (permission),
  or the trader arms the breaker and opens nothing.

Pure except `modules_digest`, which reads the source files.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from openinterests.research.machine.execution import ExecutionRefusal
from openinterests.research.machine.l4.canary_plan import _instant
from openinterests.research.machine.l4.canary_plan import modules_digest as machine_digest

from . import telegram as tg

GO_FIELDS = ("campaign", "network", "account", "modules_sha256", "not_before", "not_after")
NETWORK = "testnet"
_HERE = Path(__file__).resolve().parent
#: THE MOMENTUM MODULES THAT DECIDE AN ORDER, on top of the execution layer — and the
#: indicators the detection computes (Vincent, 2026-10-08: the RSI's defect sat outside the
#: GO's digest; a change to it now closes a campaign like any module that decides an order).
MODULES = ("testnet.py", "trader.py", "campaign.py", "intention.py", "follow.py",
           "record.py", "telegram.py", "indicators.py")


#: THE COMMON CIRCUIT'S MODULES THAT DECIDE AN ORDER (execution mandate lot 4, review finding 9): a
#: recommendation's levels, size base and direction come from them — a change closes a campaign
RESEARCH_MODULES = ("recommendations.py", "recommendations_telegram.py", "activations.py",
                    "strategies/engine.py", "strategies/composer.py", "strategies/evaluate.py")


def modules_digest() -> dict:
    """The digest of every module that decides an order, read NOW."""
    out = dict(machine_digest())
    for name in MODULES:
        out[f"momentum_breakout/{name}"] = hashlib.sha256(
            (_HERE / name).read_bytes()).hexdigest()
    for name in RESEARCH_MODULES:
        out[name] = hashlib.sha256((_HERE.parent / name).read_bytes()).hexdigest()
    return out


def read_go(path, *, account: str, now_s: float, digest=None) -> dict:
    """The GO, checked against the account, the code and the instant; a
    refusal otherwise. `digest` defaults to the code read now."""
    path = Path(path)
    try:
        go = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ExecutionRefusal(f"no readable GO at {path} ({type(exc).__name__})") from None
    if not isinstance(go, dict) or set(go) != set(GO_FIELDS):
        raise ExecutionRefusal(
            f"the GO names {sorted(go) if isinstance(go, dict) else go!r} instead of "
            f"{sorted(GO_FIELDS)} — a field too many is an authority nobody read")
    if go["network"] != NETWORK:
        raise ExecutionRefusal("the GO names another network than Testnet — no order")
    if not isinstance(go["campaign"], str) or not go["campaign"].strip():
        raise ExecutionRefusal("the GO names no campaign")
    if go["account"] != account:
        raise ExecutionRefusal("the GO names another account than the trader's — no order")
    if go["modules_sha256"] != (digest if digest is not None else modules_digest()):
        raise ExecutionRefusal("the GO authorizes another code than the one running")
    start, end = _instant(go["not_before"]), _instant(go["not_after"])
    if start is None or end is None or not start < end:
        raise ExecutionRefusal("the GO's window is unreadable or empty")
    if not start <= now_s <= end:
        raise ExecutionRefusal("the GO is outside its window — no new order")
    return go


def disarmed_for(lines: list, campaign: str) -> "tuple[bool, str]":
    """Is the journal's circuit breaker disarmed by the operator, for THIS
    strategy and campaign? `(True, "")` or `(False, why)`."""
    toggles = [l for l in lines if l.get("event") in ("block", "unblock")]
    if not toggles or toggles[-1].get("event") != "unblock":
        return False, "the circuit breaker is armed — the operator has not opened the campaign"
    last = toggles[-1]
    if (last.get("candidate"), last.get("run")) != (tg.STRATEGY_ID, campaign):
        return False, ("the last disarming names another strategy or campaign than the GO's "
                       "— it is never recycled")
    return True, ""
