"""RECOMMENDATIONS, READ (activation mandate §2.3, lot 3): the records the document engine
writes under `<root>/recommendations/`, read here — outside the strategies package — for the
Screener, their pages and their Telegram card. A recommendation is not an order: nothing here
builds one, and its card carries no button."""
from __future__ import annotations

import json
import re
from decimal import Decimal as D
from pathlib import Path

DIR = "recommendations"
CLOSES = "closes.jsonl"


def last_pass(root) -> "dict | None":
    """THE ENGINE'S LAST PASS THAT JUDGED A STRATEGY IN SERVICE (timeframe mandate §5, lot 6: /scan answers it, the
    detection's scans retired): its close record, read as written (`strategies.engine`); None before any."""
    p = Path(root) / DIR / CLOSES
    try:
        lines = p.read_text().splitlines()
    except OSError:
        return None
    for x in reversed(lines):
        try:
            e = json.loads(x)
        except ValueError:
            continue
        if e.get("status") == "done" and e.get("strategies"):
            return e
    return None
SENT = "telegram-sent.json"


SCHEMA = "strategy-recommendation/1"


def read(root) -> list:
    """The records only: any other file in the folder (a sent state, a list state) is not one."""
    d = Path(root) / DIR
    out = []
    for p in sorted(d.glob("*.json")) if d.exists() else []:
        try:
            r = json.loads(p.read_text())
        except ValueError:
            continue
        if isinstance(r, dict) and r.get("schema") == SCHEMA:
            out.append(r)
    return out


def open_ones(root, now_ms: int) -> list:
    return sorted((r for r in read(root) if r["status"] == "open" and r["valid_until_ms"] > now_ms),
                  key=lambda r: r["issued_at"], reverse=True)


def page_name(r: dict) -> str:
    return "rec-" + re.sub(r"[^A-Za-z0-9._-]", "-", r["id"]) + ".html"


def rr(r: dict) -> "D | None":
    w, s, t = D(r["entry"]["worst_entry"]), D(r["stop"]), D(r["target"]["price"])
    return None if w == s else (abs(t - w) / abs(w - s)).quantize(D("0.1"))


EVENTS = ".events.jsonl"


def events_path(root, rec_id: str) -> Path:
    """WHAT THE ACCOUNT DID WITH A RECORD — approved, filled, cancelled, its entry chosen —, kept under its address (plan
    A2, lot L2): a recommendation is proposed to every follower, its events are one account's; a manual trade's are
    beside its record."""
    from openinterests.account.files import mine
    return mine(root) / DIR / f"{rec_id}{EVENTS}"


def note(root, rec_id: str, event: dict) -> None:
    """AN EXECUTION EVENT, appended — never a rewrite of the record (review 2026-10-10): the engine
    alone rewrites `<id>.json`; the circuit writes `<id>.events.jsonl`, one line each."""
    import fcntl
    p = events_path(root, rec_id)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        f.write(json.dumps(event, sort_keys=True, default=str) + "\n")
        f.flush()


def events_of(root, rec_id: str) -> list:
    p = events_path(root, rec_id)
    out = []
    for line in p.read_text().splitlines() if p.exists() else []:
        try:
            out.append(json.loads(line))
        except ValueError:
            continue
    return out


def filled(root, rec_id: str) -> bool:
    return any(e.get("kind") == "filled" for e in events_of(root, rec_id))


#: THE WAITS (Mainnet readiness plan, M3, lot P3): a configuration that waits for its trigger, its record in the same
#: schema, kept APART — `recommendations/waiting/<id>.json`, status « waiting » then « ended » — so that no reader of the
#: recommendations takes it for one
WAITING = "waiting"


#: CANCEL (Mainnet readiness plan, M3): an authorisation revoked by its owner — before the trigger nothing is sent, after
#: the placing the order resting is cancelled, verified; written once in the record's events (one writer, appended)
REVOKED = "revoked"


#: THIS TRADE'S PRICE, SET ON ITS PAGE (Mainnet readiness plan, M3, lot P4): the Entry sheet's « Use » — within the
#: plan's bounds, checked where it is written and again where the sheet is sealed; the latest one holds
ENTRY_PRICE = "entry_price"


