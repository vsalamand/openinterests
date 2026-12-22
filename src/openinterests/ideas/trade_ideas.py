"""TRADE IDEAS (`docs/machine/IDEAS-MANDATE.md` §3, §4.3, §6.3, §7; ratified by Vincent 2026-11-12): what an ACTIVE
simple strategy says of a market at the close its trigger happened — a direction, a plan, and the values it judged.

- An ACTIVE simple strategy is one the register OBSERVES (`activations`): judged without a proposal, never an intention,
  a card with Approve or an order.
- An idea is BORN at the close of its unit where its Context, its Setup and its trigger all pass — Context and Setup on
  the market's row of Markets' facts at the hourly pass that covers that close, the trigger on Mainnet's closed candles.
  It keeps the values it judged and their instant: they never change (the product keeps no history of a measure).
- Its PLAN, by the composer's arithmetic (`plans.price_step`, `composer.r_target`): the entry bound up to `max_over`
  beyond the trigger's close, the stop one step beyond the trigger candle, the Target in R from the bound, valid
  `n` candles of its unit from the close.
- It ENDS at the first of: its stop or its Target touched (the market's closed 1h candles since its close; both in one
  candle, the stop), its validity over, its strategy no longer active. Its trade sent ends it too (lot E).
- A strategy keeps ONE live idea per market: no new idea of it on a market while one lives.
- A close judged « no » is never judged again; a close with something not read is judged again at the market's next
  pass while that pass still covers the close (`COVER_MS`).

Written under `<root>/trade-ideas/ideas.json` by the hourly facts pass's script alone — at once when its ideas change,
a market's other records at the pass's end (`PENDING`); read by the pages.
OUTSIDE THE ORDER PATH, as the observed records (`observed.py`): no module of the trader's closure imports this one or
reads its folder (tests/test_ideas_judge.py)."""
from __future__ import annotations

import logging

import json
import os
import threading
from dataclasses import replace
from decimal import ROUND_DOWN, ROUND_UP, Decimal as D
from pathlib import Path

from openinterests.ideas import plans
from openinterests.ideas.strategies import composer, configuration as cf, document as doc
from openinterests.ideas.strategies import evaluate as ev, store

DIR, FILE = "trade-ideas", "ideas.json"
SCHEMA = "trade-idea/1"
WINDOW = {"4h": "4h", "Daily": "1D"}
STEP = cf.STEP
H = 3_600_000
#: AN ENDED IDEA IS KEPT 30 DAYS (its line in History and the Journal is the trade's, never this file's)
KEEP_ENDED_MS = 30 * 86_400_000
STOP, TARGET, EXPIRED, OFF, SENT = "stop", "target", "validity", "strategy_off", "sent"
#: AN IDEA JUDGED LATER THAN THE PASS THAT COVERS ITS CLOSE (born before that rule, GPT review of UX-I2): ended, its
#: late values never shown as the values at its trigger
LATE = "late"
#: A CLOSE IS JUDGED BY THE PASS THAT COVERS IT, from the market's own instant: the pass at :20 after the close, which
#: reaches its last market by about :14 the hour after (54 minutes, its deadline) — 75 minutes after the close at most
COVER_MS = 75 * 60_000
#: THE BOOK WRITTEN WHEN ITS IDEAS CHANGE, NOT AFTER EACH MARKET (A6 plan, lot 7; A8 load bench, L1: 350 rewrites of the
#: whole book a pass): an idea born, ended or forgotten (`KEEP_ENDED_MS`) is written at once, as before — the pages read
#: the same ideas at every moment —; a market's other records (its closes judged, and how) wait for the next write or
#: the pass's end in `PENDING`, appended market by market, which the Builder's Check reads with the book (`check`) and
#: the next judge replays (`recover`): a pass stopped between two writes of the book loses nothing it judged
PENDING = ".ideas.pending.jsonl"


def receivable(close_ms: int, at_ms: int) -> bool:
    """THE ONE RULE OF A CLOSE'S PASS (§3, §4.3): a close is judged — and its idea shown — only by the pass that covers
    it, `COVER_MS` after it; the judge, `live` (every surface) and the Builder's preview read it here."""
    return int(at_ms) - int(close_ms) <= COVER_MS


def active(root) -> list:
    """The simple strategies in service: each observed version whose plan is a simple strategy's."""
    out = []
    for ident, v in sorted(store.observed(root).items()):
        try:
            d = store.load(root, ident, v)
        except Exception:                               # noqa: BLE001 — one strategy unread, never the pass (plan A6, lot 8)
            logging.getLogger(__name__).exception("trade ideas: %s v%s unread, not judged", ident, v)
            continue
        if cf.is_simple((d.get("result") or {}).get("composition")):
            out.append(d)
    return out


def taken(root, approval_dir=None) -> set:
    """THE IDEAS A TRADE WAS PREPARED FROM (Trade Ideas mandate §4.3): each manual trade's idea (`manual`, its `idea`) —
    while it is under way, or once its order filled; one whose order ended without a fill is given back, and lives
    again within its validity. Unknown is never « ended » (`manual.ended`)."""
    from openinterests.orders import manual
    from openinterests.account import files as account_files
    if account_files.nobody():                          # nobody asking took none (plan A3, lot 2)
        return set()
    if account_files.signs(root):
        from openinterests.app.pages import signed_taken
        return signed_taken(root)
    out = set()
    for m in manual.read(root):
        ident = (m.get("idea") or {}).get("idea")
        if not ident:
            continue
        if m["status"] == "open" and not manual.ended(root, approval_dir, m):
            out.add(ident)
        elif manual.filled(root, approval_dir, m):
            out.add(ident)
    return out


def summaries(root) -> list:
    """THE ACTIVE SIMPLE STRATEGIES AS THE PAGES NAME THEM (Trade Ideas mandate §4.2): `{"id", "name", "sub"}`, « Short
    · 4H » — read here, so that no page reads a strategy's composition."""
    from openinterests.app import ui
    out = []
    for d in active(root):
        comp = d["result"]["composition"]
        out.append({"id": d["id"], "name": d["name"], "sub": f"{comp['direction'].capitalize()} · "
                                                             f"{ui.UNIT_WORDS[comp['configuration']['timeframe']]}"})
    return out


def _path(root) -> Path:
    return Path(root) / DIR / FILE


def load(root) -> dict:
    """{"ideas": {id: idea}, "judged": {"strategy|coin": close_ms}}; an unread file is an empty book."""
    return _read(root)[0]


def _read(root) -> tuple:
    """`(load's book, why the file there was not read or None)`."""
    try:
        got = json.loads(_path(root).read_text())
    except FileNotFoundError:
        return {"ideas": {}, "judged": {}, "how": {}}, None
    except (OSError, ValueError) as exc:
        return {"ideas": {}, "judged": {}, "how": {}}, exc
    return {"ideas": dict(got.get("ideas") or {}), "judged": dict(got.get("judged") or {}),
            "how": dict(got.get("how") or {})}, None


