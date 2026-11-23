"""THE PLAN FICHE — the one data format the plans, the follow, the dashboard
and Telegram share. Momentum Breakout Swing, mandate §3, §3bis, §5, §7.

OWNERSHIP. This module and `plan.schema.json` are the lead builder's; the
plan builder, the follow, the pages and the Telegram texts import them and
never redefine a field. A change of format is a change here, with its
schema regenerated and its tests.

SEVERAL WRITERS, ONE FICHE. The follow, the admin (declared execution,
reference capital) and the decision flow all write fiches: every change
goes through `Store.update`, a read-modify-write under an exclusive lock
per plan, never a blind overwrite.

ONE FICHE PER ISSUED PLAN, kept for good (mandate §3bis, retention): its
decision values, its follow events, its declared execution and its two
outcomes — the plan's reference outcome and, when taken, the trade's own.
Raw follow data (the per-second stream, the per-minute summary) roll in
`follow/<plan_id>/` and are not part of the fiche.

CONVENTIONS. Prices, sizes, dollars and fractions are decimal STRINGS;
instants are ISO 8601 UTC strings with milliseconds (`at`), converted by
`iso` and `ms`. No field carries a target, a partial exit or a forecast
reward-to-risk: the schema forbids them by construction (`FORBIDDEN`).
`stop_distance_pct` is internal and never displayed.
"""
from __future__ import annotations

import fcntl
import gzip
import json
import os
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path

SCHEMA = "momentum-breakout-plan/3"
SPECIALIST = "momentum-breakout-swing"
#: THE STRATEGIES' VERSION MOMENTUM'S OWN ENGINE RAN, which made every former plan (`trader.strategy_of`)
IN_SERVICE_VERSION = 6
#: RULES v2 (Vincent, 2026-09-30): the market-cap criterion is removed, and
#: every tradable perpetual on every Hyperliquid market is scanned. Each plan
#: keeps the version that produced it (`version`).
RULES_VERSION = 2
#: RULES v3 (Vincent, 2026-10-01): the 4h close above a confirmed pivot high,
#: in a Daily context (`pivot4h.py`, `docs/machine/MOMENTUM-RULES-V3.md`).
RULES_V3 = 3
SCHEMA_PATH = Path(__file__).with_name("plan.schema.json")
DAY_MS = 86_400_000
STREAM_KEPT_MS = 7 * DAY_MS
MINUTES_KEPT_MS = 30 * DAY_MS

#: Words no key of a fiche may contain (mandate §5, §10). « target » and the
#: Target's partial sale are allowed since rules v3 (Vincent, 2026-10-02:
#: every proposed plan carries an entry, an invalidation and a numeric
#: Target); a forecast reward-to-risk ratio stays forbidden.
FORBIDDEN = ("tp1", "tp2", "take_profit", "reward", "ratio")

STATUS = ("active", "closed")
#: WHERE A DECLARED EXECUTION TOOK PLACE, frozen on the declaration (Vincent,
#: 2026-09-30), so that its status stays exact after any move to Mainnet.
VENUES = ("Hyperliquid Testnet", "Hyperliquid Mainnet")
#: Executions are declared on Testnet today.
EXECUTION_VENUE = "Hyperliquid Testnet"
#: The follow reads Mainnet mark prices: only a trade executed there has a
#: result it can measure. A Testnet trade's R is never computed nor shown.
PRICE_VENUE = "Hyperliquid Mainnet"


def venue_shown(venue: str) -> str:
    """A DECLARED VENUE AS A PAGE OR A MESSAGE SAYS IT (Vincent, 2026-11-22: « On n'affiche jamais "Mainnet" dans le
    produit »): the recorded value stays exact; Mainnet's is said « Hyperliquid »."""
    return "Hyperliquid" if venue == PRICE_VENUE else venue


CHOICES = ("pending", "approved", "rejected", "expired")
EXECUTION_STATES = ("not entered", "declared")
EXIT_REASONS = ("initial stop", "trailing stop", "stop crossed during interruption",
                "14-day limit", "sold by hand", "target")