def entry_price(root, rec_id: str) -> "D | None":
    got = [e for e in events_of(root, rec_id) if e.get("kind") == ENTRY_PRICE]
    return D(str(got[-1]["price"])) if got else None


#: THE ENTRY CHOSEN AT THE TRADE (Builder cadrage 42, § 1): Market, or one of the limits the engine priced
#: (`entry_options`) — written beside the recommendation before Approve, its price at the contract's step
ENTRY_CHOICE = "entry_choice"
MARKET = "Market"


def choice(events) -> "dict | None":
    """The last entry chosen on its page, or None: the recommendation's own entry."""
    got = [e for e in events if e.get("kind") == ENTRY_CHOICE]
    return got[-1] if got else None


def chosen(r: dict, events=()) -> dict:
    """THE RECORD AT THE ENTRY CHOSEN AT THE TRADE (Builder cadrage 42): a limit chosen is a limit resting from Confirm —
    `order` `{"kind": "limit", "price", "level": {"words"}}`, the name of its condition with it — and its Target the one
    the choice was priced with (a Target in R from that limit; a level's unchanged); Market, or no choice, the record as
    it is. Only an entry at once is chosen so: a wait's or a strategy's own limit keeps its path."""
    c = choice(events)
    if c is None or c.get("name") == MARKET or r.get("waiting") or r.get("order"):
        return r
    #: A MANUAL TRADE'S TARGET IS A PRICE, FIXED WHEN ITS ENTRY CHANGES (manual trade process mandate §1.3)
    target = r["target"] if r.get("origin") == MANUAL \
        else dict(r["target"], price=str(c.get("target") or r["target"]["price"]))
    return dict(r, order={"kind": "limit", "price": str(c["price"]), "level": {"words": c["name"]}, "chosen": True},
                target=target)


#: AN ORDER ON THE BOOK MODIFIED (manual trade mandate §0decies, lot B2): written by the trader once the exchange holds
#: the new limit and its stop — the latest one holds, for every reader of the plan
ORDER_MODIFIED = "order_modified"


def modified(r: dict, events=()) -> dict:
    """THE RECORD AT ITS LAST MODIFICATION ON THE BOOK, or as it is: its limit's price, its stop, its Target."""
    got = [e for e in events if e.get("kind") == ORDER_MODIFIED]
    if not got:
        return r
    m = got[-1]
    out = dict(r, stop=str(m["stop"]), target=dict(r["target"], price=str(m["target"])))
    if r.get("order") and m.get("price") is not None:
        out["order"] = dict(r["order"], price=str(m["price"]))
    return out


def revoke(root, rec_id: str, *, why: str = "cancelled by you", at_ms: int) -> None:
    if not revoked(root, rec_id):
        note(root, rec_id, {"kind": REVOKED, "why": why, "at_ms": at_ms})


def revoked(root, rec_id: str) -> "str | None":
    return next((e.get("why") or "cancelled" for e in events_of(root, rec_id) if e.get("kind") == REVOKED), None)


#: A MANUAL TRADE (manual trade process mandate §1.1): its record's origin and its folder, kept apart as a wait's is
MANUAL = "manual"


def manual_dir(root) -> Path:
    """THE ACCOUNT'S MANUAL TRADES AND THEIR DRAFTS, under its address (plan A2, lot L2)."""
    from openinterests.account.files import mine
    return mine(root) / DIR / MANUAL


def path_of(root, rec_id: str) -> Path:
    """A record's file: the recommendation's, or — none — a manual trade's, or the wait's, each kept apart."""
    p = Path(root) / DIR / f"{rec_id}.json"
    if p.exists():
        return p
    m = manual_dir(root) / f"{rec_id}.json"
    return m if m.exists() else Path(root) / DIR / WAITING / f"{rec_id}.json"


def waiting(root) -> list:
    d = Path(root) / DIR / WAITING
    return [json.loads(p.read_text()) for p in sorted(d.glob("*.json"))] if d.exists() else []


def write_waiting(root, r: dict) -> None:
    import os
    d = Path(root) / DIR / WAITING
    d.mkdir(parents=True, exist_ok=True)
    tmp = d / f".{r['id']}.tmp"
    tmp.write_text(json.dumps(r, sort_keys=True, indent=1) + "\n")
    os.replace(tmp, d / f"{r['id']}.json")