def forgotten(book: dict, *, now_ms: int) -> frozenset:
    """The ideas a write of the book at `now_ms` leaves out: ended more than `KEEP_ENDED_MS` before."""
    return frozenset(k for k, v in book["ideas"].items()
                     if v.get("end") and now_ms - int(v["end"]["at_ms"]) > KEEP_ENDED_MS)


#: THE STRATEGIES THAT EVER PRODUCED AN IDEA, KEPT FOR GOOD beside the book (review answered by Vincent's « Ok pour moi »,
#: 2026-11-21: Delete said without ambiguity, no 30-day rule): the book forgets an idea 30 days after its end; a
#: strategy that produced one keeps Archive, never Delete
PRODUCED = "produced.json"


def ever_produced(root) -> "frozenset | None":
    """Every strategy that ever produced an idea, as `save` kept them: none before the first; None when the file is
    there but not read (Codex on 769b6f5b) — an unknown history, never an empty one."""
    try:
        got = json.loads((Path(root) / DIR / PRODUCED).read_text())
    except FileNotFoundError:
        return _seeded(root)
    except (OSError, ValueError):
        return None
    return frozenset(got) if isinstance(got, list) and all(isinstance(x, str) for x in got) else None


def _seeded(root) -> "frozenset | None":
    """THE LEDGER'S FIRST CONTENT, ON AN INSTALLATION THAT HAD NONE (Codex on 69e81ccd): every strategy ever put in service
    before it — the former rule, « it has been in service », kept for them: their ideas may have left the book — and
    the book's; a strategy created afterwards is judged by its ideas alone. None when the registers are not read."""
    from openinterests.ideas import activations
    try:
        #: READ STRICTLY (Codex on a1628ae9): a line not read is an incomplete history — no ledger begun from it
        p = store._observations_path(root)
        seen = [json.loads(x) for x in p.read_text().splitlines() if x.strip()] if p.exists() else []
        served = {e.get("strategy") for e in [*activations.entries(root), *seen] if e.get("event") in ("activate", "observe")}
        book, why = _read(root)
        if why is not None:
            raise why
    except Exception:                                   # noqa: BLE001 — unread: an unknown history, never an empty one
        logging.getLogger(__name__).exception("trade ideas: the ledger of strategies that produced ideas not seeded")
        return None
    #: READ ONLY: the book's next write keeps it (`save`) — a read never writes
    return frozenset(x for x in served | {v.get("strategy") for v in book["ideas"].values()} if isinstance(x, str))


def begin_ledger(root) -> None:
    """The ledger written once, by the facts pass, on an installation that has none (`_seeded`): from then on a strategy
    put in service is judged by its ideas alone."""
    q = Path(root) / DIR / PRODUCED
    if q.exists() or (got := _seeded(root)) is None:
        return
    q.parent.mkdir(parents=True, exist_ok=True)
    t = q.with_name(f".{q.name}.{os.getpid()}.tmp")
    t.write_text(json.dumps(sorted(got)))
    os.replace(t, q)


def save(root, book: dict, *, now_ms: int) -> None:
    """The book written whole, atomically; ended ideas older than `KEEP_ENDED_MS` dropped — and the closes judged, and
    how, of the same age (plan A6, lot 7: a strategy archived or deleted, a market delisted, no longer kept for ever).
    A close that old is never judged again: every strategy's unit closes far more often."""
    gone = forgotten(book, now_ms=now_ms)
    keep = {k: v for k, v in book["ideas"].items() if k not in gone}
    judged = {k: v for k, v in book["judged"].items() if now_ms - int(v) <= KEEP_ENDED_MS}
    how = {k: v for k, v in (book.get("how") or {}).items() if k in judged}
    p = _path(root)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(f".{p.name}.tmp")
    tmp.write_text(json.dumps({"schema": SCHEMA, "ideas": keep, "judged": judged, "how": how},
                              separators=(",", ":")))
    os.replace(tmp, p)
    had = ever_produced(root)
    now = None if had is None else had | {v["strategy"] for v in book["ideas"].values() if v.get("strategy")}
    #: AN UNREAD HISTORY IS NEVER REPLACED by the book's strategies alone: kept as it is, Delete refused meanwhile
    if now is not None and (now != had or not p.with_name(PRODUCED).exists()):
        q = p.with_name(PRODUCED)
        t = q.with_name(f".{q.name}.{os.getpid()}.tmp")
        t.write_text(json.dumps(sorted(now)))
        os.replace(t, q)


def _pending(root) -> Path:
    return Path(root) / DIR / PENDING


def _replayed(root, *, strict: bool = False) -> tuple:
    """`(book, the instant of its last record pending or None)`: the book (`load`) with the records the judge appended
    since its last write replayed in order (`PENDING`: a record per market, its ideas and closes as they were then).
    One snapshot (Codex's review): the book, then its records, read again if the book was written in between — its
    records then dropped or newer. A record cut by a stop is skipped — the market being written then, as a write of
    the book cut by a stop. Records there but not read raise (`OSError`): never read as none, they may be all that
    keeps a pass's judgements. `strict`: records over a book there but not read raise too — never replayed on an
    empty book (Codex's review)."""
    def stamp():
        try:
            st = os.stat(_path(root))
        except FileNotFoundError:
            return None
        return st.st_ino, st.st_mtime_ns, st.st_size
    for _ in range(5):
        before = stamp()
        book, unread = _read(root)
        try:
            lines = _pending(root).read_bytes().splitlines()
        except FileNotFoundError:
            lines = []
        if stamp() == before:
            break
    if strict and unread is not None and any(x.strip() for x in lines):
        raise OSError(f"the book not read under its records pending: {unread}")
    last = None
    for line in lines:
        try:
            got = json.loads(line)
            at, parts = int(got["t"]), {k: dict(got.get(k) or {}) for k in ("ideas", "judged", "how")}
        except (ValueError, KeyError, TypeError, AttributeError):
            continue
        for k, v in parts.items():
            book[k].update(v)
        last = at
    return book, last


def recover(root) -> dict:
    """THE BOOK AS ITS LAST PASS LEFT IT, with what that pass judged after its last write (`_replayed`), written whole
    — at the last record's instant, as that market's own write would have been (`save`) —, the records then dropped;
    a write refused keeps them for the next one. The book returned is the one written, as `load` reads it. Records
    not read raise, kept: no judge starts from a book that lacks them."""
    book, last = _replayed(root, strict=True)
    try:
        if last is not None:
            save(root, book, now_ms=last)
            gone = forgotten(book, now_ms=last)
            book["ideas"] = {k: v for k, v in book["ideas"].items() if k not in gone}
        _pending(root).unlink(missing_ok=True)
    except OSError:
        logging.getLogger(__name__).exception("trade ideas: the records pending not written to the book")
    return book


