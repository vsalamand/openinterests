"""THE DOCUMENT ENGINE (activation mandate §2.2–§2.3, ratified 2026-10-09): at each 4h close,
every active version — Momentum's v6 included, no strategy keeps an engine of its own — is judged on
Hyperliquid Mainnet reads and, for every market it selects, issues a RECOMMENDATION:
direction, entry, stop, Target, validity and risk, with the identity and the fingerprint of
the rules that produced it. A recommendation is not an order: nothing here reads a key,
builds an order, writes an intention or calls Hyperliquid's /exchange (the guard test).

Controls:
- DATA — Mainnet reads only; a criterion undecidable selects nothing (unknown is never a
  pass) and the market is named in the close's record; closed candles only (the evaluator's).
- CADENCE — one pass per 4h close, after it is served; a close passed already is skipped; a
  close missed is recorded « missed », never caught up; one recommendation per (strategy,
  market, signal); a recommendation expires at its validity. SCAN NOW (Vincent, 2026-10-10):
  an admin's test — an active strategy alone, on the markets he names (1 to 10), on the last
  close; recorded « manual », never counted as the close's pass.
- CAPITAL — the base the strategy names, read and dated: the reference amount gives a
  DATED ESTIMATE (never Mainnet capital available); the account value is not read for
  Mainnet recommendations until the capital mandate's switch: no recommendation, never a
  default; a risk above the trader's limits is issued and says so, never resized.
"""
from __future__ import annotations

import json
import logging
from decimal import Decimal as D
from pathlib import Path

from openinterests.research.momentum_breakout import pivot4h
from openinterests.research.momentum_breakout import record as rec

from openinterests.research import recommendations as rec_waiting
from . import after_fill, armed, composer, composition, document as doc, momentum, store, trigger
from . import configuration as cf
from . import evaluate as ev
from . import trade_top

H4, DAY = ev.H4, ev.DAY
log = logging.getLogger(__name__)
HOUR = 3_600_000
DIR = "recommendations"
CLOSES = "closes.jsonl"
SCHEMA = "strategy-recommendation/1"
#: NO STRATEGY KEEPS AN ENGINE OF ITS OWN (execution mandate lot 1, 2026-10-10): Momentum's v6 is
#: judged here like every active version; its detection is a scan record only


def _dir(root) -> Path:
    return Path(root) / DIR


def closes(root) -> list:
    p = _dir(root) / CLOSES
    return [json.loads(x) for x in p.read_text().splitlines() if x.strip()] if p.exists() else []


def _note_close(root, entry: dict) -> None:
    p = _dir(root) / CLOSES
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a") as f:
        f.write(json.dumps(entry, sort_keys=True, default=str) + "\n")


#: THE PASS IN PROGRESS (2026-10-15: 08:00:05 → 08:11, every recommendation page « stale data » meanwhile): written
#: when a close's pass starts, removed once the close is recorded. It lets the page keep the PREVIOUS close's data
#: during a normal pass only (`pass_running`), within `PASS_BOUND_MS` of the close — a failed pass leaves it behind,
#: and the bound, counted from the close and never from a retry's start, refuses again.
PASS_MARKER = "pass-in-progress.json"
PASS_BOUND_MS = 20 * 60_000


def _recorded(root, close_ms: int) -> bool:
    return any(c["close_ms"] == close_ms and c.get("status") != "manual" for c in closes(root))


def begin_pass(root, *, now_ms: int) -> None:
    """The marker of the close just passed, written whole (a temporary name, then renamed); nothing when that
    close is already recorded — a skipped pass marks nothing."""
    import os
    import tempfile
    close_ms = now_ms // HOUR * HOUR
    if _recorded(root, close_ms):
        return
    d = _dir(root)
    d.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=d, prefix=".pass-", suffix=".tmp")
    with os.fdopen(fd, "w") as f:
        json.dump({"close_ms": close_ms, "started_ms": int(now_ms)}, f)
    os.replace(tmp, d / PASS_MARKER)


def _end_pass(root, close_ms: int) -> None:
    p = _dir(root) / PASS_MARKER
    try:
        if json.loads(p.read_text()).get("close_ms") == close_ms:
            p.unlink()
    except (OSError, ValueError, AttributeError):
        pass


def pass_running(root, *, now_ms: int) -> bool:
    """A NORMAL PASS OF THE CURRENT CLOSE IS RUNNING — all of: its marker names the current close, it started at or
    after that close, now is before the close + `PASS_BOUND_MS`, and the close is not recorded yet. Anything else,
    an unreadable marker included: False. A close is the hour's (timeframe mandate §4)."""
    close_ms = now_ms // HOUR * HOUR
    if not now_ms < close_ms + PASS_BOUND_MS:
        return False
    try:
        m = json.loads((_dir(root) / PASS_MARKER).read_text())
        if not (int(m["close_ms"]) == close_ms and int(m["started_ms"]) >= close_ms):
            return False
        return not _recorded(root, close_ms)
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return False


def recommendations(root) -> list:
    d = _dir(root)
    #: the records only: any other file beside them (a sent state, a list state) is not one
    out = []
    for p in sorted(d.glob("*.json")) if d.exists() else []:
        try:
            r = json.loads(p.read_text())
        except ValueError:
            continue
        if isinstance(r, dict) and r.get("schema") == SCHEMA:
            out.append(r)
    return out


def universe(d: dict, ctx: dict) -> list:
    """The markets a version reads at this close: its list, or Hyperliquid's own / every market,
    over its 24h volume floor — from the capture, read once."""
    u, floor = d["selection"]["universe"], D(d["selection"]["universe"]["notional_24h_floor"])
    names = list(u["allow"]) if u.get("allow") else [c for c in ctx["ctx"] if u["markets"] == "all" or ":" not in c]
    return sorted(c for c in names if c in ctx["ctx"] and D(str(ctx["ctx"][c][4])) >= floor)


def _capital(root, d: dict):
    """(amount, base record) or (None, why): the base read and dated, never a default. The reference base is the
    Profile's allocated capital (Vincent, 2026-10-19: the economic parameters are the Profile's; the admin's
    reference capital is retired — Mainnet readiness plan, M1b)."""
    if d["risk"]["capital_base"] != "reference":
        return None, "the account value is not read for Mainnet recommendations yet"
    from openinterests.account import profile
    cap = profile.allocated(root)
    if not cap:
        return None, profile.NOT_ALLOCATED
    return D(cap["amount"]), {"base": "allocated", "base_amount": cap["amount"], "base_set_at": cap["set_at"],
                              "estimate": True}


def signal_key(coin: str, comp: dict, plan: dict) -> str:
    """One recommendation per (strategy, market, signal): the rejection candle's close when a sweep
    anchors the signal (one rejection, one signal — its later passes within its life are the same),
    the structure's identity, or the signal candle's close."""
    if plan.get("sweep"):
        return f"{coin}-{plan['sweep']['close_ms']}"
    if comp["entry"]["kind"] == "structure" and plan.get("structure"):
        return pivot4h.identity(coin, {k: (int(v) if k.endswith("_at") else v) for k, v in plan["structure"].items()})
    return f"{coin}-{plan['signal_close_ms']}"


def _activated_ms(root, ident: str, event: str = "activate") -> "int | None":
    """When the version of `ident` in service was activated (its last « activate », Apply included) — or, for
    an observed one, put under observation (its last « observe ») — or None when the register has none."""
    from datetime import datetime
    from openinterests.research import activations
    at = next((e.get("at") for e in reversed(activations.entries(root))
               if e.get("strategy") == ident and e.get("event") == event), None)
    try:
        return int(datetime.fromisoformat(str(at).replace("Z", "+00:00")).timestamp() * 1000) if at else None
    except ValueError:
        return None