def authorised(root, approval_dir, r: dict) -> "str | None":
    """THE AUTHORISATION OF A WAIT, or None: its last proposal approved, and neither invalidated nor expired —
    sent and consumed included (it was authorised). Unread, never proposed, no folder: None — UNKNOWN IS NEVER
    AUTHORISED (nothing is sent on it)."""
    if approval_dir is None:
        return None
    from openinterests.notify import recommendations as rt
    from openinterests.execution.l4 import registry
    from openinterests.execution.l4.lifecycle import EXPIREE, INVALIDEE, PROPOSEE
    from openinterests.execution import trader
    try:
        lines = registry.read(Path(approval_dir) / rt.INTENTIONS)
        decisions = registry.read(Path(approval_dir) / trader.DECISIONS)
        if lines["verdict"] != registry.INTACT or decisions["verdict"] != registry.INTACT:
            return None
        tries = [l for l in lines["lines"] if l.get("event") == PROPOSEE and rt.is_recommendation(l)
                 and rt.rec_id_of(l) == r["id"]]
        if not tries:
            return None
        last = tries[-1]["intention_id"]
        if not any(d.get("intention_id") == last and d.get("event") == "approuvée" for d in decisions["lines"]):
            return None
        if any(l.get("intention_id") == last and l.get("event") in (INVALIDEE, EXPIREE) for l in lines["lines"]):
            return None
        if revoked(root, r["id"]):
            return None
        return last
    except Exception:                                   # noqa: BLE001 — unread: never authorised
        return None


def outstanding(root, approval_dir, r: dict, *, now_ms: int) -> bool:
    """STILL TO DECIDE OR IN FLIGHT (timeframe mandate §3.4: one open recommendation at a time per configuration):
    its last attempt has not ended — the attempts' rule of « Again » (`recommendations_telegram.again_refusal`), read
    on the approval's registers and the trader's log. Declined, approved and never executed, filled, expired: ended.
    No approval folder, a register unread, never proposed: outstanding — unknown is never « ended »."""
    if approval_dir is None:
        return True
    from openinterests.notify import recommendations as rt
    from openinterests.execution.l4 import registry
    from openinterests.execution.l4.lifecycle import PROPOSEE
    from openinterests.execution import trader
    try:
        lines = registry.read(Path(approval_dir) / rt.INTENTIONS)
        decisions = registry.read(Path(approval_dir) / trader.DECISIONS)
        if lines["verdict"] != registry.INTACT or decisions["verdict"] not in (registry.INTACT, registry.ABSENT):
            return True
        tries = [l for l in lines["lines"] if l.get("event") == PROPOSEE and rt.is_recommendation(l)
                 and rt.rec_id_of(l) == r["id"]]
        if not tries:
            return True
        last = tries[-1]["intention_id"]
        decided = next((d["event"] for d in reversed(decisions["lines"]) if d.get("intention_id") == last
                        and d.get("event") in ("approuvée", "refusée")), None)
        trades = registry.read(trader.paths(root)["trades"]).get("lines") or ()
        return rt.again_refusal(r, events_of(root, r["id"]), decided=decided, trades=trades, now_ms=now_ms,
                                attempt=last) in (rt.TO_DECIDE, rt.IN_FLIGHT)
    except Exception:                                   # noqa: BLE001 — unread: outstanding
        return True