def live(book: dict, *, strategies: "set | None" = None) -> list:
    """The ideas not ended — of the strategies given, when given —, newest first (Markets' order, §4.2)."""
    #: NEVER AN IDEA JUDGED TOO LATE, from the first render after its rule's deployment — before any pass ends it
    #: (GPT review of UX-I2): its values are not those of its trigger
    out = [i for i in book["ideas"].values() if not i.get("end")
           and receivable(i["close_ms"], i.get("judged_at_ms") or i["close_ms"])
           and (strategies is None or i["strategy"] in strategies)]
    return sorted(out, key=lambda i: (-int(i["close_ms"]), i["coin"], i["strategy"]))


def ended(book: dict, *, since_ms: int) -> list:
    """THE IDEAS SHOWN THAT ENDED SINCE `since_ms` (Strategies › Ideas mandate §3.5) — by their stop, their Target, their
    validity or their strategy switched off; never one judged too late, never shown —, the latest end first."""
    out = [i for i in book["ideas"].values() if (i.get("end") or {}).get("reason") in (STOP, TARGET, EXPIRED, OFF)
           and int(i["end"]["at_ms"]) >= since_ms and receivable(i["close_ms"], i.get("judged_at_ms") or i["close_ms"])]
    return sorted(out, key=lambda i: (-int(i["end"]["at_ms"]), i["coin"], i["strategy"]))


def plan_of(long: bool, close, candle: dict, *, max_over, r=None, sz: int, stop=None, target=None, cs=(),
            reading: "ev.Reading | None" = None, facts=None) -> "dict | str":
    """THE SIMPLE STRATEGY'S PLAN, THE COMPOSER'S OWN ARITHMETIC (`composer.stop_of`, `composer.target_of`, read by
    `composer._plan` too): the bound `max_over` beyond the close on the price grid; the stop of §6.4 — beyond the
    trigger candle, the extreme of the last N candles `cs`, a key level, a share away, N × ATR 14 · 1D from the bound —
    on its own grid; the Target in R
    from the bound, or at a key level. `r` alone: the stop beyond the candle, the Target `r` times the risk."""
    ref = D(str(close))
    step = plans.price_step(ref, sz)
    raw = ref * (1 + D(str(max_over))) if long else ref * (1 - D(str(max_over)))
    bound = raw.quantize(step, rounding=ROUND_DOWN) if long else raw.quantize(step, rounding=ROUND_UP)
    s = stop or {"kind": "signal_extreme"}
    t = target or {"kind": "r_multiple", "r": str(r)}
    got = composer.stop_of(s, long, candle=candle, cs=list(cs), ref=ref, step=step, r=reading, f=facts, bound=bound)
    if isinstance(got, str):
        return got
    #: NO STOP AT OR UNDER ZERO, whatever its kind (security review): refused before the price grid, and after it
    if got <= 0:
        return f"the stop {got:f} is at or under zero"
    sp = got.quantize(plans.price_step(got, sz))
    if sp <= 0:
        return f"the stop {sp:f} rounds to zero on this market's price grid"
    if (long and sp >= bound) or (not long and sp <= bound):
        return f"the stop {sp.normalize():f} is not {'under' if long else 'above'} the entry bound {bound.normalize():f}"
    tg = composer.target_of(t, long, worst=bound, stop=sp, step=step, r=reading, f=facts)
    if isinstance(tg, str):
        return tg
    tp = D(tg["price"])
    if (long and tp <= bound) or (not long and tp >= bound):
        return f"the Target {tp.normalize():f} is not beyond the entry bound {bound.normalize():f}"
    rr = t["r"] if t["kind"] == "r_multiple" else str((abs(tp - bound) / abs(bound - sp)).quantize(D("0.1")))
    return {"entry": str(bound), "stop": str(sp), "target": str(tp), "r": str(rr), "target_kind": tg["kind"]}


UNDECIDED = "undecided"


def _measures(row: dict, name: str, window: str) -> list:
    """`[{"metric", "window", "value"}]`: each measure a reading's conditions read, its value at `window` on `row`."""
    from openinterests.app import columns
    from openinterests.market import readings
    out = []
    for c in readings.where(name):
        x = columns.value(row, c["metric"], window)
        out.append({"metric": c["metric"], "window": window, "value": None if x is None else str(x)})
    return out


def judge(d: dict, r: ev.Reading, row: dict, *, sz: "int | None") -> "tuple[dict | None, str]":
    """`(idea, "")` when the strategy `d` triggers on `r.coin` at the last close of its unit by `r.closed_at_ms`, else
    `(None, why)` — `why` starting with `UNDECIDED` when something was not read: unread is never a pass, and never a
    decided « no » either. `row`: the market's row of Markets' facts (`columns.facts`)."""
    comp = d["result"]["composition"]
    long, unit = comp["direction"] == "long", comp["configuration"]["timeframe"]
    close_ms = r.closed_at_ms // STEP[unit] * STEP[unit]
    rc = replace(r, closed_at_ms=close_ms, markets=row)
    uni = d["selection"]["universe"]
    allow = uni.get("allow")
    if allow is not None and r.coin not in allow:
        return None, "not among its markets"
    vol = row.get("volume")
    if vol is None:
        return None, f"{UNDECIDED}: Volume Perps $ · 24h not read"
    if D(str(vol)) < D(uni["notional_24h_floor"]):
        return None, "under its volume floor"
    facts = ev._Facts(rc, True)
    values = []
    for c in d["selection"]["criteria"]:
        if c.get("enabled") is False:
            continue
        v = ev.judge(c, rc, facts) if c.get("role") == "setup" else ev.judge(c, rc)
        if v.state != ev.PASS:
            return None, f"{UNDECIDED + ': ' if v.state != ev.FAIL else ''}{v.element}: {v.reason or v.state}"
        got = {"element": c["element"], "params": c["params"], "comparison": c["comparison"],
               "values": c["values"], "role": c["role"], "value": v.value}
        if c["element"] == "m.reading":
            #: EACH MEASURE OF THE READING AT THE TRIGGER (the card, « un champ = un indicateur »): kept now, never read
            #: again — the product keeps no history of a measure
            got["measures"] = _measures(row, c["params"]["reading"], c["params"]["window"])
        values.append(got)
    got = facts.candles(WINDOW[unit])
    if isinstance(got, str):
        return None, f"{UNDECIDED}: {got}"
    cs, at = got
    if at != close_ms:
        return None, f"{UNDECIDED}: the {cf.WORDS[unit]} close of {close_ms} not read"
    trig = next(c for c in d["selection"]["criteria"] if c.get("role") == "setup" and c.get("enabled") is not False)
    n = int(trig["params"].get("n", "20"))
    k, before = cs[-1], cs[-n - 1:-1]
    level = max(D(str(x["h"])) for x in before) if long else min(D(str(x["l"])) for x in before)
    sz = sz() if callable(sz) else sz                   # read only when a plan needs its price grid
    if sz is None:
        return None, f"{UNDECIDED}: its size decimals not read"
    #: THE LEVELS AT THE TRIGGER'S CLOSE: the reading's « signal candle » ends at it (`composer._level`)
    p = plan_of(long, k["c"], k, max_over=comp["entry"]["max_over"], sz=sz, stop=comp["stop"], target=comp["target"],
                cs=cs, reading=replace(rc, signal_candle_ms=close_ms - 4 * H), facts=facts)
    if isinstance(p, str):
        return None, p
    return {"schema": SCHEMA, "id": f"{d['id']}-{r.coin}-{close_ms}", "strategy": d["id"], "version": d["version"],
            "sha256": doc.fingerprint(d), "name": d["name"], "coin": r.coin, "direction": comp["direction"],
            "unit": unit, "close_ms": close_ms, "judged_at_ms": r.at_ms,
            "trigger": {"n": str(n), "level": str(level), "close": str(k["c"]), "high": str(k["h"]),
                        "low": str(k["l"]), "open": str(k["o"]), "t": k["t"]},
            "plan": p, "valid_until_ms": close_ms + int(comp["validity"]["n"]) * STEP[unit],
            "values": values, "end": None}, ""


