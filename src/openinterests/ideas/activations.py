"""THE ACTIVATION REGISTER, READ (activation mandate §2.1): one append-only file,
`<root>/strategies/activations.jsonl`, written by the strategies store when Vincent activates
or deactivates a strategy in the Builder. Read here — outside the strategies package — so
that an engine may obey it without importing a strategy document (tests/test_strategies_guard)."""
from __future__ import annotations

import json
from pathlib import Path

PATH = Path("strategies") / "activations.jsonl"


def entries(root) -> list:
    p = Path(root) / PATH
    return [json.loads(x) for x in p.read_text().splitlines() if x.strip()] if p.exists() else []


ACTIVE, OBSERVED = "active", "observed"
#: THE REGISTER ALONE SAYS WHAT IS IN SERVICE, Momentum's included (timeframe mandate §5, lot 6): its v6
#: activation is the register's first line, written « in service before the register » when the register began
#: (2026-10-10); the constant that stood for it before any entry is gone — an empty register, nothing in service.


def _replay(root) -> dict:
    """THREE STATES, EXCLUSIVE (swing product mandate, lot 3): {strategy: (state, version, since)} — a
    strategy absent is inactive. « activate » puts a version in service (an observation ends), « deactivate »
    takes it out, « observe » puts an inactive one under observation, « unobserve » ends it."""
    out = {}
    for e in entries(root):
        s, ev = e["strategy"], e["event"]
        if ev == "activate":
            out[s] = (ACTIVE, e["version"], e.get("at"))
        elif ev == "observe":
            out[s] = (OBSERVED, e["version"], e.get("at"))
        elif ev == "unobserve":
            if out.get(s, (None,))[0] == OBSERVED:
                out.pop(s)
        else:                                            # « deactivate », and any event not known: out of service
            out.pop(s, None)
    return out


def not_in_service(root, strategy: "dict | None") -> "str | None":
    """WHY NO NEW ORDER (Vincent, 2026-10-15, after Ttttt v4 was deactivated with five Testnet proposals still
    open): one rule for every strategy, Momentum's included — an order is made only for the version the register
    has in service (`running`, with what was in service before it). A strategy absent from it, another version in
    service, or a version that cannot be established (no id, no version, an unreadable register): the reason;
    None only for the version in service."""
    s = strategy or {}
    ident, version = s.get("id"), s.get("version")
    try:
        version = int(version)
    except (TypeError, ValueError):
        version = None
    if not ident or version is None:
        return "the strategy's version cannot be established"
    try:
        live = running(root)
    except Exception:                                    # noqa: BLE001 — a register unread establishes nothing
        return "the strategy's version cannot be established"
    if live.get(ident) != version:
        return f"{s.get('name') or ident} v{version} is not in service any more"
    return None


def running(root) -> dict:
    """{strategy: active version}, replayed. An observed version is never here: this is what the order path
    reads."""
    return {k: v for k, (st, v, _) in _replay(root).items() if st == ACTIVE}


def states(root) -> dict:
    """{strategy: "active" | "observed"}, replayed; a strategy absent is inactive."""
    return {k: st for k, (st, _, _) in _replay(root).items()}


def observed(root) -> dict:
    """{strategy: observed version}, replayed."""
    return {k: v for k, (st, v, _) in _replay(root).items() if st == OBSERVED}


def observation(root, ident: str) -> "dict | None":
    """{version, since} of the observation of `ident` under way, or None."""
    st, v, at = _replay(root).get(ident, (None, None, None))
    return {"version": v, "since": at} if st == OBSERVED else None


#: THE DIRECTIONS THE COMMON ORDER CIRCUIT CAN CONFIRM (execution mandate §2, decision 4): longs;
#: shorts once their lot is delivered. A strategy whose direction is not here is never executed.
DIRECTIONS = ("long", "short")


def direction_of(doc: dict) -> "str | None":
    """A rules document's direction, read from its file's own fields (never importing the strategies
    package, which no order path imports): its composition's, or Momentum's structure plan (long);
    None for a document that issues no plan (a watch, an alert)."""
    r = doc.get("result") or {}
    if r.get("composition"):
        return r["composition"].get("direction")
    if r.get("kind") == "plan:4h-structure-long":
        return "long"
    return None


def undeclared(root) -> list:
    """The ACTIVE strategies whose direction the circuit cannot confirm: [(id, direction)] — and any the register should
    never hold (plan A6, lot 8): a simple strategy (`"simple"`: it gives ideas, never orders) or another account's than
    the operator's (`"another account's"`). Read from the register and the strategies' own files only."""
    import json
    out = []
    for ident, v in sorted(running(root).items()):
        try:
            doc = json.loads((Path(root) / "strategies" / ident / f"v{v}.json").read_text())
            identity = Path(root) / "strategies" / ident / "strategy.json"
            #: AN IDENTITY WITHOUT ITS FIELD, OR NONE (a version exported before identities), IS THE OPERATOR'S
            who = (json.loads(identity.read_text()).get("owner") if identity.exists() else None) or "user"
        except (OSError, ValueError, AttributeError):
            #: ABSENT OR UNREADABLE, Momentum's included (review before the Testnet GO, 2026-10-10):
            #: a strategy the circuit cannot read is one it cannot vouch for
            out.append((ident, "unreadable"))
            continue
        if who != "user":
            out.append((ident, "another account's"))
            continue
        if ((doc.get("result") or {}).get("composition") or {}).get("form") == "simple":
            out.append((ident, "simple"))
            continue
        d = direction_of(doc)
        if d is not None and d not in DIRECTIONS:
            out.append((ident, d))
    return out