def as_plan(r: dict, now_ms: "int | None" = None, events=(), attempt: "str | None" = None) -> dict:
    """THE RECOMMENDATION IN THE PLAN SHAPE the proven Testnet circuit reads (execution mandate §3.1,
    plan of lots 2–5): built from the record at each read, never stored — no plan fiche is written
    or read for a recommendation. Its fields mean what the plan's do: the buy limit is the worst
    entry, the reference capital the size base, `risk_fraction` the strategy's risk per plan."""
    #: THE ENTRY CHOSEN AT THE TRADE (Builder cadrage 42): its limit and its Target, for the circuit as for its page
    r = modified(chosen(r, events), events)
    #: A WAIT (M3) is open as a recommendation is, until the wait ends; an ended wait is closed
    open_ = r["status"] in ("open", WAITING) and (now_ms is None or r["valid_until_ms"] > now_ms)
    worst = r["entry"]["worst_entry"]
    ref = r["entry"].get("reference_price") or None            # « » when the engine had none
    fill = next((e for e in reversed(list(events)) if e.get("kind") == "filled"), None)
    #: A MANUAL TRADE (mandate §1.1, §1.2): no strategy and no fraction — its size base and its risk are the Profile's,
    #: read where its figures are computed (`profile.attach`) and again at the send
    manual = r.get("origin") == MANUAL
    risk = {} if manual else r["risk"]
    return {
        "plan_id": r["id"], "instrument": r["instrument"], "direction": r["direction"],
        "status": "active" if open_ else "closed",
        "entry_window": {"state": "open" if open_ else "expired before entry",
                         "level": ref, "max_price": worst,
                         "max_basis": r["entry"].get("how", "")},
        "initial_stop": r["stop"],
        #: A MANUAL TRADE WITHOUT A TARGET (framing 74, lot 4A): none — never a price made up; a strategy's always has one
        "target": {"price": r["target"]["price"], "kind": r["target"]["kind"]} if r.get("target") else None,
        "reference_capital_usd": None if manual else str(risk["base_amount"]),
        **({"origin": MANUAL} if manual else {"risk_fraction": str(risk["per_plan"])}),
        #: A MANUAL LIMIT RESTS WHERE IT IS SET, ONE CROSSING THE PRICE ACCEPTED (A3): no entry zone bounds it
        **({"manual_limit": True} if manual and r.get("order") else {}),
        #: ITS RISK FORCED FOR THIS TRADE (capital contract R6 §2.2), written in its record at Approve
        **({"forced_risk_usd": str(r["forced_risk_usd"])} if manual and r.get("forced_risk_usd") else {}),
        #: ITS SIZE TYPED FOR THIS TRADE (Vincent, 2026-11-19), its risk forced at each quote (`sizing.size_at`)
        **({"forced_qty": str(r["forced_qty"])} if manual and r.get("forced_qty") else {}),
        #: ITS LEVERAGE CHOSEN FOR THIS TRADE (Vincent, 2026-11-10), at most the margin rule's (`margin.choose`)
        **({"forced_leverage": int(r["forced_leverage"])} if manual and r.get("forced_leverage") else {}),
        #: THE ORDER BORN FROM AN IDEA ENDS WITH IT (framing 61 §5.2): its idea's validity end, recorded in its origin at
        #: « Use this plan » and never after; none for a free trade or an origin from before the rule
        #: AND ITS ORIGINAL LEVELS, ITS CLOSE AND ITS NETWORK: what judges it dead before the send (§5.3, `idea_dead`)
        **({"idea_end_ms": int(r["idea"]["valid_until_ms"]),
            "idea_levels": {k: r["idea"][k] for k in ("close_ms", "stop", "target", "network")}}
           if manual and isinstance((r.get("idea") or {}).get("valid_until_ms"), int) else {}),
        "signal_expires_at": r["valid_until"], "size_ref": None if manual else str(risk["size"]),
        "execution": {"suggested": {"entry_price": ref or worst},
                      "state": "declared" if fill else "pending",
                      "declared": None if fill is None else {"entry_price": fill["entry_price"], "size": fill["size"],
                                                             "at_ms": fill["at_ms"]}},
        "approval": None if attempt is None else {"intention_id": attempt},
        **({} if manual else {"strategy": r["strategy"]}),
        #: THE RULE AFTER THE FILL the record carries (lot 6b), and the engine's « thesis invalid »; none: held
        "exit_rule": r.get("exit_rule"),
        "exit_events": [e for e in r.get("events") or () if e.get("kind") == "thesis_invalid"],
        **_min_rr(r), **_setup(r),
        #: THE CONTRACT'S ENDS (R1): written at its issue, never after — said in its sheet's order type, applied by the
        #: trader to what is not filled
        **({"contract": True} if (r.get("ends") or {}).get("contract") else {}),
    }