RESULT_STATES = ("open", "provisional", "final", "incomplete")
INTERRUPTION_EFFECTS = ("none", "exit at first observable price", "incomplete")
EVENT_KINDS = ("issued", "plus_2r", "trailing_update", "interruption", "exit",
               "incomplete", "decision", "execution_declared", "outcome", "sent",
               "not_sent", "notified", "entry_closed", "target_reached", "triggered",
               "invalidated", "expired_before_entry", "sale_declared")
#: THE KINDS OF A TARGET (`targets.py`): an observed level, or a Fibonacci
#: extension on confirmed anchors in price discovery.
TARGET_KINDS = ("previous week high", "previous month high", "weekly swing high",
                "Hyperliquid all-time high", "structure projection 1.0",
                "Fibonacci 1.272 extension", "Fibonacci 1.618 extension",
                "Fibonacci 2.618 extension")
LEVEL_KINDS = ("previous week high", "previous week low", "previous month high",
               "previous month low", "weekly swing high", "weekly swing low",
               "Hyperliquid all-time high")
#: THE ENTRY'S STATES (rules v3, anticipated): waiting for the price to cross
#: the entry level; triggered (the reference entered); closed for good —
#: invalidated at the stop, the Target reached, or expired before any entry.
ENTRY_STATES = ("waiting", "triggered", "invalidated", "target reached",
                "expired before entry", "withdrawn")
#: WHY A DECLARED EXECUTION IS OFF-PLAN (rules v3): recorded, never refused.
OFF_PLAN = ("above the plan's maximum price", "stop more than 10 % below the fill",
            "plan closed before the fill", "not approved", "fill under the entry level")
MAX_BASES = ("plan price + 0.5 R", "10 % stop limit", "under a credible resistance",
             "2R to the Target")

# -- the specification: one source for the validator and the JSON Schema -----

DEC, INT, STR, TIME, BOOL = "decimal", "integer", "string", "time", "boolean"


def opt(kind):
    """A field that may be null."""
    return ("nullable", kind)


def enum(*values):
    return ("enum", values)


def listof(kind):
    return ("list", kind)


def added(kind):
    """A field added after fiches were written: absent from those, read as
    empty — they are never rewritten for it (migration on reading)."""
    return ("added", kind)


RESULT = {"state": enum(*RESULT_STATES),
          "exit": opt({"reason": enum(*EXIT_REASONS), "at": TIME, "price": DEC}),
          "gross_r": opt(DEC), "fees_usd": opt(DEC), "funding_usd": opt(DEC),
          "net_usd": opt(DEC), "final_r_net": opt(DEC),
          "missing": listof(STR), "incomplete_from": opt(TIME), "incomplete_reason": opt(STR),
          #: RULES v3: the third sold at the Target, at the first observable
          #: price at or above it; null until then, and for rules v2.
          "target_sale": opt({"at": TIME, "price": DEC, "share": DEC})}

#: ONE EXECUTION OF THE PLAN: the order Vincent decided, as it filled.
EXECUTION = {"state": enum(*EXECUTION_STATES),
             "suggested": {"at": TIME, "entry_price": DEC, "size": DEC},
             "declared": opt({"at": TIME, "entry_price": DEC, "size": DEC,
                              "confirmed_at": TIME, "venue": enum(*VENUES),
                              "off_plan": listof(enum(*OFF_PLAN))}),
             #: PARTIAL SALES ACTUALLY MADE on the manual trade, declared.
             "sales": listof({"at": TIME, "price": DEC, "size": DEC, "confirmed_at": TIME}),
             "risk_taken_usd": opt(DEC), "risk_taken_pct": opt(DEC)}