def judge(d: dict, readings: dict, *, root, sizes: dict, daily_full, close_ms: int, issued_at: str,
          observed: bool = False) -> tuple:
    """(recommendations, {coin: why not}) for one active version on this close's readings — pure
    but for the capital read. An OBSERVED version (lot 3) is judged the same way, from its observation's start."""
    comp = composition.read(d)
    amount, base = _capital(root, d)
    out, why = [], {}
    act = "observation" if observed else "activation"
    activated = _activated_ms(root, d["id"], "observe" if observed else "activate")
    for coin, r in sorted(readings.items()):
        verdict = ev.evaluate(d, r)
        if not verdict["selected"]:
            first = verdict["first"]
            if first is not None and first.state in (ev.UNDECIDABLE, ev.NOT_COMPUTED):
                why[coin] = f"{first.element}: {first.reason or first.state}"        # unknown is never a pass
            continue
        if amount is None:
            why[coin] = base
            continue
        if sizes.get(coin) is None:
            why[coin] = "size decimals not served"
            continue
        plan = composer.plan(d, r, sz=sizes[coin], capital_usd=amount, daily_full=daily_full(coin))
        if isinstance(plan, str):
            why[coin] = plan
            continue
        #: A REJECTION BEFORE THE ACTIVATION IS MISSED, never issued late (Vincent, 2026-10-12, the replay's
        #: finding 2): the activation of the version in service is the start
        if plan.get("sweep") and activated is None:
            #: FAIL CLOSED (Vincent, 2026-10-12): without a readable activation, no rejection can be shown to
            #: come after it — none is issued
            why[coin] = f"the strategy's {act} time is not readable: no rejection is issued"
            continue
        if plan.get("sweep") and int(plan["sweep"]["close_ms"]) <= activated:
            why[coin] = f"rejection of {rec.iso(int(plan['sweep']['t']))} before the strategy's {act}"
            continue
        #: THE RULE AFTER THE FILL (lot 6b), resolved to figures and frozen on the recommendation; a version
        #: without the module records none and is held as before; a level not read issues nothing
        rule = (after_fill.resolve(comp, plan, verdicts=verdict["verdicts"], reading=r, sz=sizes[coin])
                if "after_fill" in comp else None)
        if isinstance(rule, str):
            why[coin] = rule
            continue
        out.append(_record(d, root=root, coin=coin, plan=plan, verdicts=verdict["verdicts"], reading=r, rule=rule,
                           key=signal_key(coin, comp, plan), close_ms=close_ms, issued_at=issued_at, base=base))
    return out, why


def due(d: dict, close_ms: int) -> "str | None":
    """WHAT A VERSION JUDGES AT THE CLOSE `close_ms` (timeframe mandate §4, one hourly timer): « configuration » —
    its universe, its configuration's unit just closed (a version before: the 4h close, as it always was) —,
    « entry » — the entry's unit closed, not the configuration's — or None: nothing of it closed."""
    if not doc.last_closed(d):
        return "configuration" if close_ms % H4 == 0 else None
    from . import configuration as cf
    seen = cf.read(d)
    if close_ms % cf.STEP[seen["configuration"]["timeframe"]] == 0:
        return "configuration"
    return "entry" if close_ms % cf.STEP[seen["entry"]["timeframe"]] == 0 else None


def judge_armed(d: dict, readings: dict, *, root, sizes: dict, daily_full, close_ms: int, issued_at: str,
                observed: bool = False, held=None, states: "dict | None" = None, invalidated=None,
                waits: "dict | None" = None, sealed=None) -> tuple:
    """(recommendations, {coin: why not}) for one version on its units' closes at the close `close_ms` (timeframe
    mandate §3): each market's configuration, armed from the candles (`arming.state`), and at its entry the plan.

    - A configuration confirmed at or before the version's activation (an observed one's: its observation) is not
      armed — the version arms from its own closes, nothing is inherited; an activation unreadable arms nothing.
    - `held(coin, configuration id)`, the reason an entry is held back — a recommendation of this configuration
      still open, the configuration consumed by a fill, a trade running on the market — or None.
    - The record carries its configuration — identity, unit, confirmation, its invalidation — for the control
      before the order and the page. Unknown is never a pass: an undecidable market is named.
    `states`, when given, receives each market's state (`armed.update`); `invalidated(coin, configuration id, why)`
    is told each configuration invalidated (the control before the order, §3.5); `sealed(coin)`, an authorised wait's
    fixed level — its trigger judged on the value confirmed (M3, revision 4) — or None."""
    from dataclasses import replace
    from . import arming
    from . import configuration as cf
    comp = composition.read(d)
    amount, base = _capital(root, d)
    #: THE ENGINE'S PER-MARKET STATE (`armed.update`): a Setup watched without a wait keeps its confirmation
    got = armed.load(root, d["id"])
    kept = ((got or {}).get("markets") or {}) if (got or {}).get("version") == d["version"] else {}
    act = "observation" if observed else "activation"
    activated = _activated_ms(root, d["id"], "observe" if observed else "activate")
    out, why = [], {}
    for coin, r in sorted(readings.items()):
        r = replace(r, closed_at_ms=close_ms)
        a = arming.state(d, r, sealed=sealed(coin) if sealed else None, kept=kept.get(coin))
        if states is not None:
            states[coin] = a
        if a["state"] == arming.INVALIDATED and invalidated is not None:
            invalidated(coin, a["configuration"]["id"], a["reasons"][0])
        if a["state"] == arming.UNDECIDABLE:
            why[coin] = a["reasons"][0]
        if waits is not None and a["state"] == arming.WAITING and a.get("configuration") and activated is not None \
                and a["configuration"]["confirmed_ms"] > activated and amount is not None and sizes.get(coin) is not None:
            waits[coin] = _waiting(d, coin, a, r, root=root, sz=sizes[coin], amount=amount, base=base,
                                   daily=daily_full(coin), close_ms=close_ms, issued_at=issued_at)
            if isinstance(waits[coin], str):
                #: NO WAIT, ITS REASON SAID (M3, revision 4): a Current level moves during the wait, a pivot not yet
                #: confirmed — never a silent absence
                why[coin] = f"no wait: {waits[coin]}"
        if a["state"] != arming.ENTRY:
            continue
        conf = a["configuration"]
        if activated is None:
            why[coin] = f"the strategy's {act} time is not readable: no configuration is armed"
            continue
        if conf["confirmed_ms"] <= activated:
            why[coin] = f"configuration confirmed {rec.iso(conf['confirmed_ms'])}, before the strategy's {act}"
            continue
        hold = held(coin, conf["id"]) if held else None
        if hold:
            why[coin] = hold
            continue
        if amount is None:
            why[coin] = base
            continue
        if sizes.get(coin) is None:
            why[coin] = "size decimals not served"
            continue
        plan = composer.plan(d, r, sz=sizes[coin], capital_usd=amount, daily_full=daily_full(coin), armed=a)
        if isinstance(plan, str):
            why[coin] = plan
            continue
        vs = arming.verdicts(d, a)
        rule = (after_fill.resolve(comp, plan, verdicts=vs, reading=r, sz=sizes[coin]) if "after_fill" in comp else None)
        if isinstance(rule, str):
            why[coin] = rule
            continue
        got = _record(d, root=root, coin=coin, plan=plan, verdicts=vs, reading=r, rule=rule,
                      key=arming.identity(coin, a), close_ms=close_ms, issued_at=issued_at, base=base)
        got["trigger"]["named"] = got["trigger"].get("named", []) + arming.trigger_named(d, a)
        got["configuration"] = dict(
            {"id": conf["id"], "kind": conf["kind"], "timeframe": conf["timeframe"], "confirmed_ms": conf["confirmed_ms"],
             "invalidation": cf.read(d)["configuration"]["invalidation"], "entry_ms": a["entry_ms"]},
            **({"structure": {k: (int(v) if k.endswith("_at") else str(v)) for k, v in conf["structure"].items()}}
               if conf.get("structure") else {}),
            **({"candle": {k: (int(v) if k == "t" else str(v)) for k, v in conf["candle"].items()}}
               if conf.get("candle") else {}))
        if composition.read(d).get("ends") == cf.CONTRACT:
            #: THE CONTRACT'S ENDS (R1): what ends its proposal and its order not filled, read from this close
            got["ends"] = contract_ends(d, r, a, got)
            #: AND NO DURATION (§ 2, « le cycle sans durée »): no validity, its events alone end it
            from openinterests.research import recommendations as _recs
            got["valid_until_ms"], got["valid_until"] = _recs.NO_END_MS, rec.iso(_recs.NO_END_MS)
        order = entry_order(d, r, a, got)
        if isinstance(order, str):
            why[coin] = order
            continue
        if order is not None:
            got["order"] = order
            #: ITS TARGET IN R FROM ITS LIMIT (Vincent, 2026-10-30, option b): the one Target every surface reads
            got["target"] = composer.at_limit(got["direction"], order["price"], got["stop"], got["target"], sizes[coin])
        if order is None:
            #: THE LIMITS IT CAN BE ENTERED AT, CHOSEN AT THE TRADE (Builder cadrage 42, § 2): priced at this close
            got["entry_options"] = _entry_options(d, r, got, close_ms, sizes[coin])
        if order is not None and "level" in order:
            got["trigger"]["named"] = got["trigger"].get("named", []) + [
                {"price": float(order["price"]), "title": order["level"]["words"],
                 "timeframe": cf.read(d)["entry"]["timeframe"], "kind": "trigger"}]
        out.append(got)
    return out, why


#: THE CANDLES' UNIT OF A FAILURE, as the engine reads them
_FAIL_UNITS = {"1h": "1h", "4h": "4h", "Daily": "Daily", "1D": "Daily"}


