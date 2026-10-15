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
#: BEFORE ANY ACTIVATION, the version in service is Momentum's v6 (activation mandate §2.1): the register's
#: absence means exactly that, never « nothing runs ». One definition, the store's and the circuit's.
IN_SERVICE_BEFORE_THE_REGISTER = {"momentum-breakout-swing": 6}


def _replay(root, before: dict) -> dict:
    """THREE STATES, EXCLUSIVE (swing product mandate, lot 3): {strategy: (state, version, since)} — a
    strategy absent is inactive. « activate » puts a version in service (an observation ends), « deactivate »
    takes it out, « observe » puts an inactive one under observation, « unobserve » ends it."""
    es = entries(root)
    if not es:
        return {k: (ACTIVE, v, None) for k, v in before.items()}
    out = {}
    for e in es:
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
        live = running(root, before=IN_SERVICE_BEFORE_THE_REGISTER)
    except Exception:                                    # noqa: BLE001 — a register unread establishes nothing
        return "the strategy's version cannot be established"
    if live.get(ident) != version:
        return f"{s.get('name') or ident} v{version} is not in service any more"
    return None


def running(root, *, before: dict) -> dict:
    """{strategy: active version}, replayed; `before`, what was in service before any entry. An observed
    version is never here: this is what the order path reads."""
    return {k: v for k, (st, v, _) in _replay(root, before).items() if st == ACTIVE}


def states(root, *, before: dict) -> dict:
    """{strategy: "active" | "observed"}, replayed; a strategy absent is inactive."""
    return {k: st for k, (st, _, _) in _replay(root, before).items()}


def observed(root) -> dict:
    """{strategy: observed version}, replayed."""
    return {k: v for k, (st, v, _) in _replay(root, {}).items() if st == OBSERVED}


def observation(root, ident: str) -> "dict | None":
    """{version, since} of the observation of `ident` under way, or None."""
    st, v, at = _replay(root, {}).get(ident, (None, None, None))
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


def undeclared(root, *, before: dict) -> list:
    """The ACTIVE strategies whose direction the circuit cannot confirm: [(id, direction)]."""
    import json
    out = []
    for ident, v in sorted(running(root, before=before).items()):
        try:
            doc = json.loads((Path(root) / "strategies" / ident / f"v{v}.json").read_text())
        except (OSError, ValueError):
            #: ABSENT OR UNREADABLE, Momentum's included (review before the Testnet GO, 2026-10-10):
            #: a strategy the circuit cannot read is one it cannot vouch for
            out.append((ident, "unreadable"))
            continue
        d = direction_of(doc)
        if d is not None and d not in DIRECTIONS:
            out.append((ident, d))
    return out