FICHE = {
    "schema": enum(SCHEMA),
    "plan_id": STR, "specialist": enum(SPECIALIST), "version": INT,
    "instrument": STR,
    #: THE HYPERLIQUID CONTRACT, EXACTLY: its market (`first` for Hyperliquid's
    #: own, else the deployer's name, e.g. `xyz`) and its symbol as Hyperliquid
    #: names it (`BTC`, `xyz:TSLA`).
    "identity": {"market": STR, "contract": STR},
    "scan_id": STR, "scan_at": TIME, "breakout_day": TIME,
    "rank": INT,
    "filters": listof({"name": STR, "value": STR, "rule": STR, "source": STR, "read_at": TIME}),
    "score": opt({"total": DEC, "total_unrounded": DEC, "comparator": enum("BTC", "ETH"),
              "factors": {"relative_volume": DEC, "cleanliness": DEC, "outperformance": DEC,
                          "adx": DEC, "open_interest": DEC, "funding": DEC},
              "relative_volume_estimate": {"value": DEC, "kind": enum("estimate"),
                                           "low": DEC, "high": DEC}}),
    "reference_capital_usd": DEC, "reference_capital_set_at": TIME,
    "entry": {"mode": enum("confirmed", "retest", "conditional"), "price": DEC, "at": TIME,
              "recomputed": BOOL},
    "signal_expires_at": TIME,
    "initial_stop": DEC,
    "risk_pct": DEC, "risk_ref_usd": DEC, "size_ref": DEC,
    "stop_distance_pct": DEC,
    "activation_2r_price": DEC,
    "trailing": {"basis": enum("max(EMA10 4h, lowest low of last 3 4h candles)"),
                 "active": BOOL, "level": opt(DEC), "updated_at": opt(TIME)},
    #: Null for rules v3: no forced exit after 14 days (Vincent, 2026-10-01).
    "time_limit_at": opt(TIME),
    #: THE REFERENCE TAKER RATE, frozen at issuance (Vincent, 2026-09-30): the
    #: first market's 0.045 % convention, or a deployed contract's rate by
    #: Hyperliquid's formula, then not confirmed (`fees.py`).
    "reference_fee": {"taker_rate": DEC, "basis": STR, "confirmed": BOOL},
    "conventions": {"trigger_price": enum("Hyperliquid mark price"),
                    "trailing": enum("closed 4-hour candles"),
                    "gap": enum("first observable price"),
                    "missing": enum("outcome incomplete"),
                    "fees": enum("Hyperliquid taker at entry and at exit (reference_fee)"),
                    "funding": enum("size × oracle price × hourly rate")},
    "status": enum(*STATUS),
    "decision": {"by": enum("Vincent"), "via": enum("existing Telegram approval flow"),
                 "choice": enum(*CHOICES), "at": opt(TIME)},
    "execution": EXECUTION,
    "follow": {"observations": INT, "median_interval_s": opt(DEC), "max_interval_s": opt(DEC),
               "interruptions": listof({"from": TIME, "to": TIME,
                                        "effect": enum(*INTERRUPTION_EFFECTS)})},
    "events": listof({"kind": enum(*EVENT_KINDS), "at": TIME, "detail": STR}),
    "result": RESULT,
    "trade_result": opt(RESULT),
    #: THE PROPOSAL IN THE EXISTING TELEGRAM FLOW (step 4), null until sent:
    #: the card's number, the L4 intention it became, when it was sent and
    #: until when it can be approved, and the scan announcement it followed.
    "approval": opt({"number": INT, "intention_id": STR, "sent_at": TIME,
                     "not_after": TIME, "message_id": INT}),
    #: INDICATIVE TECHNICAL LEVELS (Vincent's GO, 2026-10-01, `levels.py`):
    #: observed on the Hyperliquid contract's Daily candles, and the 20-day
    #: base extended at 1.0 and 1.618 (shown only above the entry);
    #: nothing is sold there. Null when the history could not be read.
    "levels": opt({"source": enum("Hyperliquid Daily candles"), "history_days": INT,
                   "history_from": opt(TIME),
                   "observed": listof({"price": DEC,
                                       "kind": enum("previous week high", "previous week low",
                                                    "previous month high", "previous month low",
                                                    "weekly swing high", "weekly swing low",
                                                    "Hyperliquid all-time high"),
                                       "at": TIME}),
                   "projected": opt({"low": DEC, "low_at": TIME, "high": DEC, "high_at": TIME,
                                     "x1": DEC, "x1618": DEC}),
                   "projected_why": opt(STR)}),
}