def _touched(idea: dict, r: ev.Reading) -> "dict | None":
    """The first closed 1h candle after the idea's close that touched its stop or its Target, by `r.closed_at_ms`:
    `{"reason", "at_ms"}`; both in one candle, the stop (the cautious reading). None: neither, or not read."""
    cs = (r.candles or {}).get("1h")
    if isinstance(cs, str) or not cs:
        return None
    long = idea["direction"] == "long"
    stop, target = D(idea["plan"]["stop"]), D(idea["plan"]["target"])
    for k in sorted(cs, key=lambda x: x["t"]):
        if k["t"] < idea["close_ms"] or k["t"] + H > r.closed_at_ms:
            continue
        lo, hi = D(str(k["l"])), D(str(k["h"]))
        if (lo <= stop) if long else (hi >= stop):
            return {"reason": STOP, "at_ms": k["t"] + H}
        if (hi >= target) if long else (lo <= target):
            return {"reason": TARGET, "at_ms": k["t"] + H}
    return None


def by_coin(book: dict) -> dict:
    """THE BOOK'S IDEAS BY MARKET (plan A6, lot 7): {coin: [idea ids]}, read once a pass — never the whole book per market."""
    out = {}
    for k, idea in book["ideas"].items():
        out.setdefault(idea["coin"], []).append(k)
    return out


#: A CLOSE NO PASS JUDGED IN TIME: never judged on later facts — said at the pass's end (`Judge.late`)
PAST = "its close is past the pass that covers it"


def update(book: dict, docs: list, r: ev.Reading, row: dict, *, sz: "int | None", now_ms: int,
           index: "dict | None" = None) -> dict:
    """One market at its pass: its live ideas' ends, then each active strategy judged at its unit's last close if it
    was not yet and has no live idea here. `{"born": [ids], "ended": [ids], "why": {strategy: reason}}`; in place —
    `index` (`by_coin`) kept with it when given."""
    ids = {d["id"] for d in docs}
    out = {"born": [], "ended": [], "why": {}}
    here = [book["ideas"][k] for k in (by_coin(book) if index is None else index).get(r.coin, ())]
    for idea in here:
        if idea["coin"] != r.coin or idea.get("end"):
            continue
        late = not receivable(idea["close_ms"], idea.get("judged_at_ms") or idea["close_ms"])
        end = ({"reason": LATE, "at_ms": now_ms} if late else {"reason": OFF, "at_ms": now_ms}
               if idea["strategy"] not in ids else _touched(idea, r)
               or ({"reason": EXPIRED, "at_ms": idea["valid_until_ms"]} if now_ms >= idea["valid_until_ms"] else None))
        if end:
            idea["end"] = end
            out["ended"].append(idea["id"])
    living = {i["strategy"] for i in here if not i.get("end")}
    for d in docs:
        unit = d["result"]["composition"]["configuration"]["timeframe"]
        close_ms = r.closed_at_ms // STEP[unit] * STEP[unit]
        key = f"{d['id']}|{r.coin}"
        if book["judged"].get(key, -1) >= close_ms or d["id"] in living:
            continue
        #: THE PASS THAT COVERS THE CLOSE (§3, §4.3; independent review, UX-I2): its Context and Setup are the facts of then
        #: — a close found later (a strategy switched on mid-unit, a market reached late) is never judged on later facts
        #: HOW THE CLOSE WAS JUDGED, AND BY WHICH VERSION (the Builder's diagnostic, D4; Vincent's objection, 2026-11-13:
        #: an idea of the past is the rules' in service then): judged at the pass's instant, or its data late
        how = book.setdefault("how", {})
        if not receivable(close_ms, r.at_ms):
            out["why"][d["id"]] = PAST
            book["judged"][key] = close_ms               # a final « no »: never judged again, the book not rewritten
            how[key] = {"close_ms": close_ms, "at_ms": r.at_ms, "version": d.get("version"), "unit": unit, "late": True}
            continue
        #: ONE STRATEGY'S FAILURE NEVER STOPS THE PASS (security review): judged again at the market's next pass, said
        try:
            idea, why = judge(d, r, row, sz=sz)
        except Exception as exc:                            # noqa: BLE001 — isolated, never a guessed idea
            logging.getLogger(__name__).exception("judging %s on %s", d.get("id"), r.coin)
            idea, why = None, f"{UNDECIDED}: the judging failed ({type(exc).__name__})"
        if idea is None:
            out["why"][d["id"]] = why
            #: A CLOSE NOT READ IS JUDGED AGAIN at the market's next pass — until its unit's next close; a « no » is final
            if not why.startswith(UNDECIDED):
                book["judged"][key] = close_ms
                how[key] = {"close_ms": close_ms, "at_ms": r.at_ms, "version": d.get("version"), "unit": unit}
            continue
        book["judged"][key] = close_ms
        how[key] = {"close_ms": close_ms, "at_ms": r.at_ms, "version": d.get("version"), "unit": unit}
        book["ideas"][idea["id"]] = idea
        if index is not None:
            index.setdefault(r.coin, []).append(idea["id"])
        out["born"].append(idea["id"])
    return out