def contract_ends(d: dict, r, a: dict, record: dict) -> dict:
    """THE CONTRACT'S ENDS OF A RECOMMENDATION (Builder cadrage 42, § 2; R1 ratified 2026-11-01), read at its close: the
    failures a later close of their unit is judged against — `{"contract": True, "fails": [{"what", "unit", "level",
    "words"}], "unjudged": [why…]}`:
    - THE SETUP'S: a divergence fails on a close beyond its second pivot; a swept or crossed level on a close back past
      it. A structure's (a close beyond C) is the configuration's own invalidation, already judged; a candle's shape has
      none of its own;
    - THE CONFIRMATION'S: a close back past the level the entry close passed — a fixed level (a period's, the key
      level, B, a pivot) or the N-candle high or low it broke, at the close before it. An EMA moves: no fixed level.
    A Long fails below, a Short above. The Target or the stop reached first is the trader's, on the order's price."""
    from dataclasses import replace
    from . import arming
    long = record["direction"] != "short"
    sign = "<" if long else ">"
    fails, unjudged = [], []

    def fact(what, unit, level):
        u = _FAIL_UNITS.get(unit)
        if u is None:
            unjudged.append(f"the {what}'s failure on {unit} closes is not judged")
            return
        px = D(str(level)).normalize()
        fails.append({"what": what, "unit": u, "level": format(px, "f"),
                      "words": f"{cf.WORDS[u]} close {sign} {format(px, 'f')}"})
    trig = record.get("trigger") or {}
    if trig.get("pivots"):
        fact("Setup", trig.get("pivots_timeframe"), trig["pivots"][1]["price"])
    if trig.get("level"):
        fact("Setup", trig["level"].get("timeframe"), trig["level"]["price"])
    if cf.read(d)["entry"]["kind"] == "trigger" and a.get("entry_ms"):
        step = cf.STEP[cf.read(d)["entry"]["timeframe"]]
        k = arming.trigger_level(d, replace(r, closed_at_ms=int(a["entry_ms"]) - step), None)
        if isinstance(k, dict) and (k.get("sealed") or k.get("element") in ("m.breakout_high", "m.breakdown_low")):
            fact("Confirmation", cf.read(d)["entry"]["timeframe"], k["level"])
        elif isinstance(k, dict):
            unjudged.append("the Confirmation's level moves: no failure of its own")
        else:
            unjudged.append(f"the Confirmation's level is not known: {k}")
    return {"contract": True, "fails": fails, **({"unjudged": unjudged} if unjudged else {})}


def _refresh_options(root, d: dict, readings: dict, every: list, *, sizes: dict, close_ms: int) -> None:
    """THE LIMITS PRICED AGAIN AT EACH CLOSE (Builder cadrage 42, § 2, « Instant de calcul »): an open recommendation of
    this version, its entry still Market, has its limits priced at this close of its shortest unit — a new high moves
    its Fib, a Setup close its EMA. A limit already chosen keeps the price it was chosen at: Approve proposes it, Confirm
    freezes it, choosing again prices it anew. Its candles not read at this close, its limits stay those of the last."""
    from dataclasses import replace
    from openinterests.research import recommendations as _recs
    for x in every:
        got = x.get("entry_options")
        if (got is None or x["strategy"]["id"] != d["id"] or x["status"] != "open" or x.get("waiting")
                or x.get("order") or int(got["at_ms"]) >= close_ms or x["instrument"] not in readings
                or x["instrument"] not in sizes):
            continue
        events = _recs.events_of(root, x["id"])
        if _recs.filled(root, x["id"]) or (_recs.choice(events) or {}).get("name", _recs.MARKET) != _recs.MARKET:
            continue
        x["entry_options"] = _entry_options(d, replace(readings[x["instrument"]], closed_at_ms=close_ms), x, close_ms,
                                            sizes[x["instrument"]])
        (_dir(root) / f"{x['id']}.json").write_text(json.dumps(x, sort_keys=True, indent=1) + "\n")


def _entry_options(d: dict, r, record: dict, close_ms: int, sz: int) -> dict:
    """`entry_options.compute`, never in the way of the recommendation: a failure lists no limit and says so."""
    from . import entry_options
    try:
        return entry_options.compute(d, r, record, at_ms=close_ms, sz=sz)
    except Exception as exc:                            # noqa: BLE001 — Market stays; the limits say why they are not
        log.exception("entry options of %s", record.get("id"))
        return {"at_ms": int(close_ms), "options": [], "unknown": {"Limits": f"not computed: {exc}"}}


def entry_order(d: dict, r, a: dict, record: dict) -> "dict | str | None":
    """THE ORDER AN ENTRY PLACES, by the version's rule — the engine's and the Builder preview's one rule (Playbook
    preview, 2026-10-28): None at once; a limit `{"kind", "price"[, "level"]}`; or why none. `record` carries the
    entry's reference price, its direction and its configuration's structure."""
    from . import arming
    from . import configuration as cf
    #: A · THE LIMIT OF AN ENTRY AT THE CONFIRMATION (Mainnet readiness plan, M3): its price by the version's rule,
    #: known when the recommendation is issued — sealed and confirmed as it is. A trigger's limit (C) needs its
    #: authorisation before the trigger: not here
    order = cf.read(d)["entry"].get("order")
    if order is not None and cf.read(d)["entry"]["kind"] == "confirmation":
        return {"kind": "limit", "price": _limit_price(order, record)}
    if order is not None and order["price"] == "breakout_level" and arming.keyed(d):
        #: C AFTER A FRESH CROSSING OF THE AUTOMATIC KEY LEVEL (Vincent, 2026-10-27, option B): the strategy's
        #: order kept — a limit on the level crossed, placed at Confirm and resting for the validity from its
        #: placing, as A's; the level retained named with it. Every other trigger's immediate entry: at once
        k = arming.trigger_level(d, r, a)
        if isinstance(k, str) or not k.get("crossed"):
            return k if isinstance(k, str) else "the key level crossed is not known at this close"
        words = armed.level_name(d["selection"]["criteria"][k["index"]], record["direction"] == "short", k)
        return {"kind": "limit", "price": format(k["level"].normalize(), "f"),
                "level": {"name": k["name"], "words": words, "value": format(k["level"].normalize(), "f"),
                          "origin_ms": k["origin_ms"], "period": k["period"], "part": k["part"]}}
    return None


def _limit_price(order: dict, record: dict) -> str:
    """The limit's price by its rule: at B (the structure's B), or N % beyond the confirmation close — under it for a
    Long, above it for a Short. Never a level the version does not name."""
    if order["price"] == "at_b":
        px = D(record["configuration"]["structure"]["entry"])
    else:
        ref, pct = D(record["entry"]["reference_price"]), D(order["pct"])
        px = ref * (1 + pct if record["direction"] == "short" else 1 - pct)
    return format(px.normalize(), "f")


def _waiting(d: dict, coin: str, a: dict, r, *, root, sz, amount, base, daily, close_ms: int, issued_at: str):
    """A WAIT'S RECORD (Mainnet readiness plan, M3, lot P3): the plan at the trigger's level read now — B's caps —, its
    configuration, the level; C's limit by its rule. The recommendation's schema, status « waiting »; or why not."""
    from . import arming
    from . import configuration as cf
    level = arming.trigger_level(d, r, a)
    if isinstance(level, str):
        return level
    plan = composer.plan(d, r, sz=sz, capital_usd=amount, daily_full=daily, armed=a, waiting_level=level["level"])
    if isinstance(plan, str):
        return plan
    conf = a["configuration"]
    got = _record(d, root=root, coin=coin, plan=plan, verdicts=[], reading=r, rule=None,
                  key=arming.wait_identity(coin, a), close_ms=close_ms, issued_at=issued_at, base=base)
    got.update(status=rec_waiting.WAITING, events=[{"at": issued_at, "kind": rec_waiting.WAITING}],
               waiting={"level": format(level["level"].normalize(), "f"), "element": level["element"],
                        "at_ms": level["at_ms"],
                        #: ITS WORDS FOR ITS PAGE (M3, lot P4): what must happen, its unit, what ends it
                        "words": armed.entry_words(d, level if level.get("sealed") else None),
                        "timeframe": cf.read(d)["entry"]["timeframe"],
                        "invalid": armed.invalidation_words(d),
                        #: AN IDENTIFIABLE LEVEL (M3, revision 4): its value and origin, sealed at Confirm, the value
                        #: its trigger is judged on once authorised — a mobile family's record unchanged
                        **(dict({k: level[k] for k in ("kind", "name", "origin_ms", "index")}, sealed=True)
                           if level.get("sealed") else {})},
               configuration=dict(
                   {"id": conf["id"], "kind": conf["kind"], "timeframe": conf["timeframe"],
                    "confirmed_ms": conf["confirmed_ms"], "invalidation": cf.read(d)["configuration"]["invalidation"]},
                   **({"structure": {k: (int(v) if k.endswith("_at") else str(v)) for k, v in conf["structure"].items()}}
                      if conf.get("structure") else {})))
    if composition.read(d).get("ends") == cf.CONTRACT:
        #: WATCHING (Builder cadrage 42, § 1, § 2): a Setup awaiting its Confirmation — no authorisation, no order, no
        #: duration; its page offers Dismiss alone. Its own end is its Setup's (`arming._watched`)
        from openinterests.research import recommendations as _recs
        got.update(ends={"contract": True, "fails": []}, valid_until_ms=_recs.NO_END_MS,
                   valid_until=rec.iso(_recs.NO_END_MS))
        got["waiting"]["watch_only"] = True
        return got
    order = cf.read(d)["entry"].get("order")
    if order is not None:                               # C · a limit placed at the trigger close, its price by its rule
        price = {"at_b": lambda: D(str((conf.get("structure") or {}).get("entry", "0"))),
                 "breakout_level": lambda: level["level"],
                 "under_close": lambda: D(got["entry"]["reference_price"]) * (
                     1 + D(order["pct"]) if got["direction"] == "short" else 1 - D(order["pct"]))}[order["price"]]()
        #: ITS REST, the version's validity counted FROM THE PLACING (M3): hours, or candles of the entry's unit
        v = composition.read(d)["validity"]
        rests = int(v["hours"]) * 3_600_000 if v["kind"] == "hours" else \
            int(v["n"]) * cf.STEP[cf.read(d)["entry"]["timeframe"]]
        got["order"] = {"kind": "limit", "price": format(price.normalize(), "f"), "rests_ms": rests}
        #: C'S TARGET IN R FROM ITS LIMIT (Vincent, 2026-10-30, option b) — B's stays its R multiple from the fill
        got["target"] = composer.at_limit(got["direction"], got["order"]["price"], got["stop"], got["target"], sz)
    return got