#: THE PLAN'S CLOSED TRADES, before the one in `execution` (Vincent, 2026-10-05:
#: « un trade max par market … il doit être possible d'en trigger un autre avec
#: le même plan »): each closed by hand while the plan was still valid, then
#: moved here when the plan was proposed anew under a new number. Absent from
#: a fiche written before — its one execution is then its first trade.
FICHE["trades"] = added(listof({"number": INT, "intention_id": STR, "execution": EXECUTION,
                                "trade_result": opt(RESULT), "closed_at": TIME}))
#: THE RULES-v3 STRUCTURE (null for v2), known when the plan is sent: A the
#: leg's low, B the pivot high above which the entry is conditional, C the
#: higher low under which the stop lies (`pivot4h.structure`).
FICHE["signal"] = opt({"timeframe": enum("4h"),
                       "kind": enum("pivot high, then a higher low"),
                       "entry": DEC, "entry_at": TIME, "low": DEC, "low_at": TIME,
                       "origin": DEC, "origin_at": TIME, "confirmed_at": TIME,
                       "last_close": DEC, "last_close_at": TIME, "detected_at": TIME})
#: THE CONDITIONAL ENTRY (rules v3, null for v2): approvable from the entry
#: level up to `max_price` — the buy limit, the lowest of the price where the
#: stop would lie 10 % away, one step under a credible resistance and the
#: price that leaves 2R to the Target (`plans.buy_limit`) — until it closes for
#: good: invalidated at the stop, the Target reached once, or expired before
#: any entry. `triggered_*`: the reference entry, the first mark within the
#: zone. Written by the reference follow.
FICHE["entry_window"] = opt({"level": DEC, "max_price": DEC, "max_basis": enum(*MAX_BASES),
                             "state": enum(*ENTRY_STATES),
                             "triggered_at": opt(TIME), "triggered_price": opt(DEC),
                             "closed_at": opt(TIME), "closed_price": opt(DEC),
                             "target_reached_at": opt(TIME),
                             "first_above_max_at": opt(TIME)})
#: WHILE A POSITION RUNS: how long it has been held and the funding it has
#: paid so far (hours read; hours still missing named by their count).
RUNNING = {"as_of": TIME, "held_s": INT, "funding_usd": DEC, "funding_hours": INT,
           "missing_hours": INT, "stop": DEC}
FICHE["running"] = opt({"plan": opt(RUNNING), "trade": opt(RUNNING)})
#: THE TARGET (rules v3, Vincent 2026-10-02): the nearest level met above the
#: signal candle's high, or a Fibonacci extension on confirmed anchors in
#: price discovery; one third is recommended for sale there, the trailing
#: stop keeps the rest. Null for rules v2. A rules-v3 signal without one is
#: no plan.
FICHE["target"] = opt({"price": DEC, "kind": enum(*TARGET_KINDS), "level_at": TIME,
                       "source": enum("Hyperliquid Daily candles", "Hyperliquid 4h structure"),
                       "share": enum("1/3"), "r_from_plan": DEC,
                       "anchors": opt({"a": DEC, "a_at": TIME, "b": DEC, "b_at": TIME,
                                       "c": DEC, "c_at": TIME}),
                       #: EVERY OBSERVED LEVEL between the entry and the Target,
                       #: credible or not, and why — never hidden.
                       "obstacles": listof({"price": DEC, "kind": enum(*LEVEL_KINDS), "at": TIME,
                                            "r_from_plan": DEC, "credible": BOOL, "why": STR})})

# -- instants -------------------------------------------------------------------