#: NO DURATION FOR A VERSION IN THE CONTRACT'S FORM (Builder cadrage 42, § 2, « le cycle sans durée »): its proposal and
#: its order not filled end by events alone (R1, Reject, the invalidation, a newer proposal) — its record's validity is
#: this « no end » mark, kept in the field every reader knows, never shown and never reached.
#: A COMPATIBILITY CONVENTION, NOT A DEADLINE (independent review of the Builder's closure, 2026-11-01): the readers that
#: compare `valid_until_ms` with the clock (here `open_ones`, `as_plan`; the engine's `_expire`, `live_recommendations`
#: and its « still open » rule; the pages' and Telegram's lists, `again_refusal`, the upgrade) only ever ask « still
#: valid? », always yes for it — its proposal's `not_after` likewise. Every surface that would SAY a deadline drops it
#: (`endless`, `no_end`, a plan's `contract`): proven by `tests/test_no_end_marker.py`
NO_END_MS = 4_102_444_800_000                          # 2100-01-01 00:00 UTC


#: WATCHING ENDED BY THE TRADER (Builder cadrage 42, § 1: « Watching est une vue facultative … seulement Dismiss »)
DISMISSED = "dismissed"


def dismissed(w: dict) -> bool:
    return any(e.get("kind") == DISMISSED for e in w.get("events") or ())


def endless(r: dict) -> bool:
    """A recommendation of a version in the contract's form: no validity, no « time left »."""
    return bool((r.get("ends") or {}).get("contract"))


#: THE ENGINE'S RECORD OF A CONFIGURATION INVALIDATED after its recommendation was issued (timeframe mandate §3.5)
SETUP_INVALIDATED = "setup_invalidated"


#: THE ENGINE'S RECORD OF A CONTRACT'S FAILURE (Builder cadrage 42, § 2; R1): its Setup or its Confirmation failed
FAILED = "failed"


def _setup(r: dict) -> dict:
    got = next((e for e in r.get("events") or () if e.get("kind") == SETUP_INVALIDATED), None)
    failed = next((e for e in r.get("events") or () if e.get("kind") == FAILED), None)
    return {**({} if got is None else {"setup_invalidated": got["why"]}),
            **({} if failed is None else {"failed": failed["why"]})}


def setup_refusal(plan: dict) -> "str | None":
    """WHY APPROVE AND CONFIRM REFUSE A RECOMMENDATION WHOSE CONFIGURATION WAS INVALIDATED (§3.5, in the existing
    control before the order: no new step): « setup invalidated · Daily close 8.95 under C 9.0 ». Only a version on
    its units' closes is recorded so; a version before never is (§6). A CONTRACT'S FAILURE (R1) the same way, in its
    own words: « Confirmation failed · 1H close 3.29 < 3.3 » — and the trader cancels the order still resting on it."""
    why = (plan or {}).get("setup_invalidated")
    if why:
        return f"setup invalidated · {why}"
    return (plan or {}).get("failed") or None


def _min_rr(r: dict) -> dict:
    """THE STRATEGY'S MINIMUM RR AT ENTRY the record carries (Vincent, 2026-10-16), for the approval service, the
    page and the trader (`entry_rr.rr_refusal`); none written by its version: no control."""
    got = (r.get("risk") or {}).get("min_rr_at_entry")
    return {} if got is None else {"min_rr_at_entry": str(got)}


def readable(value) -> str:
    """A criterion's value as a trader reads it: each number to four significant digits after its point at
    most (68.029470215… → 68.0295, 0.0546757… → 0.05468, 2085700.54 → 2,085,701) — never a float's tail."""
    import re

    def one(m):
        x = D(m.group(0))
        if abs(x) >= 1000:
            return f"{x.quantize(D(1)):,}"
        if abs(x) >= 1:
            return format(x.quantize(D("0.0001")).normalize(), "f")
        return format(x.quantize(D("0.00001")).normalize(), "f") if x else "0"
    return re.sub(r"-?\d+\.\d+|-?\d{4,}", one, str(value))