def _keep_waits(root, d: dict, mine, states: dict, waits: dict, *, approval) -> None:
    """THE WAITS KEPT (Mainnet readiness plan, M3): one per waiting configuration, its figures following the market
    while nothing is authorised — authorised, NEVER MOVED; a wait whose configuration no longer waits is ended — but
    an authorised one at its trigger stays, `triggered`, for the trader."""
    from . import arming
    for coin in mine:
        new = waits.get(coin)
        new = new if isinstance(new, dict) else None
        for w in rec_waiting.waiting(root):
            if w["strategy"]["id"] != d["id"] or w["instrument"] != coin or w["status"] != rec_waiting.WAITING:
                continue
            if new is not None and w["id"] == new["id"]:
                continue
            state = (states.get(coin) or {}).get("state")
            if state == arming.ENTRY and rec_waiting.authorised(root, approval, w):
                continue                                # triggered: the trader's
            w["status"] = "ended"
            w["events"].append({"at": new["issued_at"] if new else w["issued_at"], "kind": "ended",
                                "why": "entered without an authorisation" if state == arming.ENTRY else (state or "gone")})
            rec_waiting.write_waiting(root, w)
        if new is None:
            continue
        old = next((w for w in rec_waiting.waiting(root) if w["id"] == new["id"]), None)
        if old is not None and (old["status"] != rec_waiting.WAITING or rec_waiting.authorised(root, approval, old)):
            continue                                    # ended, or authorised: never moved
        if old is None or {k: v for k, v in old.items() if k not in ("issued_at", "events")} != \
                {k: v for k, v in new.items() if k not in ("issued_at", "events")}:
            rec_waiting.write_waiting(root, dict(new, events=old["events"] if old else new["events"]))


def _record(d: dict, *, root, coin: str, plan: dict, verdicts, reading, rule, key: str, close_ms: int, issued_at: str,
            base: dict) -> dict:
    """A recommendation's record: its identity `<strategy>--<key>`, the plan, the verdicts passed, the rule after the
    fill frozen, what the chart draws and, for a version with roles, its groups in short words."""
    worst = plan.get("worst_entry") or plan.get("buy_limit")
    out = {
        "schema": SCHEMA, "id": f"{d['id']}--{key}", "issued_at": issued_at, "close": rec.iso(close_ms),
        "strategy": {"id": d["id"], "name": _name(root, d), "version": d["version"], "sha256": doc.fingerprint(d)},
        "network": "mainnet", "instrument": coin,
        "direction": plan["direction"] if "direction" in plan else composition.read(d)["direction"],
        "entry": {"reference_price": str(plan.get("reference_price") or plan.get("plan_reference_price") or ""),
                  "worst_entry": str(worst), "how": plan.get("reference_how", "")},
        "stop": str(plan["initial_stop"]), "target": {"price": str(plan["target"]["price"]), "kind": plan["target"]["kind"]},
        "valid_until": rec.iso(int(plan["valid_until_ms"])), "valid_until_ms": int(plan["valid_until_ms"]),
        "risk": dict(base, per_plan=d["risk"]["risk_per_plan"], size=str(plan["size_ref"]),
                     loss=str(plan.get("loss") or plan.get("risk_ref_usd")),
                     #: THE VERSION'S MINIMUM RR AT ENTRY (Vincent, 2026-10-16), carried to the order path; none set,
                     #: none written — no control
                     **({"min_rr_at_entry": d["risk"]["min_rr_at_entry"]}
                        if d["risk"].get("min_rr_at_entry") is not None else {})),
        "beyond_limits": [x for x in plan.get("status", {}).get("reasons", []) if "trader" in x],
        #: EACH VERDICT ITS CRITERION'S PLACE (2026-10-15): two criteria of one type keep their own values
        "verdicts": [dict({"element": v.element, "label": _label(v.element), "value": v.value, "at_ms": v.at_ms,
                           "criterion": i}, **_gaps(reading, d["selection"]["criteria"][i], doc.last_closed(d)))
                     for i, v in enumerate(verdicts) if v.state == ev.PASS],
        **({"exit_rule": rule} if rule is not None else {}),
        #: WHAT THE CHART DRAWS (lot 1, 2026-10-13): the signal candle, a swept level, a divergence's pivots
        "trigger": trigger.drawing(d, reading, plan),
        "status": "open", "events": [{"at": issued_at, "kind": "issued"}]}
    #: A VERSION WITH ROLES (lot 6a): its three groups in short words, for the card; none otherwise
    said = trade_top.groups(d)
    if said is not None:
        out["roles"] = said
    return out


def _gaps(r, c: dict, last: bool = False) -> dict:
    """`{"gaps": {...}}` beside a strength verdict (`evaluate.relative_gaps`) of the criterion `c`, else {}."""
    got = ev.relative_gaps(r, c, last)
    return {"gaps": got} if got else {}


def _name(root, d: dict) -> str:
    """The strategy's name now (a rename reaches its next recommendations); its version's otherwise."""
    try:
        return store.name(root, d["id"])
    except store.StoreRefusal:
        return d["name"]


def _label(element: str) -> str:
    """A criterion's name as the Builder words it (the trade page's « Why this plan »)."""
    from . import words
    return (words.LABELS.get(element) or (element,))[0]


def active_documents(root) -> list:
    return [store.load(root, ident, v) for ident, v in sorted(store.running(root).items())]


def observed_documents(root) -> list:
    """THE OBSERVED VERSIONS (swing product mandate, lot 3): judged at each close with the active ones — but a simple
    strategy's: its ideas are judged by the facts pass (`research/ideas.py`, Trade Ideas mandate §4.3), never here."""
    from .configuration import is_simple
    from openinterests.research import activations
    #: THE REGISTER'S ALONE (plan A6, lot 8; Codex adversarial review of 07ba8e90): an account's strategy, observed apart,
    #: never reaches this engine, whose plans go to the order circuit
    docs = [store.load(root, ident, v) for ident, v in sorted(activations.observed(root).items())]
    return [d for d in docs if not is_simple((d.get("result") or {}).get("composition"))]