# -- the facts pass's hook (scripts/machine/markets_facts.py) -----------------------------------------------------

def install(root, *, now_iso: str) -> list:
    """THE STARTING STRATEGIES, ACTIVE AT INSTALLATION (decision 1 of the mandate, Vincent 2026-11-12): written once
    (`starting.install`) and switched on — observed — at that one time; one the user switches off stays off."""
    from openinterests.ideas.strategies import starting
    from openinterests.account import files as account_files
    #: THE OPERATOR'S (plan A6, lot 1): installed under its account, whichever the process names — none configured in
    #: « session » mode, refused (the facts pass says it at ERROR)
    with account_files.account(account_files.operator(root)):
        ids = starting.install(root, now=now_iso)
        for ident in ids:
            store.observe(root, ident, now=now_iso, via="installation")
    return ids


def _unit_close(unit: str, at_ms: int) -> int:
    return int(at_ms) // STEP[unit] * STEP[unit]


# -- the Builder's Check: a filter over the table the facts pass keeps ---------------------------------------------

#: THE CHECK'S TABLE (Vincent, 2026-11-18: « transformer ça en sorte de filtre d'un jeu de données existant, pas en
#: process de calcul »): each market's row of Markets' facts at its instant and its Trigger at each unit's close then,
#: written by the hourly facts pass as it values the markets (`Table`); the Check filters it (`diagnose`)
TABLE = Path("markets-facts") / "check-table.json"
TABLE_SCHEMA = "check-table/1"
#: WRITTEN EVERY `TABLE_EVERY` MARKETS AND AT THE PASS'S END: the Check at most that many markets behind the pass (« on
#: n'est pas obligé d'utiliser les données les plus fraîches pour un check »), the pass's time spared
TABLE_EVERY = 25
#: THE CONDITIONS THE BUILDER OFFERS, judged on the market's row alone (`evaluate._data`)
ROW_ELEMENTS = frozenset({"m.reading", "m.data", "m.level"})
#: THE TABLES READ, ONE PER ROOT: {path: ((inode, mtime, size), table)} — read again once the pass has replaced it
_TABLES: dict = {}
_TABLES_LOCK = threading.Lock()


def _enc(x):
    """A row of Markets' facts as JSON keeps it: its numbers as their text, exactly."""
    if isinstance(x, dict):
        return {k: _enc(v) for k, v in x.items()}
    return str(x) if isinstance(x, D) else x


#: A ROW'S WORDS, NEVER NUMBERS: the market's type, and the venues its CVD Spot sums per window (framing 83)
WORDS = ("type", "spot_cvd_source")


def _dec(x, key=None):
    """`_enc`'s row read back: every text a number but the market's words (`WORDS`)."""
    if key in WORDS:
        return x
    if isinstance(x, dict):
        return {k: _dec(v, k) for k, v in x.items()}
    return D(x) if isinstance(x, str) else x