def iso(ms: int) -> str:
    return datetime.fromtimestamp(ms / 1000, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.") \
        + f"{int(ms) % 1000:03d}Z"


def ms(text: str) -> int:
    dt = datetime.strptime(text, "%Y-%m-%dT%H:%M:%S.%fZ").replace(tzinfo=timezone.utc)
    return int(round(dt.timestamp() * 1000))


# -- validation -----------------------------------------------------------------

def _check(value, spec, path, errors):
    if isinstance(spec, tuple) and spec[0] == "added":
        _check(value, spec[1], path, errors)
        return
    if isinstance(spec, tuple) and spec[0] == "nullable":
        if value is not None:
            _check(value, spec[1], path, errors)
        return
    if isinstance(spec, tuple) and spec[0] == "enum":
        if value not in spec[1]:
            errors.append(f"{path}: {value!r} not in {list(spec[1])}")
        return
    if isinstance(spec, tuple) and spec[0] == "list":
        if not isinstance(value, list):
            errors.append(f"{path}: not a list")
            return
        for i, item in enumerate(value):
            _check(item, spec[1], f"{path}[{i}]", errors)
        return
    if isinstance(spec, dict):
        if not isinstance(value, dict):
            errors.append(f"{path}: not an object")
            return
        for key in value:
            if key not in spec:
                errors.append(f"{path}.{key}: unknown field")
        for key, sub in spec.items():
            if key not in value:
                if not (isinstance(sub, tuple) and sub[0] == "added"):
                    errors.append(f"{path}.{key}: missing")
            else:
                _check(value[key], sub, f"{path}.{key}", errors)
        return
    if spec == DEC:
        try:
            ok = isinstance(value, str) and Decimal(value).is_finite()
        except InvalidOperation:
            ok = False
        if not ok:
            errors.append(f"{path}: {value!r} is not a decimal string")
    elif spec == INT:
        if not isinstance(value, int) or isinstance(value, bool):
            errors.append(f"{path}: {value!r} is not an integer")
    elif spec == STR:
        if not isinstance(value, str):
            errors.append(f"{path}: {value!r} is not a string")
    elif spec == BOOL:
        if not isinstance(value, bool):
            errors.append(f"{path}: {value!r} is not a boolean")
    elif spec == TIME:
        try:
            ms(value)
        except (TypeError, ValueError):
            errors.append(f"{path}: {value!r} is not an ISO UTC instant with milliseconds")


def _forbidden_keys(value, path, errors):
    if isinstance(value, dict):
        for key, sub in value.items():
            if any(word in key.lower() for word in FORBIDDEN):
                errors.append(f"{path}.{key}: forbidden field")
            _forbidden_keys(sub, f"{path}.{key}", errors)
    elif isinstance(value, list):
        for i, sub in enumerate(value):
            _forbidden_keys(sub, f"{path}[{i}]", errors)


def validate(fiche: dict) -> list:
    """Every way `fiche` departs from the format; empty when it conforms."""
    errors = []
    _forbidden_keys(fiche, "$", errors)
    _check(fiche, FICHE, "$", errors)
    return errors


# -- the JSON Schema, generated from the same specification -----------------------

def _schema(spec):
    if isinstance(spec, tuple) and spec[0] == "added":
        return _schema(spec[1])
    if isinstance(spec, tuple) and spec[0] == "nullable":
        return {"anyOf": [_schema(spec[1]), {"type": "null"}]}
    if isinstance(spec, tuple) and spec[0] == "enum":
        return {"enum": list(spec[1])}
    if isinstance(spec, tuple) and spec[0] == "list":
        return {"type": "array", "items": _schema(spec[1])}
    if isinstance(spec, dict):
        return {"type": "object", "additionalProperties": False,
                "required": [k for k, v in spec.items()
                             if not (isinstance(v, tuple) and v[0] == "added")],
                "properties": {k: _schema(v) for k, v in spec.items()}}
    return {DEC: {"type": "string", "pattern": r"^-?\d+(\.\d+)?$"},
            INT: {"type": "integer"}, STR: {"type": "string"}, BOOL: {"type": "boolean"},
            TIME: {"type": "string",
                   "pattern": r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z$"}}[spec]


def json_schema() -> dict:
    return {"$schema": "https://json-schema.org/draft/2020-12/schema", "$id": SCHEMA,
            "title": "Momentum Breakout Swing plan fiche", **_schema(FICHE)}


# -- the store ---------------------------------------------------------------------

class InvalidFiche(ValueError):
    """A fiche that does not conform is never written."""


class Store:
    """`<root>/plans/<plan_id>.json`, one compact fiche per issued plan, kept;
    `<root>/follow/<plan_id>/` the rolling raw follow data."""

    def __init__(self, root):
        self.root = Path(root)

    def path(self, plan_id: str) -> Path:
        if "/" in plan_id or plan_id.startswith("."):
            raise ValueError(f"plan id {plan_id!r}")
        return self.root / "plans" / f"{plan_id}.json"

    def save(self, fiche: dict) -> Path:
        errors = validate(fiche)
        if errors:
            raise InvalidFiche("; ".join(errors[:5]))
        path = self.path(fiche["plan_id"])
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(path.name + ".tmp")
        tmp.write_text(json.dumps(fiche, indent=1, ensure_ascii=False) + "\n")
        os.replace(tmp, path)
        return path

    def update(self, plan_id: str, change) -> dict:
        """Apply `change(fiche) -> fiche` under the plan's exclusive lock."""
        path = self.path(plan_id)
        with open(path.with_name(path.name + ".lock"), "a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            try:
                fiche = change(self.load(plan_id))
                self.save(fiche)
                return fiche
            finally:
                fcntl.flock(lock, fcntl.LOCK_UN)

    def load(self, plan_id: str) -> dict:
        return json.loads(self.path(plan_id).read_text())

    def all(self) -> list:
        folder = self.root / "plans"
        return [json.loads(p.read_text()) for p in sorted(folder.glob("*.json"))] \
            if folder.exists() else []

    def active(self) -> list:
        return [f for f in self.all() if f["status"] == "active"]

    def follow_dir(self, plan_id: str) -> Path:
        self.path(plan_id)                               # same id rules
        return self.root / "follow" / plan_id

    def append_stream(self, plan_id: str, rows: list, *, day: str) -> None:
        """Append raw follow rows to the plan's day file (rolling)."""
        folder = self.follow_dir(plan_id)
        folder.mkdir(parents=True, exist_ok=True)
        with gzip.open(folder / f"stream-{day}.jsonl.gz", "at") as f:
            for row in rows:
                f.write(json.dumps(row, separators=(",", ":")) + "\n")

    def prune_follow(self, *, now_ms: int) -> list:
        """Roll the raw follow data of closed plans: the per-second stream 7
        days after the outcome, the per-minute summary 30 days after."""
        removed = []
        for fiche in self.all():
            exit_ = fiche["result"]["exit"]
            if fiche["status"] != "closed" or exit_ is None:
                continue
            age = now_ms - ms(exit_["at"])
            folder = self.root / "follow" / fiche["plan_id"]
            doomed = []
            if age > STREAM_KEPT_MS:
                doomed += sorted(folder.glob("stream-*.jsonl.gz"))
            if age > MINUTES_KEPT_MS:
                doomed += sorted(folder.glob("minutes*.jsonl*"))
            for path in doomed:
                path.unlink()
                removed.append(f"{fiche['plan_id']}/{path.name}")
        return removed


# -- the reference capital (mandate §3): entered in the admin, no default ---------

def write_capital(root, amount: str, *, at_ms: int) -> dict:
    value = Decimal(amount)
    if not value.is_finite() or value <= 0:
        raise ValueError("the reference capital is a positive amount in dollars")
    doc = {"reference_usd": str(value), "set_at": iso(at_ms)}
    path = Path(root) / "capital.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name("capital.json.tmp")
    tmp.write_text(json.dumps(doc) + "\n")
    os.replace(tmp, path)
    return doc


def read_capital(root) -> "dict | None":
    """The capital as entered, or None: without it no priced plan is issued."""
    path = Path(root) / "capital.json"
    return json.loads(path.read_text()) if path.exists() else None


# -- the follow's heartbeat: no plan is issued unless the follow runs (§11) -------

#: The follow writes its heartbeat every 2 seconds; one older than 5 seconds
#: is not a running follow.
HEARTBEAT_FRESH_MS = 5_000


def write_heartbeat(root, *, at_ms: int, connected: bool, followed: int,
                    pid: "int | None" = None, marks: "dict | None" = None) -> None:
    """Written by the follow service every few seconds while it runs, with its
    process id, so that a heartbeat left by a stopped service does not count,
    and the latest mark it received for each followed coin (`{coin: [price,
    at_ms]}`), which the card of a plan shows when it is opened."""
    doc = {"at": iso(at_ms), "connected": bool(connected), "followed": int(followed),
           "pid": int(os.getpid() if pid is None else pid),
           "marks": {c: [str(p), int(t)] for c, (p, t) in sorted((marks or {}).items())}}
    path = Path(root) / "follow" / "heartbeat.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name("heartbeat.json.tmp")
    tmp.write_text(json.dumps(doc) + "\n")
    os.replace(tmp, path)


def _alive(pid) -> bool:
    if not isinstance(pid, int) or isinstance(pid, bool) or pid <= 0:
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def follow_running(root, *, now_ms: int) -> "str | None":
    """None when the follow runs: its process alive, its heartbeat at most 5 s
    old and connected to Hyperliquid's feed. Otherwise the reason no plan may
    be issued. A service that stopped right after writing « connected » is
    caught by its process, not by the age of its heartbeat."""
    path = Path(root) / "follow" / "heartbeat.json"
    if not path.exists():
        return "reference follow not running"
    try:
        doc = json.loads(path.read_text())
        age = now_ms - ms(doc["at"])
    except (ValueError, KeyError, TypeError):
        return "reference follow not running"
    if abs(age) > HEARTBEAT_FRESH_MS or not _alive(doc.get("pid")):
        return "reference follow not running"
    if not doc.get("connected"):
        return "reference follow disconnected"
    return None


#: A mark older than this is no current price: the card says it is unavailable.
MARK_FRESH_MS = 10_000
#: THE APPROVAL SERVICE READS THE TIME TO THE SECOND, the follow stamps marks
#: to the millisecond: a mark from within the current second is up to one
#: second « ahead » of that clock, and still the current price.
CLOCK_TO_THE_SECOND_MS = 1_000


def current_mark(root, coin: str, *, now_ms: int) -> "tuple | None":
    """`(price, at_ms)`: the latest mark the reference follow received for
    this coin, if it is at most 10 s old and the follow is alive; else None —
    never an old price shown as the current one. Reads a local file only."""
    path = Path(root) / "follow" / "heartbeat.json"
    try:
        doc = json.loads(path.read_text())
        price, at = doc["marks"][coin]
        price, at = Decimal(price), int(at)
    except (OSError, ValueError, KeyError, TypeError, ArithmeticError):
        return None
    if not _alive(doc.get("pid")) or not -CLOCK_TO_THE_SECOND_MS < now_ms - at <= MARK_FRESH_MS:
        return None
    return price, at


def followed(fiche: dict) -> bool:
    """The follow has actually taken the plan: at least one observation after
    its entry, and no interruption. Checked after issuance and before any
    plan is sent (step 4)."""
    return (fiche["follow"]["observations"] >= 1 and not fiche["follow"]["interruptions"]
            and fiche["result"]["state"] != "incomplete")


def measured(fiche: dict) -> bool:
    """Whether the taken trade's result can be measured: executed where the
    follow reads its prices (Hyperliquid Mainnet). A Testnet execution is
    recorded and shown, never measured (Vincent, 2026-09-30)."""
    d = fiche["execution"]["declared"]
    return fiche["execution"]["state"] == "declared" and bool(d) and d["venue"] == PRICE_VENUE