def next_close_ms(root, now_ms: int) -> "int | None":
    """NEXT SCAN (timeframe mandate §4): the next close a pass judges a version in service at — a version before at
    the 4h close, one on its units' closes at each of its units' — within a day; None when none is in service or
    the store is unread."""
    try:
        docs = active_documents(root) + observed_documents(root)
    except Exception:                                   # noqa: BLE001 — unread: no next scan said
        return None
    for h in range(1, 25):
        c = (now_ms // HOUR + h) * HOUR
        if any(due(d, c) for d in docs):
            return c
    return None


NEXT_FILE = "next-pass.json"


def _note_next(root, now_ms: int, judged_ms: "int | None" = None) -> None:
    """The next close a pass judges a version in service at, for the pages (`momentum_breakout.pages`), and the
    last one a pass judged one at (`last_ms`, Markets' « Last scan » — Momentum's detection retired, timeframe
    mandate §5, lot 6): this pass's close when it judged, the one before otherwise."""
    p = _dir(root) / NEXT_FILE
    p.parent.mkdir(parents=True, exist_ok=True)
    if judged_ms is None:
        try:
            judged_ms = json.loads(p.read_text()).get("last_ms")
        except (OSError, ValueError, AttributeError):
            judged_ms = None
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(json.dumps({"close_ms": next_close_ms(root, now_ms),
                               **({"last_ms": int(judged_ms)} if judged_ms is not None else {})}))
    import os
    os.replace(tmp, p)


def tradable_dexes(root, capture) -> set:
    """The HIP-3 dexes the active strategies can trade at this close — their markets on the latest capture —
    which Profile › Capital and risk shows even empty; empty when unread (display only, never an order)."""
    try:
        return {c.split(":")[0] for d in active_documents(root) for c in universe(d, capture) if ":" in c}
    except Exception:                                   # noqa: BLE001
        return set()


def pass_close(root, *, now_ms: int, read, contexts, pacer=None, oi_at=None, klines=None, approval=None,
               sleep=None) -> dict:
    """One pass for the hour just closed (timeframe mandate §4: one hourly timer), its record appended to
    closes.jsonl: the versions a unit of which closed (`due`) are judged — a version before at the 4h close only,
    as always. `approval`, the approval's folder, says which recommendations were declined (`recommendations.
    outstanding`); none: every one still valid is outstanding. `sleep`, the wait between the re-reads of a candle not
    served; none: no re-read within the pass."""
    close_ms = now_ms // HOUR * HOUR
    done = {c["close_ms"] for c in closes(root) if c["status"] != "manual"}
    if close_ms in done:
        return {"close_ms": close_ms, "status": "skipped"}
    begin_pass(root, now_ms=now_ms)
    #: THE WAITS OF A VERSION NO LONGER IN SERVICE FALL (§3.4): « version retired »
    armed.retire(root, store.running(root), close_ms=close_ms)
    _expire(root, now_ms)
    exits = watch(root, now_ms=now_ms, read=read, pacer=pacer)
    #: THE CONTRACT'S FAILURES (R1): judged at every close, as a structural exit is; said in the close's record
    failed = fails(root, now_ms=now_ms, read=read, pacer=pacer)
    live, looked = active_documents(root), observed_documents(root)
    #: A CLOSE MISSED is recorded, never caught up — a close some version in service judges (`due`): the versions
    #: before only, the 4h closes alone, as before the hourly timer
    if done:
        for c in range(max(done) + HOUR, close_ms, HOUR):
            if any(due(d, c) for d in live + looked):
                _note_close(root, {"close_ms": c, "close": rec.iso(c), "status": "missed"})
    #: A JUDGMENT WAITING FOR A CANDLE is judged again while its close is the last of its unit (§3.1)
    docs = [d for d in live if due(d, close_ms) or (doc.last_closed(d) and armed.pending(root, d, close_ms))]
    watched = [d for d in looked if due(d, close_ms)]
    #: WHAT THE PAGES' CHECKLIST READS (`recheck`), at the 4h close as before
    four = close_ms % H4 == 0
    if not docs and not watched:
        if four:
            recheck(root, now_ms=now_ms, read=read, contexts=contexts, pacer=pacer, oi_at=oi_at)
        entry = {"close_ms": close_ms, "close": rec.iso(close_ms), "status": "done", "strategies": [], "issued": 0,
                 **({"exit_rules": exits} if exits else {}),
                 **({"failed": failed} if failed else {})}
        _note_close(root, entry)
        _note_next(root, now_ms)
        armed.write_view(root, [])                      # nothing in service: nothing watched
        _end_pass(root, close_ms)
        return entry
    #: ONE PASS, ONE READ (lot 3): the observed versions judged with the active ones; their plans returned to the
    #: caller, never written here — this folder is the circuit's, and the pass record names the active ones only
    seen, kept = {}, {}
    issued, why = _judge_all(root, docs + watched, now_ms=now_ms, read=read, contexts=contexts, pacer=pacer, oi_at=oi_at,
                             klines=klines, observed=seen, kept=kept, approval=approval, sleep=sleep)
    if four:
        recheck(root, now_ms=now_ms, read=read, contexts=contexts, pacer=pacer, oi_at=oi_at, readings=kept)
    elif issued:
        #: A RECOMMENDATION ISSUED AT AN HOUR THAT IS NO 4H CLOSE: its page's rules read again (« Now ») and its 4h
        #: candles kept at this pass, not at the next 4h close
        recheck(root, now_ms=now_ms, read=read, contexts=contexts, pacer=pacer, oi_at=oi_at, readings=kept)
    keep_entry_candles(root, now_ms=now_ms, read=read, pacer=pacer,
                       have={c: (x.candles or {}).get("1h") for c, x in kept.items()})
    entry = {"close_ms": close_ms, "close": rec.iso(close_ms), "status": "done", "issued": issued,
             "strategies": [{"id": d["id"], "version": d["version"], "sha256": doc.fingerprint(d),
                             **({"judged": due(d, close_ms) or "pending"} if doc.last_closed(d) else {})} for d in docs],
             "not_issued": {k: v for k, v in why.items() if k not in seen}, **({"exit_rules": exits} if exits else {}),
                 **({"failed": failed} if failed else {})}
    _note_close(root, entry)
    _note_next(root, now_ms, close_ms if docs else None)
    #: MARKETS' « WATCHING » (lot 5): the armed configurations of the versions in service, for the pages
    armed.write_view(root, docs)
    _end_pass(root, close_ms)
    return dict(entry, observed=seen) if watched else entry


def scan_now(root, ident: str, coins, *, now_ms: int, read, contexts, pacer=None, oi_at=None, klines=None,
             requested_at=None, telegram: bool = True, approval=None, sleep=None) -> dict:
    """SCAN NOW: the active strategy `ident` alone, on `coins` only, judged on the last 4h close — a version on its
    units' closes on the last close of each of its units, under the pass's rules (timeframe mandate §3.7): it can
    arm a configuration and enter it in one request; recorded « manual » — the close's automatic pass still runs.
    Refused when it is not active."""
    docs = [d for d in active_documents(root) if d["id"] == ident]
    close_ms = now_ms // (HOUR if docs and doc.last_closed(docs[0]) else H4) * (HOUR if docs and doc.last_closed(docs[0]) else H4)
    if not docs:
        entry = {"close_ms": close_ms, "close": rec.iso(close_ms), "status": "manual", "strategy": ident, "coins": list(coins),
                 "refused": "not active", "issued": 0, "requested_at": requested_at, "at": rec.iso(now_ms)}
        _note_close(root, entry)
        return entry
    _expire(root, now_ms)
    outside = {}
    issued, why = _judge_all(root, docs, now_ms=now_ms, read=read, contexts=contexts, pacer=pacer, oi_at=oi_at, klines=klines,
                             only=set(coins), outside=outside, telegram=telegram, approval=approval, sleep=sleep)
    d = docs[0]
    entry = {"close_ms": close_ms, "close": rec.iso(close_ms), "status": "manual", "strategy": ident, "issued": issued,
             "coins": list(coins), "outside": sorted(outside.get(ident, [])), "telegram": telegram,
             "version": d["version"], "sha256": doc.fingerprint(d), "not_issued": why,
             "requested_at": requested_at, "at": rec.iso(now_ms)}
    _note_close(root, entry)
    return entry


REQUESTS = "scan-requests"


MAX_SCAN = 10


def request_scan(root, ident: str, coins, *, now: str, telegram: bool = True) -> dict:
    """The editor's part of SCAN NOW: a request file, nothing judged here — the engine's own
    unit takes it (a path unit watches the folder). Refused when the strategy is not active,
    and without 1 to 10 markets: never a scan of everything."""
    if ident not in store.running(root):
        raise store.StoreRefusal("only an active strategy is scanned")
    coins = list(dict.fromkeys(str(c).strip() for c in (coins or []) if str(c).strip()))
    if not 1 <= len(coins) <= MAX_SCAN:
        raise store.StoreRefusal(f"1 to {MAX_SCAN} markets")
    import os
    import tempfile
    d = _dir(root) / REQUESTS
    d.mkdir(parents=True, exist_ok=True)
    req = {"strategy": ident, "coins": coins, "requested_at": now, "telegram": bool(telegram)}
    #: WHOLE OR NOT AT ALL (review 2026-10-10): written under a name the path unit does not watch,
    #: then renamed — the service never reads half a request
    fd, tmp = tempfile.mkstemp(dir=d, prefix=".req-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w") as f:
            f.write(json.dumps(req))
        os.replace(tmp, d / f"{ident}.json")
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
    return req


def pending(root, ident: str) -> "dict | None":
    p = _dir(root) / REQUESTS / f"{ident}.json"
    try:
        return json.loads(p.read_text())
    except (OSError, ValueError):
        return None


def claim_requests(root) -> list:
    """Each request taken once, by one run: renamed out of the watched folder first, then read
    (a failed scan is not retried). An unreadable one is set aside under `rejected/` and recorded
    as a refused scan — said in the Builder, never silently dropped."""
    import os
    import time as _time
    d = _dir(root) / REQUESTS
    out = []
    for p in sorted(d.glob("*.json")) if d.exists() else []:
        taken = d / "taken" / f"{p.stem}-{_time.time_ns()}.json"
        taken.parent.mkdir(exist_ok=True)
        try:
            os.replace(p, taken)                         # one run takes it; another finds it gone
        except FileNotFoundError:
            continue
        try:
            req = json.loads(taken.read_text())
            if not isinstance(req, dict) or not isinstance(req.get("strategy"), str):
                raise ValueError("not a request")
        except (OSError, ValueError):
            (d / "rejected").mkdir(exist_ok=True)
            os.replace(taken, d / "rejected" / taken.name)
            now_ms = int(_time.time() * 1000)
            _note_close(root, {"close_ms": now_ms // H4 * H4, "close": rec.iso(now_ms // H4 * H4), "status": "manual",
                               "strategy": p.stem, "refused": "unreadable request", "issued": 0, "at": rec.iso(now_ms)})
            continue
        taken.unlink()
        out.append(req)
    return out


def last_scan(root, ident: str) -> "dict | None":
    return next((c for c in reversed(closes(root)) if c["status"] == "manual" and c.get("strategy") == ident), None)


#: THE BOUNDED RE-READ OF A CANDLE NOT SERVED (§3.1): two, 30 s apart
REREADS, REREAD_S = 2, 30


def _judge_all(root, docs, *, now_ms, read, contexts, pacer, oi_at, klines, only=None, outside=None, telegram=True,
               kept=None, observed=None, approval=None, sleep=None) -> tuple:
    """Every doc on its markets — or, for a scan, on its markets among `only` (the others named in `outside`);
    `kept`, when given, receives each market's reading. With `observed` (a dict), the observed versions among `docs`
    put their plans there, never in the circuit's folder."""
    from openinterests.research import activations
    watched = set(activations.observed(root)) if observed is not None else set()
    from . import preview
    close_ms = now_ms // H4 * H4
    issued_at = rec.iso(now_ms)
    ctx = contexts(pacer=pacer, sizes=True)
    if only is not None:                                 # the names typed, as Hyperliquid serves them
        only = set(preview.resolve(sorted(only), ctx.get("ctx") or {}))

    hour = now_ms // HOUR * HOUR

    def markets(d):
        u = universe(d, ctx)
        #: ONLY THE ENTRY'S UNIT CLOSED (§4): the markets armed alone, their universe judged again at the entry —
        #: and those whose judgment waits for a candle; nothing of it closed: these alone
        if only is None and d["id"] not in watched and doc.last_closed(d):
            if due(d, hour) == "configuration":            # the universe, and the armed markets that left it
                return sorted(set(u) | {c for c in armed.markets(root, d) if c in (ctx.get("ctx") or {})})
            got = armed.markets(root, d, hour) if due(d, hour) == "entry" else armed.pending(root, d, hour)
            return [c for c in got if c in (ctx.get("ctx") or {})]
        if only is None:
            return u
        if outside is not None:
            outside[d["id"]] = sorted(set(only) - set(u))
        return [c for c in u if c in only]
    coins = sorted({c for d in docs for c in markets(d)})

    def read_markets(coins):
        extra = {} if klines is None else {"klines": klines}
        return preview.readings(
            coins, root=root, now_ms=now_ms, read=read, contexts=contexts, pacer=pacer, oi_at=oi_at,
            cvd=preview.cvd_intervals(*docs), intraday=preview.candle_intervals(*docs), deep=preview.ema_units(*docs),
            spot=preview.spot_intervals(*docs),
            comparators_4h=preview.needs_4h_comparators(*docs), oi_windows=preview.capture_needs(*docs)[0],
            funding_24h=preview.capture_needs(*docs)[1], limit=len(coins), ctx=ctx, one_thread=True,
            compare=preview.needs_comparators(*docs), **extra)[0]
    readings = read_markets(coins) if coins else {}
    full = {}

    def daily_full(coin):
        if coin not in full:
            try:
                full[coin] = preview._closed(read(coin, "1d", now_ms - preview.FULL_HISTORY_DAYS * DAY, now_ms, pacer=pacer),
                                             DAY, close_ms)
            except Exception:                            # noqa: BLE001 — a missing history is named by the plan
                full[coin] = []
        return full[coin]

    every = recommendations(root)
    known = {r["id"] for r in every}

    def held_for(d):
        """THE ENTRY HELD BACK (timeframe mandate §3.4): a trade running on the market, the configuration consumed
        by a fill, or one of its recommendations still to decide or in flight."""
        from openinterests.research import recommendations as _recs

        def held(coin, cid):
            #: DISMISSED (Builder cadrage 42, § 1): the Setup watched and dismissed is never entered
            if any(w["strategy"]["id"] == d["id"] and w["instrument"] == coin
                   and (w.get("configuration") or {}).get("id") == cid and _recs.dismissed(w)
                   for w in rec_waiting.waiting(root)):
                return "dismissed by you"
            #: AN AUTHORISED WAIT IS ITS ENTRY (Mainnet readiness plan, M3): at the trigger close the engine issues
            #: nothing more — the wait is marked `triggered`, once; the trader sends it. One execution
            for w in rec_waiting.waiting(root):
                if (w["strategy"]["id"] == d["id"] and w["instrument"] == coin and w["status"] == rec_waiting.WAITING
                        and (w.get("configuration") or {}).get("id") == cid
                        and rec_waiting.authorised(root, approval, w)):
                    if not any(e.get("kind") == "triggered" for e in w["events"]):
                        w["events"].append({"at": issued_at, "kind": "triggered", "close_ms": hour})
                        rec_waiting.write_waiting(root, w)
                    return "authorised before the trigger: the trader sends it"
            if any(x["instrument"] == coin and _running(root, x) for x in every):
                return f"a trade runs on {coin}"
            same = [x for x in every if x["strategy"]["id"] == d["id"] and x["instrument"] == coin
                    and (x.get("configuration") or {}).get("id") == cid]
            if any(_recs.filled(root, x["id"]) for x in same):
                return "the configuration was consumed by a fill"
            if any(x["status"] == "open" and x["valid_until_ms"] > now_ms
                   and _recs.outstanding(root, approval, x, now_ms=now_ms) for x in same):
                return "a recommendation of this configuration is still open"
            return None
        return held

    def sealed_for(d):
        """AN AUTHORISED WAIT ON A FIXED LEVEL (M3, revision 4): the value confirmed, the one its trigger is judged on —
        a new value of its definition never triggers it; unknown is never authorised."""
        def sealed(coin):
            for w in rec_waiting.waiting(root):
                s = w.get("waiting") or {}
                if (w["strategy"]["id"] == d["id"] and w["instrument"] == coin and w["status"] == rec_waiting.WAITING
                        and s.get("sealed") and rec_waiting.authorised(root, approval, w)):
                    return {"configuration": (w.get("configuration") or {}).get("id"), "index": s["index"],
                            "level": s["level"]}
            return None
        return sealed

    def invalidated_for(d):
        """A CONFIGURATION INVALIDATED (§3.5): each of its recommendations still to decide carries it once — Approve
        and Confirm then refuse it (`recommendations.setup_refusal`); one sent or filled keeps its frozen rules."""
        from openinterests.research import recommendations as _recs

        def invalidated(coin, cid, why):
            for x in every:
                if (x["strategy"]["id"] == d["id"] and x["instrument"] == coin and x["status"] == "open"
                        and (x.get("configuration") or {}).get("id") == cid and not _recs.filled(root, x["id"])
                        and not any(e.get("kind") == _recs.SETUP_INVALIDATED for e in x["events"])):
                    x["events"].append({"at": issued_at, "kind": _recs.SETUP_INVALIDATED, "why": why, "close_ms": hour})
                    (_dir(root) / f"{x['id']}.json").write_text(json.dumps(x, sort_keys=True, indent=1) + "\n")
        return invalidated

    def consumed_for(d):
        from openinterests.research import recommendations as _recs
        #: A SETUP DISMISSED IS NO LONGER WATCHED (Builder cadrage 42, § 1): consumed as a fill consumes it
        return lambda coin, cid: any(
            x["strategy"]["id"] == d["id"] and x["instrument"] == coin
            and (x.get("configuration") or {}).get("id") == cid and _recs.filled(root, x["id"]) for x in every) or any(
            w["strategy"]["id"] == d["id"] and w["instrument"] == coin
            and (w.get("configuration") or {}).get("id") == cid and _recs.dismissed(w) for w in rec_waiting.waiting(root))
    issued, why = 0, {}

    def issue(d, mine) -> dict:
        """The version `d` judged on the readings `mine`, its recommendations written; its markets' states."""
        nonlocal issued
        states = {}
        if doc.last_closed(d):
            waits = {} if d["id"] not in watched and cf.read(d)["entry"]["kind"] == "trigger" else None
            recs, notes = judge_armed(d, mine, root=root, sizes=ctx.get("sizes") or {}, daily_full=daily_full,
                                      close_ms=hour, issued_at=issued_at, observed=d["id"] in watched,
                                      held=held_for(d), states=states,
                                      invalidated=None if d["id"] in watched else invalidated_for(d), waits=waits,
                                      sealed=sealed_for(d))
            if d["id"] not in watched:
                armed.update(root, d, states, close_ms=hour, consumed=consumed_for(d))
                _refresh_options(root, d, mine, every, sizes=ctx.get("sizes") or {}, close_ms=hour)
            if waits is not None:
                _keep_waits(root, d, mine, states, waits, approval=approval)
        else:
            recs, notes = judge(d, mine, root=root, sizes=ctx.get("sizes") or {}, daily_full=daily_full,
                                close_ms=close_ms, issued_at=issued_at, observed=d["id"] in watched)
        said = why.setdefault(d["id"], {})
        for c in mine:
            said.pop(c, None)
        said.update(notes)
        if d["id"] in watched:
            observed[d["id"]] = {"close": rec.iso(close_ms), "at": issued_at, "version": d["version"],
                                 "sha256": doc.fingerprint(d), "plans": recs, "not_issued": notes}
            return states
        for r in recs:
            if r["id"] in known:                         # one recommendation per signal
                continue
            if not telegram:                             # a scan without Telegram: no card, ever
                r["telegram"] = False
            known.add(r["id"])
            if _write_new(root, r):                      # a scan or a pass at the same time: the first kept
                issued += 1
        return states
    late = {}
    for d in docs:
        st = issue(d, {c: readings[c] for c in markets(d) if c in readings})
        if [c for c, a in st.items() if a.get("missing")]:
            late[d["id"]] = (d, [c for c, a in st.items() if a.get("missing")])
    #: A CANDLE NOT SERVED (§3.1): its markets alone read again within the pass, twice 30 s apart — the others
    #: judged already, without waiting
    for _ in range(REREADS):
        wanted = sorted({c for _d, cs in late.values() for c in cs})
        if not wanted or sleep is None:
            break
        sleep(REREAD_S)
        try:
            fresh = read_markets(wanted)
        except Exception:                                # noqa: BLE001 — still undecidable, named; the next pass reads
            break
        readings.update(fresh)
        nxt = {}
        for ident, (d, cs) in late.items():
            st = issue(d, {c: fresh[c] for c in cs if c in fresh})
            still = [c for c in cs if (st.get(c) or {}).get("missing")]
            if still:
                nxt[ident] = (d, still)
        late = nxt
    if kept is not None:
        kept.update(readings)
    return issued, why


#: THE 4H CANDLES KEPT FOR A RECOMMENDATION'S PAGE: as many days as the engine reads
KEPT_DAYS = 40


def live_recommendations(root, now_ms: int) -> list:
    """The recommendations open and still valid, or filled and not exited (a trade running)."""
    return [r for r in recommendations(root) if r.get("status") == "open" and (r["valid_until_ms"] > now_ms or _running(root, r))]


def _running(root, r: dict) -> bool:
    """A trade runs on the recommendation `r`: filled, not exited."""
    from openinterests.research import recommendations as _recs
    ev_ = _recs.events_of(root, r["id"])
    return any(e.get("kind") == "filled" for e in ev_) and not any(e.get("kind") == "exit" for e in ev_)


def keep_candles(root, *, now_ms: int, read, pacer=None, have=None) -> list:
    """THE CANDLES OF EVERY MARKET WITH AN OPEN RECOMMENDATION OR A TRADE RUNNING (2026-10-13: IO's page read the
    candles Momentum's detection had stopped writing): the closed 4h candles, from `have` (this close's reads) or
    one read each, kept where the pages read them (`chart.save_candles`). A failed read keeps the former file."""
    from openinterests.research.momentum_breakout import chart
    close_ms = now_ms // H4 * H4
    done = []
    for coin in sorted({r["instrument"] for r in live_recommendations(root, now_ms)}):
        cs = (have or {}).get(coin)
        if not cs:
            try:
                cs = read(coin, "4h", now_ms - KEPT_DAYS * DAY, now_ms, pacer=pacer)
            except Exception:                            # noqa: BLE001 — the former file stays, said stale on the page
                continue
        cs = [k for k in cs if k["t"] + H4 <= close_ms]
        if cs:
            chart.save_candles(root, {coin: cs}, close_ms=close_ms)
            done.append(coin)
    return done


def keep_entry_candles(root, *, now_ms: int, read, pacer=None, have=None) -> list:
    """THE 1H CANDLES OF EVERY LIVE RECOMMENDATION ENTERED ON 1H (timeframe mandate: its card's picture on its entry's
    unit), at each pass: this pass's reads (`have`) or one read each, the last 300 closed ones kept beside the 4h
    ones (`chart.save_candles`). A failed read keeps the former file — the picture then falls back on the 4h."""
    from openinterests.research.momentum_breakout import chart
    close_ms = now_ms // HOUR * HOUR
    done = []
    for coin in sorted({r["instrument"] for r in live_recommendations(root, now_ms)
                        if (r.get("trigger") or {}).get("timeframe") == "1h"}):
        cs = ((have or {}).get(coin) or {}) if isinstance((have or {}).get(coin), list) else None
        if not cs:
            try:
                cs = read(coin, "1h", now_ms - 302 * HOUR, now_ms, pacer=pacer)
            except Exception:                            # noqa: BLE001 — the former file stays
                continue
        cs = [k for k in cs if k["t"] + HOUR <= close_ms][-300:]
        if cs:
            chart.save_candles(root, {coin: cs}, close_ms=close_ms, interval="1h")
            done.append(coin)
    return done


#: WHAT EACH LIVE RECOMMENDATION'S RULES READ AT THE LAST CLOSE (Vincent, 2026-10-13, the trade page's Checklist):
#: its version's criteria judged again on this close's reads — a page shows the CONDITIONS among them, never an
#: event again (`trade_top.ROLES`); nothing here changes a recommendation, a plan or an order
NOW_FILE = "now.json"


def recheck(root, *, now_ms: int, read, contexts, pacer=None, oi_at=None, readings=None) -> dict:
    """`{"close_ms", "recs": {rec id: [{element, state, value, at_ms}]}}`, written to `recommendations/now.json`,
    from this close's `readings` or one bounded read of the markets they miss; the candles kept too
    (`keep_candles`). A market unread has no entry: the page says its rules stale, never a guess."""
    from . import preview
    close_ms = now_ms // H4 * H4
    live = live_recommendations(root, now_ms)
    docs = {}
    for r in live:
        try:
            docs[r["id"]] = store.load(root, r["strategy"]["id"], r["strategy"]["version"])
        except Exception:                                # noqa: BLE001 — no version, no rule to read
            continue
    have = dict(readings or {})
    missing = sorted({r["instrument"] for r in live if r["id"] in docs} - set(have))
    if missing:
        ds = list(docs.values())
        try:
            got, _i, _c = preview.readings(
                missing, root=root, now_ms=now_ms, read=read, contexts=contexts, pacer=pacer, oi_at=oi_at,
                intraday=preview.candle_intervals(*ds), deep=preview.ema_units(*ds), compare=preview.needs_comparators(*ds),
                comparators_4h=preview.needs_4h_comparators(*ds),
                oi_windows=preview.capture_needs(*ds)[0], funding_24h=preview.capture_needs(*ds)[1], limit=len(missing),
                one_thread=True)
            have.update(got)
        except Exception:                                # noqa: BLE001 — unread: no entry
            pass
    out = {}
    for r in live:
        rd, d = have.get(r["instrument"]), docs.get(r["id"])
        if rd is None or d is None:
            continue
        got = ev.evaluate(d, rd)
        out[r["id"]] = [dict({"element": v.element, "state": v.state, "value": v.value, "at_ms": v.at_ms},
                             **({} if i is None else {"criterion": i, **_gaps(rd, d["selection"]["criteria"][i])}))
                        for i, v in [(None, got["universe"]), *enumerate(got["verdicts"])] if v.state != ev.OFF]
    doc_ = {"close_ms": close_ms, "recs": out}
    p = _dir(root) / NOW_FILE
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(json.dumps(doc_, sort_keys=True, default=str))
    import os
    os.replace(tmp, p)
    keep_candles(root, now_ms=now_ms, read=read, pacer=pacer,
                 have={c: x.four_hours for c, x in have.items() if isinstance(x.four_hours, list) and x.four_hours})
    return doc_


def _write_new(root, r: dict) -> bool:
    """THE FIRST RECORD OF A SIGNAL IS KEPT (review 2026-10-10): written whole to a temporary file,
    then linked to its name — refused if the name exists, so a scan and a pass at the same time
    never overwrite each other (nor a scan's « Don't send »), and no reader sees half a file."""
    import os
    import tempfile
    d = _dir(root)
    d.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=d, prefix=".new-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w") as f:
            f.write(json.dumps(r, sort_keys=True, indent=1) + "\n")
        try:
            os.link(tmp, d / f"{r['id']}.json")
        except FileExistsError:
            return False
        return True
    finally:
        os.unlink(tmp)