def as_fiche(r: dict, *, events=(), attempt: "str | None" = None, number: "int | None" = None,
             now_ms: "int | None" = None, label=None) -> dict:
    """THE RECOMMENDATION IN MOMENTUM'S PLAN SHAPE FOR ITS TRADE PAGE (Vincent, 2026-10-11: « rends le parcours
    de trade de Momentum commun à toutes les stratégies »): the frozen template — chart, trade block, Approve
    then Confirm — reads it as it reads a plan. Built from the record at each render, never stored. `label`
    words a criterion (an element id → its name) where the record does not."""
    from datetime import datetime, timezone
    iso = lambda ms_: datetime.fromtimestamp(ms_ / 1000, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    #: THE PRICE SET ON ITS PAGE, shown (M3, lot P4) — the sealed sheet reads it on its own
    r = priced(r, events)
    #: THE LIMITS IT CAN BE ENTERED AT, AND THE ONE CHOSEN (Builder cadrage 42) — an entry at once's only
    options = r.get("entry_options") if not (r.get("waiting") or r.get("order")) else None
    picked = (choice(events) or {}).get("name") if options is not None else None
    r = modified(chosen(r, events), events)
    p = as_plan(r, now_ms, events, attempt)
    fill = p["execution"]["declared"]
    #: B'S TARGET ONCE FILLED (M3, lot P4): its R multiple from the fill, as the trader places it — never its cap's
    rule = re.fullmatch(r"(\d+(?:\.\d+)?) R", str(r["target"].get("kind", "")))
    if fill is not None and r.get("waiting") and not r.get("order") and rule:
        avg, stop, k = D(str(fill["entry_price"])), D(str(r["stop"])), D(rule.group(1))
        px = avg + k * (avg - stop) if r["direction"] != "short" else avg - k * (stop - avg)
        r = dict(r, target=dict(r["target"], price=format(px.normalize(), "f")))
    ref = r["entry"].get("reference_price") or r["entry"]["worst_entry"]
    word = label or (lambda e: e)
    #: A TRADE RUNNING KEEPS ITS PAGE (2026-10-12, WLD #56: once its validity passed, the position's page led to
    #: the market): as a Momentum plan, a filled recommendation stays active until its exit — for its page only;
    #: the circuit's view (`as_plan`) is unchanged
    running = fill is not None and not any(e.get("kind") == "exit" for e in events)
    status = "active" if running else p["status"]
    #: A MANUAL TRADE (mandate §1.6): « Manual », no strategy, no version; its size and risk the order's own
    manual = r.get("origin") == MANUAL
    return {
        "plan_id": r["id"],
        **({"specialist": MANUAL, "origin": MANUAL} if manual
           else {"specialist": r["strategy"]["id"], "strategy": r["strategy"]}),
        #: A MANUAL TRADE PREPARED FROM AN IDEA SAYS ITS NAME (Trade Ideas mandate §7) — on its position, its history and
        #: the Journal; a display word, never a strategy of the circuit
        **({"idea_name": r["idea"]["name"]} if manual and (r.get("idea") or {}).get("name") else {}),
        "instrument": r["instrument"], "direction": r["direction"], "status": status,
        "entry": {"price": ref, "at": r["issued_at"]},
        "entry_window": {**p["entry_window"], "state": "waiting" if p["status"] == "active" else "expired before entry"},
        "signal_expires_at": r["valid_until"], "initial_stop": r["stop"],
        "target": {"price": r["target"]["price"], "kind": r["target"]["kind"], "obstacles": []},
        "reference_capital_usd": p["reference_capital_usd"], "risk_fraction": p.get("risk_fraction"),
        "size_ref": p["size_ref"], "risk_ref_usd": None if manual else str(r["risk"]["loss"]),
        "risk_pct": None if manual else str((D(str(r["risk"]["per_plan"])) * 100).normalize()),
        "signal": None, "levels": None, "trades": [], "events": [], "scan_id": None, "rank": None,
        "filters": [{"name": v.get("label") or word(v["element"]), "value": readable(v.get("value")), "rule": "",
                     "read_at": iso(v["at_ms"]) if v.get("at_ms") else r["issued_at"]}
                    for v in r.get("verdicts", [])],
        "decision": {"choice": "pending"},
        "execution": {"state": "declared" if fill else "not entered",
                      "suggested": {"entry_price": ref, "at": r["issued_at"], "size": p["size_ref"]},
                      "declared": None if fill is None else {**fill, "at": iso(fill["at_ms"])},
                      "sales": []},
        "approval": None if attempt is None else {"intention_id": attempt, "number": number},
        #: NO DURATION (Builder cadrage 42, § 2): its pages and its cards say no validity and no time left
        **({"no_end": True} if endless(r) else {}),
        #: THE SIGNAL THE PAGE SHOWS AND DRAWS (lot 1, 2026-10-13): the signal candle's close, the verdicts as
        #: recorded, the trigger the engine recorded (none on a record written before)
        "rec_signal": {"close_ms": _ms(r.get("close")), "verdicts": r.get("verdicts") or [],
                       "trigger": r.get("trigger"),
                       #: A VERSION ON ITS UNITS' CLOSES: its configuration, for the Why's Setup (timeframe mandate)
                       **({"configuration": r["configuration"]} if r.get("configuration") else {}),
                       #: THE PRICE IT WAS SENT AT (swing trader experience mandate, lot 3), noted with its list
                       **({"signal_price": e["price"]} if (e := next((x for x in events if x.get("kind") == "signal_price"),
                                                                       None)) else {})},
        #: THE RULE AFTER THE FILL the record carries (lot 6b); none: held to the stop or the Target
        "exit_rule": r.get("exit_rule"),
        #: THE THESIS AS THE ENGINE READ IT AT ITS CLOSES (swing trader experience mandate, lot 3): « holds » only on
        #: a « thesis_checked », « invalid » on a « thesis_invalid »
        "thesis_events": [e for e in r.get("events") or () if e.get("kind") in ("thesis_checked", "thesis_invalid")],
        **_min_rr(r),
        #: WITHDRAWN BY THE ENGINE (R1, Builder cadrage 42, § 2): Markets lists it no more (`ui.is_candidate`)
        **_setup(r),
        #: A WAIT REVOKED speaks in the past (independent review, 2026-10-20): no condition still awaited
        **({"wait": dict(wait_view(r), **({"revoked": True} if any(e.get("kind") == REVOKED for e in events) else {}))}
           if r.get("waiting") else {}),
        #: A · A LIMIT RESTING FROM CONFIRM (M3, lot P4): its exact price, for its page
        **({"limit_order": r["order"]} if r.get("order") and not r.get("waiting") else {}),
        **({"entry_options": options, "entry_choice": picked or MARKET} if options is not None else {}),
    }


def wait_view(r: dict) -> dict:
    """A WAIT AS ITS PAGE SAYS IT (Mainnet readiness plan, M3, lot P4): what must happen and its level, the entry's
    unit, what ends it; C's limit (`order`), else B — at once after the trigger, within its caps, its Target its R
    multiple from the fill."""
    w = r["waiting"]
    #: ITS TRIGGER ONCE REALISED (independent review, 2026-10-20): an event, never « waits for » any more
    trig = next((e for e in r.get("events") or () if e.get("kind") == "triggered"), None)
    return {"words": w.get("words"), "level": w["level"], "invalid": w.get("invalid"),
            "timeframe": w.get("timeframe") or (r.get("trigger") or {}).get("timeframe"), "order": r.get("order"),
            #: AN IDENTIFIABLE LEVEL, SEALED (M3, revision 4): its chart draws it at its value
            **({"sealed": True, "kind": w.get("kind")} if w.get("sealed") else {}),
            **({"triggered_ms": int(trig["close_ms"])} if trig else {}),
            #: WATCHING (Builder cadrage 42, § 1): a Setup awaiting its Confirmation, Dismiss alone — dismissed, ended
            **({"watch_only": True} if w.get("watch_only") else {}),
            **({"ended": True} if r.get("status") == "ended" else {})}


def priced(r: dict, events=()) -> dict:
    """THE RECORD AT THE PRICE SET ON ITS PAGE (M3, lot P4), for its page only: C's and A's limit, B's cap — the
    sealed sheet reads the same event (`recommendations_telegram`)."""
    got = [e for e in events if e.get("kind") == ENTRY_PRICE]
    if not got:
        return r
    px = str(got[-1]["price"])
    if r.get("order"):
        return dict(r, order=dict(r["order"], price=px))
    if r.get("waiting"):
        return dict(r, entry=dict(r["entry"], worst_entry=px, **({"buy_limit": px} if "buy_limit" in r["entry"] else {})))
    return r


def _ms(iso) -> "int | None":
    from datetime import datetime
    try:
        return int(datetime.fromisoformat(str(iso).replace("Z", "+00:00")).timestamp() * 1000) if iso else None
    except ValueError:
        return None
