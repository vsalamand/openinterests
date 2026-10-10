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


#: THE ORDER PATH'S ENTRY POINTS (review before the Testnet GO, 2026-10-10: a hand-written list missed
#: `strategies/template.py` and `momentum_breakout/targets.py`, which set prices). The GO's digest
#: covers their WHOLE IMPORT CLOSURE inside the `openinterests` package — imports inside functions
#: included — computed from the source, never listed by hand: any module they can reach closes a
#: campaign when it changes.
ORDER_PATH = ("research/momentum_breakout/trader.py", "research/momentum_breakout/testnet.py",
              "research/momentum_breakout/campaign.py", "research/momentum_breakout/notify.py",
              "research/momentum_breakout/web_decide.py", "research/recommendations.py",
              "research/recommendations_telegram.py", "research/activations.py",
              "research/strategies/engine.py", "research/machine/l4/service.py")
_PACKAGE = _HERE.parents[1]                                # src/openinterests


def _imported(path: Path, node, base: Path) -> list:
    import ast
    out = []
    if isinstance(node, ast.ImportFrom):
        if node.level:
            root = path.parent
            for _ in range(node.level - 1):
                root = root.parent
            parts = node.module.split(".") if node.module else []
        elif (node.module or "").startswith("openinterests."):
            root, parts = base, node.module.split(".")[1:]
        else:
            return out
        target = root.joinpath(*parts) if parts else root
        if target.with_suffix(".py").is_file():
            out.append(target.with_suffix(".py"))
        elif target.is_dir():
            if (target / "__init__.py").is_file():
                out.append(target / "__init__.py")
            out += [target / f"{a.name}.py" for a in node.names if (target / f"{a.name}.py").is_file()]
    elif isinstance(node, ast.Import):
        for a in node.names:
            if a.name.startswith("openinterests."):
                t = base.joinpath(*a.name.split(".")[1:])
                if t.with_suffix(".py").is_file():
                    out.append(t.with_suffix(".py"))
                elif (t / "__init__.py").is_file():
                    out.append(t / "__init__.py")
    return out


def order_path_closure(base: "Path | None" = None) -> list:
    """Every module of the package the order path can import, by its path under `openinterests/`."""
    import ast
    base = Path(base) if base is not None else _PACKAGE
    seen, todo = set(), [base / r for r in ORDER_PATH]
    while todo:
        f = todo.pop()
        if f in seen or not f.is_file():
            continue
        seen.add(f)
        for node in ast.walk(ast.parse(f.read_text(encoding="utf-8"))):
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                todo += _imported(f, node, base)
    return sorted(str(p.relative_to(base)) for p in seen)


_CLOSURES: dict = {}


def closure_digest(base: "Path | None" = None) -> dict:
    """The closure's files and their digests. The LIST is computed once per process and base; the
    CONTENTS are hashed at every call: a file changed — an import added included — changes the digest."""
    base = Path(base) if base is not None else _PACKAGE
    if base not in _CLOSURES:
        _CLOSURES[base] = order_path_closure(base)
    return {name: hashlib.sha256((base / name).read_bytes()).hexdigest() for name in _CLOSURES[base]}


def modules_digest() -> dict:
    """The digest of every module that decides an order, read NOW: the machine layer, and the order
    path's whole import closure."""
    out = dict(machine_digest())
    out.update(closure_digest())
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