def _expire(root, now_ms: int) -> None:
    from openinterests.research import recommendations as _recs
    for r in recommendations(root):
        #: A RECOMMENDATION WITH A FILL IS NOT EXPIRED: its trade runs to its own end
        if r["status"] == "open" and r["valid_until_ms"] <= now_ms and not _recs.filled(root, r["id"]):
            r["status"] = "expired"
            r["events"].append({"at": rec.iso(now_ms), "kind": "expired"})
            (_dir(root) / f"{r['id']}.json").write_text(json.dumps(r, sort_keys=True, indent=1) + "\n")


#: the candle intervals the reader serves, by the entry's timeframe
_INTERVALS = {"1h": "1h", "4h": "4h", "Daily": "1d"}


def fails(root, *, now_ms: int, read, pacer=None) -> dict:
    """THE CONTRACT'S FAILURES, JUDGED AT THE CLOSE (Builder cadrage 42, § 2; R1): for each recommendation of a version in
    the new form, open and not filled, the first close of a failure's unit after its issue beyond its level writes
    « failed » on it, once — Approve and Confirm then refuse it, and the trader cancels its order resting, what filled
    meanwhile kept by its stop and Target (`recommendations.setup_refusal`). Mainnet's closed candles; a read that fails
    writes nothing and is named (`{id: why}`), the next close reads again."""
    from openinterests.research import recommendations as _recs
    out = {}
    for r in recommendations(root):
        facts = (r.get("ends") or {}).get("fails") or ()
        if not _recs.endless(r) or r.get("status") != "open" or any(e.get("kind") == _recs.FAILED for e in r["events"]):
            continue
        if any(e.get("kind") == "filled" for e in _recs.events_of(root, r["id"])):
            continue
        issued = rec.ms(r["close"])
        long = r["direction"] != "short"
        hit = None
        for x in facts:
            step = cf.STEP[x["unit"]]
            try:
                rows = read(r["instrument"], _INTERVALS[x["unit"]], issued - step, now_ms, pacer=pacer)
            except Exception as exc:                     # noqa: BLE001 — unread is never « holds »: named, read again
                out[r["id"]] = f"{x['unit']} candles not read: {type(exc).__name__}"
                continue
            level = D(x["level"])
            k = next((c for c in rows if issued < int(c["t"]) + step <= now_ms
                      and (D(str(c["c"])) < level if long else D(str(c["c"])) > level)), None)
            if k is not None and (hit is None or int(k["t"]) + step < hit[1]):
                hit = (f"{x['what']} failed · {cf.WORDS[x['unit']]} close {D(str(k['c'])).normalize():f} "
                       f"{'<' if long else '>'} {x['level']}", int(k["t"]) + step)
        #: A PRICE PAST ITS STOP OR ITS TARGET (Builder cadrage 42, § 2; the self-review of B8: without a validity, a
        #: proposal past them stayed listed until the next gesture): the first closed 1H candle after its issue whose low
        #: reaches the stop or whose high reaches the Target (a Short, the mirror) withdraws it — said once, as a failure
        try:
            rows = read(r["instrument"], "1h", issued - HOUR, now_ms, pacer=pacer)
        except Exception as exc:                         # noqa: BLE001 — unread is never « holds »: named, read again
            out.setdefault(r["id"], f"1h candles not read: {type(exc).__name__}")
            rows = []
        stop, target = D(str(r["stop"])), D(str(r["target"]["price"]))
        from openinterests.research.momentum_breakout import chart as _chart
        px = lambda x: f"{x.quantize(D(1).scaleb(-_chart.price_decimals(x)))}"   # noqa: E731 — as Hyperliquid quotes it
        for c in rows:
            end = int(c["t"]) + HOUR
            if not issued < end <= now_ms or (hit is not None and end >= hit[1]):
                continue
            lo, hi = D(str(c["l"])), D(str(c["h"]))
            got = ((lo <= stop and f"the stop was reached before the entry · 1H low {px(lo)} ≤ {px(stop)}")
                   or (hi >= target and f"the Target was reached before the entry · 1H high {px(hi)} ≥ "
                                        f"{px(target)}")) if long else (
                   (hi >= stop and f"the stop was reached before the entry · 1H high {px(hi)} ≥ {px(stop)}")
                   or (lo <= target and f"the Target was reached before the entry · 1H low {px(lo)} ≤ "
                                        f"{px(target)}"))
            if got:
                hit = (got, end)
                break
        if hit is not None:
            r["events"].append({"at": rec.iso(now_ms), "kind": _recs.FAILED, "why": hit[0], "close_ms": hit[1]})
            (_dir(root) / f"{r['id']}.json").write_text(json.dumps(r, sort_keys=True, indent=1) + "\n")
            out[r["id"]] = hit[0]
    return out