def _line(coin: str, daily, four, row: dict, t: int) -> dict:
    """ONE MARKET'S LINE OF THE TABLE at its instant `t`: its row of Markets' facts; for each unit, its last candle's
    close as read at the unit's close then (`at`, None when not read) and the Trigger the Builder offers there — Long and
    Short, over each N — judged by the judge's own rule (`evaluate.judge`): « hold », « no », « no_data »."""
    from openinterests.ideas.strategies import starting
    trigger = {}
    for unit, w in WINDOW.items():
        r = ev.Reading(coin=coin, signal_candle_ms=t // (4 * H) * (4 * H) - 4 * H, at_ms=t, daily=daily,
                       four_hours=four, candles={"1h": []}, closed_at_ms=_unit_close(unit, t // H * H))
        f = ev._Facts(r, True)
        got = f.candles(w)
        trigger[unit] = {"at": None if isinstance(got, str) else got[1]}
        for d in ("long", "short"):
            trigger[unit][d] = {}
            for n in starting.TRIGGER_N:
                c = starting._trigger(d, w)
                c["params"]["n"] = n
                st = ev.judge(c, r, f).state
                trigger[unit][d][n] = "hold" if st == ev.PASS else "no" if st == ev.FAIL else "no_data"
    return {"row": _enc(row), "trigger": trigger}


class Rows:
    """Each market's row of Markets' facts as Markets builds it (`columns.facts`), but its price change on the closed hours
    (`closed_price`: a strategy's Data conditions keep the figure they were written on), on the capture current at its
    instant — read again once it is no longer current; the last row kept, so that the table and the judge build it once
    a market."""

    def __init__(self, latest, bases_at):
        self.latest, self.bases_at = latest, bases_at
        self.cap = self.bases = None
        self._last = None

    def _capture(self, t: int):
        from openinterests.app import columns
        if self.cap is None or columns.is_stale(self.cap, t + 60_000):
            self.cap = self.latest(t)
            self.bases = self.bases_at(t)
        return self.cap

    def row(self, coin: str, got: dict, t: int) -> dict:
        from openinterests.app import columns
        if self._last is not None and self._last[0] == (coin, t) and self._last[1] is got:
            return self._last[2]
        cap = self._capture(t) or {}
        one = dict(cap, ctx={coin: cap["ctx"][coin]}) if coin in (cap.get("ctx") or {}) else dict(cap, ctx={})
        row = columns.facts(one, self.bases, {"markets": {coin: got}, "at": {coin: t}}, now_ms=t,
                            closed_price=True).get(coin) or {}
        self._last = ((coin, t), got, row)
        return row


def tabulate(root) -> dict:
    """THE TABLE FROM WHAT THE PASS KEPT — its facts, the captures, the kept candles —, as the Check read them before the
    pass wrote the table: until its first write, and to start it."""
    from openinterests.market import capture
    from openinterests.market import daily_cache, markets_facts as mf
    from openinterests.app import columns
    kept = mf.load(root)
    rows = Rows(lambda t: capture.latest(root, now_ms=t),
                lambda t: {w: capture.ctx_at(root, t - ms) for w, ms in columns.WINDOW_MS.items()})
    at = {c: int(t) for c, t in (kept.get("at") or {}).items() if t}
    lines = {}
    for coin, got in sorted((kept.get("markets") or {}).items()):
        t = at.get(coin)
        if not t:
            continue
        four = (mf._load(root, coin, "4h") or {}).get("rows") or "its 4h candles not kept"
        daily = (daily_cache._load(root, coin) or {}).get("rows") or "its Daily candles not kept"
        lines[coin] = _line(coin, daily, four, rows.row(coin, got, t), t)
    return {"schema": TABLE_SCHEMA, "at": at, "lines": lines}


def _decoded(doc_) -> dict:
    """A table as written, its rows read back; ValueError when it is not a whole table of this schema."""
    if not isinstance(doc_, dict) or doc_.get("schema") != TABLE_SCHEMA:
        raise ValueError("not a check table of this schema")
    try:
        return {"at": {c: int(t) for c, t in doc_["at"].items()},
                "lines": {c: {"row": _dec(v["row"]), "trigger": v["trigger"]} for c, v in doc_["lines"].items()}}
    except (KeyError, TypeError, AttributeError, ArithmeticError) as exc:
        raise ValueError(f"a line not whole: {exc}") from None


def _parsed(data: bytes) -> dict:
    return _decoded(json.loads(data))


def _written(root) -> "dict | None":
    """The table as the pass last wrote it, untouched; None when there is none or it is not whole."""
    try:
        doc_ = json.loads((Path(root) / TABLE).read_bytes())
        _decoded(doc_)
        return doc_
    except (OSError, ValueError):
        return None


def table(root) -> dict:
    """THE TABLE THE CHECK FILTERS: the one the pass wrote, read once and kept until the pass replaces it (its inode,
    time and size); one missing or not whole — never served — is the kept data's, read now (`tabulate`), never kept."""
    p = Path(root) / TABLE
    try:
        with open(p, "rb") as f:
            st = os.fstat(f.fileno())
            key = (st.st_ino, st.st_mtime_ns, st.st_size)
            with _TABLES_LOCK:
                got = _TABLES.get(str(p))
            if got is not None and got[0] == key:
                return got[1]
            data = f.read()
        tab = _parsed(data)
    except FileNotFoundError:
        return _decoded(tabulate(root))
    except (OSError, ValueError):
        logging.getLogger(__name__).exception("the Check's table not read: the kept data read instead")
        return _decoded(tabulate(root))
    with _TABLES_LOCK:
        _TABLES[str(p)] = (key, tab)
    return tab


class Table:
    """THE CHECK'S TABLE, AS THE FACTS PASS VALUES THE MARKETS (`markets_facts.run`'s `on_valued`): the last one written
    — or the kept data's (`tabulate`) — for the markets of the universe; each market valued, its instant and its line
    (none when it has no fact, as the facts document); written whole every `TABLE_EVERY` markets and at the pass's end
    (`write`), through a file of its own then renamed — never a table half written under its name."""

    def __init__(self, root, coins, *, rows: Rows):
        self.root, self.rows, self.n = root, rows, 0
        prev = _written(root) or tabulate(root)
        coins = set(coins)
        self.at = {c: int(t) for c, t in prev["at"].items() if c in coins}
        self.lines = {c: v for c, v in prev["lines"].items() if c in coins}

    def __call__(self, coin: str, r: ev.Reading, got: dict, t: int) -> None:
        #: ITS LINE FIRST: a line that fails leaves the market's former line and instant together, never the one under
        #: the other's instant
        line = _line(coin, r.daily, r.four_hours, self.rows.row(coin, got, t), int(t)) if got else None
        self.at[coin] = int(t)
        if line is not None:
            self.lines[coin] = line
        else:
            self.lines.pop(coin, None)
        self.n += 1
        if self.n % TABLE_EVERY == 0:
            self.write()

    def write(self) -> None:
        p = Path(self.root) / TABLE
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_name(f".{p.name}.{os.getpid()}.tmp")
        try:
            tmp.write_text(json.dumps({"schema": TABLE_SCHEMA, "at": self.at, "lines": self.lines},
                                      separators=(",", ":")))
            os.replace(tmp, p)
        finally:
            tmp.unlink(missing_ok=True)


def diagnose(root, fields: dict, *, now_ms: int) -> dict:
    """THE BUILDER'S DIAGNOSTIC (D4, the mockup validated as the direction by Vincent, 2026-11-13; Conditions → Trigger
    since Context and Setup are one part): at any time, a filter over the table the hourly pass kept (`table`) — each
    market's row of facts at its instant, its Trigger at each unit's close —: the markets over the strategy's volume
    floor; those whose Conditions hold, don't, or lack a figure; of those that hold, the Trigger at the unit's last close
    — the judge's own (`judge`). `{"markets", "data_ms": [first, last] instants of the data, "close_ms", "conditions",
    "trigger", "list": [{coin, trigger}]}`. No idea created, nothing saved, nothing read from the network, nothing
    computed again from the captures or the candles; rules outside the parts said (`{"say"}`)."""
    from openinterests.market import markets_facts as mf
    from openinterests.ideas.strategies import starting
    try:
        rules = starting.simple_rules(fields)
    except ValueError as exc:
        return {"say": str(exc)}
    d = dict(rules, id="diagnostic", name="Diagnostic", version=0)
    comp, uni = d["result"]["composition"], d["selection"]["universe"]
    unit = comp["configuration"]["timeframe"]
    conds = [c for c in d["selection"]["criteria"] if c.get("role") != "setup" and c.get("enabled") is not False]
    if any(c["element"] not in ROW_ELEMENTS for c in conds):
        return {"say": "a Condition outside Data's readings, measures and levels"}
    trig_c = next(c for c in d["selection"]["criteria"] if c.get("role") == "setup")
    n = trig_c["params"]["n"]
    tab = table(root)
    cond = {"hold": 0, "no": 0, "no_data": 0}
    trig = {"hold": 0, "no": 0, "no_data": 0}
    at_of = tab["at"]
    #: ONE CLOSE FOR THE PANEL, NEVER A MARKET'S OLDER ONE UNDER ITS NAME (independent review of 536b91b2): the unit's
    #: last close by the newest fresh facts; a market read before it has no trigger said at it; facts older than Markets'
    #: freshness (`markets_facts.FRESH_MS`) are no data, never « now »
    fresh = [t for t in at_of.values() if now_ms - t <= mf.FRESH_MS]
    close_ms = _unit_close(unit, max(fresh) // H * H) if fresh else _unit_close(unit, now_ms // H * H)
    floor = D(uni["notional_24h_floor"])
    out, ats = [], []
    for coin, line in sorted(tab["lines"].items()):
        t = at_of.get(coin)
        if not t:
            continue
        row = line["row"]
        vol = row.get("volume")
        if vol is not None and D(str(vol)) < floor:
            continue                                    # under its volume floor: not one of its markets
        if now_ms - t > mf.FRESH_MS or vol is None:
            cond["no_data"] += 1
            continue
        ats.append(t)
        own = _unit_close(unit, t // H * H)
        r = ev.Reading(coin=coin, signal_candle_ms=t // (4 * H) * (4 * H) - 4 * H, at_ms=t, closed_at_ms=own,
                       markets=row)
        states = [ev.judge(c, r).state for c in conds]
        if any(x == ev.FAIL for x in states):
            cond["no"] += 1
            continue
        if any(x != ev.PASS for x in states):
            cond["no_data"] += 1
            continue
        cond["hold"] += 1
        #: THE TRIGGER ALONE (finding 6): its close against its level at the panel's close — a plan the judge would
        #: refuse is not « no trigger »
        at_unit = line["trigger"][unit]
        k = at_unit[comp["direction"]][n] if own == close_ms and at_unit["at"] == close_ms else "no_data"
        trig[k] += 1
        out.append({"coin": coin, "trigger": k})
    order = {"hold": 0, "no": 1, "no_data": 2}
    return {"unit": unit, "markets": sum(cond.values()), "data_ms": [min(ats), max(ats)] if ats else None,
            "close_ms": close_ms, "conditions": cond, "trigger": trig,
            "list": sorted(out, key=lambda m: (order[m["trigger"]], m["coin"]))}


def produced(book: dict, strategy: str, *, unit: str, now_ms: int) -> dict:
    """THE IDEAS REALLY PRODUCED AT THE UNIT'S LAST CLOSE BY THE RULES IN SERVICE THEN (Vincent's objection, 2026-11-13:
    never the draft's): `{"close_ms", "state", …}` — « judged » (the last pass's instant, the ideas' markets, the markets
    whose data came late, the version that judged), « late » (none judged, its data late), « pending » (not yet: the pass
    covering it may still come, `until_ms`), « passed » (none: no idea can come from it now, `next_ms`)."""
    close = _unit_close(unit, now_ms)
    #: OF ITS UNIT ONLY (Codex's review of ca10ff87): midnight is a 4H and a Daily close — a strategy saved with another
    #: unit never lends the former unit's ideas to the new one
    hows = [v for k, v in (book.get("how") or {}).items()
            if k.split("|")[0] == strategy and v["close_ms"] == close and v.get("unit", unit) == unit]
    born = [i for i in (book.get("ideas") or {}).values()
            if i["strategy"] == strategy and i["close_ms"] == close and i.get("unit", unit) == unit]
    done = [v for v in hows if not v.get("late")]
    late = [v for v in hows if v.get("late")]
    #: A BOOK WRITTEN BEFORE THE RECORD (finding 5): the close's ideas themselves say it was judged
    done = done or [{"at_ms": i.get("judged_at_ms") or close, "version": i.get("version")} for i in born]
    base = {"close_ms": close, "unit": unit}
    if done:
        got = dict(base, at_ms=max(v["at_ms"] for v in done), ideas=sorted(i["coin"] for i in born), late=len(late),
                   version=max(v.get("version") or 0 for v in done), judged=len(done))
        #: STILL JUDGING WHILE ITS WINDOW HOLDS (finding 2): the pass writes market by market for most of an hour
        if receivable(close, now_ms):
            return dict(got, state="judging", until_ms=close + COVER_MS)
        return dict(got, state="judged")
    if late:
        return dict(base, state="late", late=len(late), version=max(v.get("version") or 0 for v in late))
    if receivable(close, now_ms):
        return dict(base, state="pending", until_ms=close + COVER_MS)
    return dict(base, state="passed", next_ms=close + STEP[unit])


def check(root, body: dict, *, now_ms: int) -> dict:
    """THE BUILDER'S « CHECK » (D4): the draft's diagnostic now (`diagnose`); and, for a saved strategy, the ideas its
    rules in service really produced at the unit's last close (`produced`) — with the version saved now and whether it is
    active, so that the page says when the draft is not what judged them."""
    from openinterests.ideas.strategies import store
    out = diagnose(root, body.get("fields") or {}, now_ms=now_ms)
    ident = body.get("id")
    if "say" in out or not ident:
        return out
    vs = store.versions(root, ident)
    if not vs:
        return out
    unit = vs[-1]["result"]["composition"]["configuration"]["timeframe"]
    #: WITH THE RECORDS PENDING (`PENDING`): the closes judged so far in the pass running, as when it wrote each market
    try:
        book = _replayed(root)[0]
    except OSError:
        book = load(root)                               # the records not read: the book as written
    return dict(out, produced=dict(produced(book, ident, unit=unit, now_ms=now_ms),
                                   saved=vs[-1].get("version"),
                                   active=ident in store.observed(root)))


class Judge:
    """One facts pass's judge: the active simple strategies read once; the book as its last pass left it (`recover`);
    each market's change appended to `PENDING`, the book written whole when its ideas change — an idea born, ended or
    forgotten — and at the pass's end (`flush`); the market's row of Markets' facts built as Markets builds it
    (`columns.facts`), on the capture current at the market's instant."""

    def __init__(self, root, docs: list, *, sizes, latest=None, bases_at=None, now_ms: int, rows: "Rows | None" = None,
                 held=None):
        self.root, self.docs, self.sizes = root, docs, sizes
        #: THE STRATEGIES IN SERVICE AT THE PASS'S START, read before its strategies (`held`, Codex on a1628ae9: a Delete
        #: between the two never escapes): one of them out of service at an idea's birth publishes none
        self.held = set(store.observed(root) if held is None else held)
        #: THE ROWS THE CHECK'S TABLE BUILDS TOO (`Rows`): each market's built once a pass
        self.rows = rows or Rows(latest, bases_at)
        self.book = recover(root)
        self.born, self.ended = [], []
        #: THE BOOK BY MARKET, ONCE A PASS (plan A6, lot 7); THE CLOSES NOT JUDGED, PAST THEIR PASS: {strategy: markets}
        self.index, self.late = by_coin(self.book), {}
        #: the instant of the last market whose change the book file lacks (None: it lacks none); the ideas the file
        #: leaves out of the book — none, as just read; whether the next market writes the book whatever it changed (a
        #: market failed midway, or a write refused: as when the book was written after each market)
        self.due, self.gone, self.behind = None, frozenset(), False

    def row(self, coin: str, got: dict, t: int) -> dict:
        return self.rows.row(coin, got, t)

    def __call__(self, coin: str, r: ev.Reading, got: dict, t: int) -> None:
        def sz():
            return ((self.sizes() if callable(self.sizes) else self.sizes) or {}).get(coin)
        try:
            out = update(self.book, self.docs, r, self.row(coin, got, t), sz=sz, now_ms=t, index=self.index)
        except Exception:
            self.behind = True                          # the book may have changed before the failure
            raise
        if out["born"]:
            #: STILL IN SERVICE WHEN BORN (Codex on 769b6f5b: the pass holds its strategies from its start, Delete and
            #: Pause act meanwhile): an idea of a strategy deleted or paused since is never published — read again at a
            #: birth only, rare
            gone = self.held - set(store.observed(self.root))
            for i in [i for i in out["born"] if self.book["ideas"][i]["strategy"] in gone]:
                self.book["ideas"].pop(i)
                if i in self.index.get(coin, ()):
                    self.index[coin].remove(i)
                out["born"].remove(i)
        self.born += out["born"]
        self.ended += out["ended"]
        for s, why in out["why"].items():
            if why == PAST:
                self.late[s] = self.late.get(s, 0) + 1
        if not (out["born"] or out["ended"] or out["why"]):
            return
        #: THE MARKET'S CHANGE, KEPT FIRST: its ideas born or ended, its closes judged and how, as they are now
        keys = [f"{d['id']}|{coin}" for d in self.docs]
        rec = {"t": int(t), "ideas": {i: self.book["ideas"][i] for i in out["born"] + out["ended"]},
               "judged": {k: self.book["judged"][k] for k in keys if k in self.book["judged"]},
               "how": {k: self.book["how"][k] for k in keys if k in (self.book.get("how") or {})}}
        if self.behind:
            #: A MARKET FAILED MIDWAY, OR A WRITE REFUSED, BEFORE: its changes are in no record — the whole book kept
            rec = {"t": int(t), "ideas": self.book["ideas"], "judged": self.book["judged"],
                   "how": self.book.get("how") or {}}
        self.due = int(t)
        try:
            p = _pending(self.root)
            p.parent.mkdir(parents=True, exist_ok=True)
            with open(p, "ab") as f:
                #: a line of its own, even after a record cut by a stop
                f.write(b"\n" + json.dumps(rec, separators=(",", ":")).encode())
        except Exception:                                # noqa: BLE001 — not kept: the book written now, as before
            logging.getLogger(__name__).exception("trade ideas: %s not kept pending", coin)
            self.behind = True
        #: THE IDEAS THE PAGES READ, AS AFTER EACH MARKET BEFORE: written at once when one is born, ends or is forgotten
        if out["born"] or out["ended"] or self.behind or forgotten(self.book, now_ms=self.due) != self.gone:
            self.flush()

    def flush(self) -> None:
        """The book written whole when it lacks a market's change — as that market's own write would have been, at its
        instant (`save`) —, then the records pending dropped."""
        if self.due is None:
            return
        self.behind = True                              # until written
        save(self.root, self.book, now_ms=self.due)
        self.gone = forgotten(self.book, now_ms=self.due)
        self.due, self.behind = None, False
        _pending(self.root).unlink(missing_ok=True)


# -- the notification (Trade Ideas mandate §5.6) --------------------------------------------------------------------

NOTIFIED = "notified.json"


def _notified_path(root) -> Path:
    return Path(root) / DIR / NOTIFIED


def notified(root) -> dict:
    """{idea id: {"at_ms", "recap"}}: the ideas already in a recap — « never twice », across restarts."""
    try:
        return dict(json.loads(_notified_path(root).read_text()))
    except (OSError, ValueError, TypeError):
        return {}


def _mark(root, ids, *, at_ms: int, recap: str, now_ms: int) -> None:
    got = notified(root)
    got.update({i: {"at_ms": int(at_ms), "recap": recap} for i in ids})
    #: KEPT AS LONG AS AN IDEA IS (`KEEP_ENDED_MS` past its validity at the latest)
    got = {k: v for k, v in got.items() if now_ms - int(v["at_ms"]) <= KEEP_ENDED_MS + 30 * 86_400_000}
    p = _notified_path(root)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(f".{p.name}.tmp")
    tmp.write_text(json.dumps(got, separators=(",", ":")))
    os.replace(tmp, p)


def message(ideas_, *, header: str, url: "str | None") -> str:
    """ONE RECAP (§5.6, maquettes parcours 0): « New ideas · 4H close 13:00 », a line per idea — its market, its side,
    its thesis — and a link that opens the asset on its card; no Approve, no order. Telegram's HTML."""
    from html import escape
    from openinterests.app import ui
    lines = [f"<b>{escape(header)}</b>"]
    for i in ideas_:
        link = f"{(url or '').rstrip('/')}/asset/{ui.slug(i['coin'])}/?idea={i['id']}"
        lines.append(f"<b>{escape(ui.short(i['coin']))}</b> · {'Long' if i['direction'] == 'long' else 'Short'} · "
                     f"{escape(i['name'])} · <a href=\"{escape(link, quote=True)}\">Open idea ›</a>")
    return "\n".join(lines)


def notify(root, *, now_ms: int, send, url: "str | None", approval_dir=None, traded=None) -> list:
    """THE IDEAS' RECAPS (§5.6), through the existing preferences (`recaps`): at each close, a message per close with
    its new ideas; at chosen times, one recap at the slot due. Only a live idea of a strategy in the recaps, never one
    already sent or taken by a trade; marked once its message is sent — a message refused is sent again next run. The ids
    sent."""
    from openinterests.ideas import recaps
    from openinterests.app import ui
    prefs = recaps.read(root)
    #: ONLY THE STRATEGIES FOLLOWED (Strategies, lot 4): an unfollowed one keeps its ideas in Markets, unnotified.
    #: FOLLOW IS THE ONE SETTING (Vincent, 2026-11-14: « un seul réglage Follow, qui inclut les récapitulatifs selon
    #: les préférences globales »): every strategy followed is in the recaps, at the global preference's moments
    on = {d["id"] for d in active(root)} & store.following(root)
    done, gone = notified(root), taken(root, approval_dir)
    #: ONLY WHAT CAN BE TRADED HERE (independent review, UX-I2): `traded`, the order network's markets — None, every one
    pending = [i for i in live(load(root), strategies=on) if i["id"] not in done and i["id"] not in gone
               and (traded is None or i["coin"] in traded)]
    groups = []
    if prefs["mode"] == "times":
        slot = recaps.due(prefs, now_ms=now_ms, done_keys=set(recaps.done(root)), pass_done=lambda close: True)
        if slot is not None and pending:
            groups.append((f"New ideas · Recap {slot['hm']}", sorted(pending, key=lambda i: (i["close_ms"], i["coin"]))))
    else:
        by = {}
        for i in sorted(pending, key=lambda i: (i["close_ms"], i["coin"])):
            by.setdefault((i["unit"], i["close_ms"]), []).append(i)
        groups = [(f"New ideas · {ui.UNIT_WORDS[u]} close {ui.paris(c)}", xs) for (u, c), xs in sorted(by.items(),
                                                                                                   key=lambda kv: kv[0][1])]
    out = []
    for header, xs in groups:
        send(message(xs, header=header, url=url))      # raises: nothing marked, sent again next run
        _mark(root, [i["id"] for i in xs], at_ms=now_ms, recap=header, now_ms=now_ms)
        out += [i["id"] for i in xs]
    return out


# -- the Builder's preview (Trade Ideas mandate §6.4) ---------------------------------------------------------------