def watch(root, *, now_ms: int, read, pacer=None) -> dict:
    """THE THESIS, WATCHED AT THE CLOSE (lot 6b): for each recommendation in a trade whose rule is a structural
    exit, the first close of its timeframe after the fill beyond its frozen level writes « thesis invalid » on
    the recommendation — an event, nothing sent: the circuit alone closes. Mainnet's closed candles only; a read
    that fails writes nothing and is named (`{id: why}`), the next close reads again from the fill."""
    from openinterests.research import exit_rules as xr
    from openinterests.research import recommendations as _recs
    out = {}
    passed = {c["close_ms"] for c in closes(root) if c.get("status") == "done"}
    for r in recommendations(root):
        rule = r.get("exit_rule")
        if xr.kind(rule) != xr.STRUCTURAL:
            continue
        events = _recs.events_of(root, r["id"])
        fill = next((e for e in reversed(events) if e.get("kind") == "filled"), None)
        if fill is None or any(e.get("kind") == "exit" and e.get("intention_id") == fill.get("intention_id")
                               for e in events):
            continue
        if any(e.get("kind") == xr.INVALID and e.get("intention_id") == fill.get("intention_id") for e in r["events"]):
            continue
        step = xr.STEP_MS[rule["timeframe"]]
        #: ON ITS UNIT'S CLOSES (timeframe mandate §3.6, one hourly timer): read when its unit closed at this hour, or
        #: when the pass of its last close is missing — never every hour for a Daily rule
        last = now_ms // step * step
        if last != now_ms // HOUR * HOUR and last in passed:
            continue
        try:
            rows = read(r["instrument"], _INTERVALS[rule["timeframe"]], int(fill["at_ms"]) - step, now_ms, pacer=pacer)
        except Exception as exc:                         # noqa: BLE001 — unread is never « held »: named, read again
            out[r["id"]] = f"{rule['timeframe']} candles not read: {type(exc).__name__}"
            continue
        k = xr.first_beyond(rule, rows, int(fill["at_ms"]), now_ms)
        if k is None:
            #: THE THESIS HOLDS, WRITTEN (swing trader experience mandate §1, lot 3): the last close of its unit read since
            #: the fill, its value and the level — once per close; the page says « holds » only on such a fact
            done = [c for c in rows if int(fill["at_ms"]) < int(c["t"]) + step <= now_ms]
            if done and not any(e.get("kind") == xr.CHECKED and e.get("intention_id") == fill.get("intention_id")
                                and e.get("close_ms") == int(done[-1]["t"]) + step for e in r["events"]):
                r["events"].append({"at": rec.iso(now_ms), "kind": xr.CHECKED, "holds": True,
                                    "intention_id": fill.get("intention_id"), "close_ms": int(done[-1]["t"]) + step,
                                    "close": str(done[-1]["c"]), "level": rule["price"], "timeframe": rule["timeframe"]})
                (_dir(root) / f"{r['id']}.json").write_text(json.dumps(r, sort_keys=True, indent=1) + "\n")
            continue
        r["events"].append({"at": rec.iso(now_ms), "kind": xr.INVALID, "intention_id": fill.get("intention_id"),
                            "close_ms": int(k["t"]) + step, "close": str(k["c"]), "level": rule["price"],
                            "timeframe": rule["timeframe"]})
        (_dir(root) / f"{r['id']}.json").write_text(json.dumps(r, sort_keys=True, indent=1) + "\n")
        out[r["id"]] = "thesis invalid"
    return out
