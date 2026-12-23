"""THE NIGHT (epic-pre-order-review, technical design 2.3.0, AD-81, AD-83; coach spine AD-57, AD-61): once a day at 00:20
UTC (`scripts/machine/night.py`, `openinterests-night.timer`), Testnet and Mainnet each on its own data root.

Per account of the network's data root: a complete history insights pass (`account.insights.run`: its trades, their
reviews, targets and G1's set), then each review session ended and not written yet (`preorder.record.outcomes`,
abandoned ones included, as the review's route writes them at a request). Per person (`deploy/person.json`; an account
it does not name is a person of its own): the replays of every original still running and the register's new lines
(`coach.outcomes`), the effects (`coach.effects`, in R and on the nets in dollars), the candidates (`coach.candidates`),
the next catalogue version (`coach.versions`), and the week's and the month's files of the week and the month before
(`coach.week`), written again each night while outcomes still end in them. Then, last, each account's watchlist
(`app.watchlist_pass`, `app.watchlist_report`: the agent's pass, rehearsed only while it is off, and the month's report).
After everything else, each new position's entry context (`coach.entry_context`: the market's map at its first fill).

Hyperliquid is read through `read` only (the insights pass's account reads, the 15-minute candles and the funding of
the originals replayed), as the background reader « night » within the background's one ceiling, the other background
readers but those `market.candles.NIGHT_BESIDE` names standing aside while it reads; a read it cannot make by its end
(`END_S`, short of its unit's hour), or that never fits the ceiling, stops it there as a kill (`Incomplete`), and it fails,
saying « incomplete » and what it did not read. It places no order, signs
nothing, writes nothing in `trades`, never deletes."""
from __future__ import annotations

import contextlib
import time
from decimal import Decimal as D
from pathlib import Path

READER = "night"
#: A VARIABLE NAMING A KEY STOPS THE NIGHT (`simulation.pilot.refuse_keys`' rule, without its import: the pilot module
#: loads Machine's approval chain, which the night never reaches — adversarial review of b1193d08)
KEY_MOTIFS = ("PRIVATE", "SECRET", "_KEY", "MNEMONIC", "SEED")


class Refused(Exception):
    """A night that never runs: a key in its environment, a root or a network missing."""


def refuse_keys(environ) -> None:
    suspects = sorted(n for n in environ if any(m in n.upper() for m in KEY_MOTIFS))
    if suspects:
        raise Refused(f"environment carries {suspects} — the night never runs next to a key")
M15 = 15 * 60_000
H = 3_600_000
#: ONE `candleSnapshot` ANSWERS AT MOST THIS MANY CANDLES: 52 days of 15 minutes, past an original's 22
MOST_CANDLES = 5000
FUNDING_ROWS = 500


# -- the network's reads ---------------------------------------------------------------------------------------------

def readers(read, now_ms: int, sessions: list) -> tuple:
    """`(candles_of, rates_of)` for `coach.measure.replayed`, each market read once: its closed 15-minute candles from
    the earliest original replayed on it (a candle still forming is never read: `market.candles.read`), its hourly
    funding paid over the same span (`fundingHistory`, paged). A read that fails: None, the replay « candles not read »
    or its funding unread, and the session stays running."""
    from openinterests.coach import replay as rp
    from openinterests.market import candles as cd
    first: dict = {}
    for s in sessions:
        o = rp.from_session(s)
        if o is not None:
            first[o.coin] = min(first.get(o.coin, o.at_ms), o.at_ms)
    candles, rates = {}, {}

    def candles_of(coin, _from_ms):
        if coin not in candles:
            start = first.get(coin, _from_ms) // M15 * M15
            end = min(int(now_ms), start + MOST_CANDLES * M15)
            try:
                candles[coin] = cd.read(coin, "15m", start, end, post=read)
            except Exception:                           # noqa: BLE001 — unread: never a candle guessed
                candles[coin] = []
        return candles[coin]

    def rates_of(coin):
        if coin not in rates:
            try:
                rates[coin] = funding(read, coin, first.get(coin, now_ms) // H * H, int(now_ms))
            except Exception:                           # noqa: BLE001 — unread: said, never zero
                rates[coin] = None
        return rates[coin]
    return candles_of, rates_of


def funding(read, coin: str, start_ms: int, now_ms: int) -> dict:
    """`{time_ms: rate}` of Hyperliquid's paid hourly funding on `coin` from `start_ms`, paged; a failure raises."""
    out, t = {}, int(start_ms)
    while t < now_ms:
        rows = read({"type": "fundingHistory", "coin": coin, "startTime": t, "endTime": int(now_ms)})
        if not isinstance(rows, list):
            raise ValueError("fundingHistory: answer is not a list")
        last = None
        for r in rows:
            if not isinstance(r, dict) or r.get("coin") != coin or not isinstance(r.get("time"), int):
                raise ValueError("fundingHistory: unexpected row")
            out[r["time"]] = str(r["fundingRate"])
            last = r["time"]
        if last is None or len(rows) < FUNDING_ROWS:
            break
        t = last + 1
    return out


#: HYPERLIQUID'S WEIGHTS, AS `orders.budget` COUNTS THEM (`weight` + `most`), without importing the signed trading's
#: package (no module of coach/ imports it; `tests/test_coach_night.py` pins them equal to `orders.budget`'s)
LIGHT = frozenset(("l2Book", "allMids", "clearinghouseState", "orderStatus", "spotClearinghouseState", "exchangeStatus"))
PER_20 = frozenset(("recentTrades", "historicalOrders", "userFills", "userFillsByTime", "fundingHistory", "userFunding",
                    "nonUserFundingUpdates", "twapHistory", "userTwapSliceFills", "userTwapSliceFillsByTime"))
MOST = {"userFunding": 25, "candleSnapshot": 84}


def cost(body: dict) -> int:
    """A read's weight and the most its answer may add, bounded by its own span for candles and funding rows."""
    import math
    from openinterests.market.candles import INTERVAL_MS
    kind = body.get("type")
    base = 2 if kind in LIGHT else 60 if kind == "userRole" else 20
    cap = MOST.get(kind, 100 if kind in PER_20 else 0)
    if kind == "candleSnapshot":
        req = body.get("req") if isinstance(body.get("req"), dict) else {}
        step, per = INTERVAL_MS.get(str(req.get("interval"))), 60
    elif kind == "fundingHistory":
        req, step, per = body, 3_600_000, 20
    else:
        return base + cap
    start, end = req.get("startTime"), req.get("endTime")
    if not step or type(start) is not int or type(end) is not int or end < start:
        return base + cap
    return base + min(cap, math.ceil((end // step - start // step + 1) / per))


#: THE NIGHT'S END, FROM ITS FIRST READER: short of its unit's TimeoutStartSec (3 600 s), so that a night the ceiling
#: never lets read ends by itself, says « incomplete » and what it did not read, and fails (Mainnet, 2026-12-21: killed
#: at the hour, its kill counted a success, nothing said)
END_S = 50 * 60


class Incomplete(BaseException):
    """A READ THE NIGHT DOES NOT MAKE (`paced`): past its end, or heavier than the background's ceiling now. Nothing
    spent, nothing asked — AND THE NIGHT STOPS THERE, AS A KILL (reviews of #1825: a refusal the insights pass caught
    wrote a part over the last pass — every R « not read », profiles and G1's set from a part): not an `Exception`, so
    no `except Exception` of the insights pass, its context or the account's history reads swallows it; nothing more of
    that account is written, no further account nor person's part is run (`run`)."""


def paced(root, net: str, *, clock=time.time, sleep=time.sleep, end_s=None):
    """`(read, measures)`: the network's public `info` within the background's one ceiling as « night », each read's
    weight spent before it (`cost`: its weight and the most its answer may add) — the other background readers but
    `market.candles.NIGHT_BESIDE` standing aside while it reads (`NIGHT_RUNNING`). NEVER PAST ITS END (`END_S` from now,
    or `end_s`), NEVER HEAVIER THAN THE CEILING NOW: a read that could not be spent by then, or never fits, raises
    `Incomplete` at once, unread, and is kept in `read.unread` (`run` stops and says it, `failures` fails on it)."""
    from openinterests.execution import network
    from openinterests.market import candles as cd
    pacer = cd.pacer_for(root, READER, clock=clock, sleep=sleep)
    ask = network.reader(net)
    end = clock() + (END_S if end_s is None else end_s)
    unread: list = []

    def refused(body):
        req = body.get("req") if isinstance(body.get("req"), dict) else {}
        unread.append(f"{body.get('type')} {str(body.get('user') or body.get('coin') or req.get('coin') or '')[:10]}"
                      .strip())
        return Incomplete(f"no room before the night's end: {body.get('type')} not read")

    def read(body):
        left = end - clock()
        if left <= 0:
            raise refused(body)
        pacer.within = left
        try:
            pacer.spend(cost(body))
        except cd.Deferred:
            raise refused(body) from None
        return ask(body)
    read.unread = unread
    return read, lambda: {"weight": pacer.total, "unread": len(unread)}


# -- one account ---------------------------------------------------------------------------------------------------------

def account_pass(root, net: str, address: str, *, now_ms: int, read, insights_run=None) -> dict:
    """THE ACCOUNT'S PART: a complete insights pass, then its sessions' outcomes not written yet. `{rows, profiles, lines,
    entries, said}`: its record's trades and profiles, its review lines of 60 days, its journaled entries (None: not
    read), what was done."""
    from openinterests.account import files as account_files, insights
    from openinterests.coach import join, outcomes
    from openinterests.preorder import record
    said: dict = {}
    with account_files.account(address):
        try:
            (insights_run or insights.run)(root, net, address, now_ms=now_ms, read=read)
        except Exception as exc:                        # noqa: BLE001 — the record as kept; the next night again
            said["insights"] = f"{type(exc).__name__}: {exc}"[:200]
        rec = insights.record(root, net) or {}
        #: COMPLETE ONLY AS THE RECORD SAYS IT (review of b1193d08): a pass that read part of the account returns too
        if "insights" not in said:
            status = (rec.get("last") or {}).get("status")
            said["insights"] = "complete" if status == insights.COMPLETE else f"pass {status or 'not recorded'}"
    folder = account_files.account_root(root, address, net)
    entries = join.read_entries(folder / join.TRADING_FILE)
    #: THE JOURNAL KEEPS 64 ENTRIES (`orders.state.JOURNALED`), THE RECORD'S `joined` EVERY ONE ITS PASSES LOOKED AT
    #: (AD-76): their union, so a month's orders stay counted and a sent session never reads as abandoned once its
    #: entry has left the journal (reviews of b1193d08). The journal unread stays None: never « abandoned » on a guess.
    #: An entry kept before its order's kind was (no `gtc`) is counted; the session it ends is never written, neither
    #: sent, changed nor abandoned on a guess (second delta review): it waits, then leaves the window unwritten.
    unknown: set = set()
    if entries is not None:
        seen = {e.get("cloid") for e in entries}
        kept = [dict({"coin": v["coin"], "at": int(v["at"]), "long": bool(v.get("long")), "cloid": c},
                     **({"gtc": bool(v["gtc"])} if "gtc" in v else {}))
                for c, v in sorted((rec.get("joined") or {}).items())
                if isinstance(v, dict) and v.get("coin") and v.get("at") is not None and c not in seen]
        entries = entries + kept
        unknown = {e["cloid"] for e in kept if "gtc" not in e}
    lines = outcomes.review_lines(folder, now_ms - outcomes.READ_MS, now_ms)
    written = 0
    #: EACH SESSION ENDED, ITS OUTCOME (AD-42, as the route writes it at the account's next request): the journal
    #: unread, none — never « abandoned » for want of a read
    #: ONLY ON A COMPLETE PASS (delta review of c4333f3a): its record unread, its `joined` is too, and a sent session
    #: whose entry left the journal would read as abandoned for good
    for o in (record.outcomes(lines, entries, now_ms) if said["insights"] == "complete" else ()):
        if o["outcome"] != record.OPEN and (o.get("entry") or {}).get("cloid") not in unknown:
            record.append(folder, {"kind": record.OUTCOME, "v": record.V, "t_ms": int(now_ms),
                                   "coin": o["session"].rpartition("@")[0], **o})
            written += 1
    if written:
        lines = outcomes.review_lines(folder, now_ms - outcomes.READ_MS, now_ms)
    said["sessions_ended"] = written
    return {"rows": list(rec.get("trades") or ()), "profiles": rec.get("profiles"), "lines": lines,
            "entries": entries, "said": said}


def _usd_rows(rows) -> list:
    """The rows with their net in place of their R, for the trades that have an R (the same samples, in dollars)."""
    return [dict(r, r=r["net"]) if r.get("r") is not None else r for r in rows or ()]


# -- one person ----------------------------------------------------------------------------------------------------------

def person_pass(person_dir, accounts: dict, *, now_ms: int, read, readers_of=None, spotting_root=None) -> dict:
    """THE PERSON'S PART (`accounts` `{address: account_pass(...)}`): the register's new lines, the effects, the
    candidates, the next version, the week's and the month's files. Returns what it did."""
    from openinterests.coach import candidates as cand, effects as fx, measure, outcomes, replay as rp, versions
    from openinterests.preorder import catalogue as cm
    person_dir = Path(person_dir)
    reg = outcomes.register(person_dir, now_ms - outcomes.READ_MS - 31 * outcomes.DAY_MS, now_ms)
    written = outcomes.keys(reg)
    said: dict = {"ended": 0, "running": 0}
    for address, acc in accounts.items():
        #: ITS INSIGHTS PASS NOT COMPLETE: its rows may be old or none (the winners' holding time, a changed trade's
        #: close), its sessions wait for the next night — never ended on a guess (adversarial review of b1193d08)
        if acc["said"].get("insights") != "complete":
            said.setdefault("waiting", []).append(address)
            continue
        run = outcomes.running(acc["lines"], reg, address, now_ms)
        candles_of, rates_of = (readers_of or readers)(read, now_ms, run)
        measured = measure.replayed(run, candles_of, hold_ms=rp.winners_hold_ms(acc["rows"]), rates_of=rates_of)
        ended = [x for x in (outcomes.ended(s, address, acc["rows"]) for s in measured) if x is not None]
        said["ended"] += len(outcomes.append(person_dir, ended, written))
        said["running"] += len(run) - len(ended)
    everything = outcomes.register_all(person_dir)
    per, per_usd, kept_samples, last_of = {}, {}, [], {}
    #: A SIMPLE FACT COUNTED APART FROM ITS COMBINED FACT (technical design 2.6.0, AD-106): the packaged version's rule
    combined = cm.load().combined
    for address, acc in accounts.items():
        #: EACH UNIT'S LAST REAL TRADE (the week's question's « Your last »), never a replayed original; from a COMPLETE
        #: pass only, its rows else old or none (adversarial review of #1792 c7225082)
        if acc["said"].get("insights") == "complete":
            last_of[address] = fx.lasts(acc["rows"], combined=combined)
        mine = fx.samples(acc["rows"], outcomes.effect_replays(everything, address), combined=combined)
        kept_samples += mine
        per[address] = fx.observe(mine)
        per_usd[address] = fx.observe(fx.samples(_usd_rows(acc["rows"]),
                                                 outcomes.effect_replays(everything, address, usd=True),
                                                 combined=combined))
    effects, usd_effects = fx.combine(per), fx.combine(per_usd)
    found = cand.mine({a: {"rows": acc["rows"], "profiles": acc["profiles"]} for a, acc in accounts.items()}, effects,
                      now_ms=now_ms)
    #: HIS ANSWERS TO THE WEEK'S QUESTION RECORDED BEFORE THIS NIGHT'S CUT-OFF (technical design 2.6.0, AD-103, AD-104);
    #: the file unreadable, the version's own kept (None), said
    from openinterests.coach import decisions as dc
    try:
        decided = dc.applied(dc.read(person_dir), now_ms)
    except dc.Unreadable:
        decided = None
        said["decisions"] = "unreadable"
    fires = {u: fx.fires_after(kept_samples, u, d["at_ms"]) for u, d in (decided or {}).items()}
    doc, proposals = versions.next_version(cm.load().doc, versions.current(person_dir), effects, now_ms=now_ms,
                                           candidates=found, decided=decided, fires_after=fires,
                                           lasts=fx.latest(last_of))
    if doc is not None:
        versions.write(person_dir, doc)
        said["version"] = doc["version"]
    said["files"] = files(person_dir, accounts, now_ms=now_ms, proposals=proposals, usd_effects=usd_effects,
                          spotting_root=spotting_root)
    return said


def files(person_dir, accounts: dict, *, now_ms: int, proposals=(), usd_effects=None, spotting_root=None) -> list:
    """The week's and the month's files of the week and the month before, per account, written again. With
    `spotting_root`, the week's file holds spotting's agreement over the week (S4, AD-89): market-level, the same in
    every person's file, read from spotting's events and typical orders only, never with his trades."""
    from openinterests.coach import agreement, outcomes, week
    from openinterests.preorder import catalogue as cm
    from openinterests.spotting import store as spotting_store
    out = []
    usd = {u: {"kept": None if e["kept"] is None else str(D(e["kept"]).quantize(D("0.01")))}
           for u, e in (usd_effects or {}).items()}
    rows = {r["id"]: r for r in cm.load().doc.get("rows") or ()}
    titles = {f: week._title(r) for f, r in rows.items()}
    for kind, (name, start, end) in (("week", week.week_before(now_ms)), ("month", week.month_before(now_ms))):
        reg = outcomes.register(person_dir, start, end)
        doc = {"v": week.V, "person": Path(person_dir).name, "name": name, "start_ms": start, "end_ms": end,
               "at_ms": int(now_ms),
               "accounts": {a: week.figures(a, reg, acc["lines"], acc["entries"], acc["rows"], start, end)
                            for a, acc in sorted(accounts.items())},
               "learned": week.learned(week.versions_in(person_dir, start, end), usd) if kind == "week" else [],
               "proposals": list(proposals or ())}
        if kind == "week" and spotting_root is not None:
            doc["spotting"] = agreement.shares(spotting_store.events_in(spotting_root, start, end),
                                               spotting_store.typical_in(spotting_root, start, end), start, end,
                                               cm.load())
        doc["lines"] = week.week_lines(doc) if kind == "week" else week.month_lines(doc, titles)
        out.append(week.write(person_dir, f"{kind}-{name}", doc).name)
    return out


# -- the whole night ---------------------------------------------------------------------------------------------------

def watchlist_step(root, net: str, address: str, acc: dict, *, start_ms: int, now_ms: int, read) -> None:
    """THE ACCOUNT'S WATCHLIST, THE NIGHT'S LAST STEP (agent watchlist, story 8.2, AD-4): the agent's pass where it keeps
    the list, a rehearsal for the followed account while it is off, then the month's report. Results only from the
    record this night completed. Said beside the account's; a failure is said, the others go on.

    WHILE THE AGENT IS OFF, A REFUSED READ FAILS NOTHING (adversarial review of 8a4d3538): the rehearsal's positions are
    the night's last read, so it is said « not rehearsed », the month's reports, which read nothing of Hyperliquid, still
    written. Once on, it goes through and fails the night."""
    from openinterests.account import files as account_files
    from openinterests.app import watchlist as wl, watchlist_pass as wp, watchlist_report as wr
    said = acc["said"]
    trades = acc["rows"] if said.get("insights") == "complete" else None
    unread = getattr(read, "unread", [])
    before = len(unread)
    try:
        with account_files.account(address):
            keeps, ours = wp.kept_by_agent(root, address), wp.followed(root, address)
            if keeps or ours:
                try:
                    said["watchlist"] = wp.run(root, address, trades=trades, start_ms=start_ms, now_ms=now_ms, read=read,
                                               rehearse=not keeps)
                except Incomplete as exc:
                    if keeps:
                        raise
                    said["watchlist"] = f"not rehearsed: {exc}"
                    del unread[before:]
            if trades is None:
                return
            try:
                wl.load_strict(root)
            except Exception as exc:                    # noqa: BLE001 — another user's profile never fails every night
                if ours:
                    raise
                said["watchlist_month"] = f"not written, its list is not read: {type(exc).__name__}"
                return
            if (month := wr.write(root, address, trades, now_ms=now_ms)):
                said["watchlist_month"] = month
    except Exception as exc:                            # noqa: BLE001 — one account's list never stops the others'
        said["watchlist_failed"] = f"{type(exc).__name__}: {exc}"[:200]


def run(root, net: str, *, now_ms: int, read, person_path=None, insights_run=None, readers_of=None, log=print,
        clock=None) -> dict:
    """THE NIGHT ON `root`'s `net` FOLDER: every account with data, then every person, then each account's watchlist
    (`watchlist_step`, at `clock`'s time; last, so that a read refused there costs nothing else of the night).
    `{accounts: {address: said}, persons: {person: said}}`; an account or a person that fails is said, the others go
    on."""
    from openinterests.account import files as account_files
    from openinterests.coach import person
    out = {"accounts": {}, "persons": {}}
    by_person: dict = {}
    for folder in account_files.accounts_with_data(root, net):
        address = folder.name.lower()
        by_person.setdefault(person.of(address, person_path), []).append(address)
    #: THE FILE'S PERSON FIRST, each person's accounts then its own part: a night cut short (its hour, a switch) has
    #: served Vincent's (adversarial review of b1193d08)
    first = (person.read(person_path) or {}).get("person")
    done: dict = {}
    try:
        for name in sorted(by_person, key=lambda n: (n != first, n)):
            passes = {}
            for address in by_person[name]:
                try:
                    passes[address] = account_pass(root, net, address, now_ms=now_ms, read=read,
                                                   insights_run=insights_run)
                    out["accounts"][address] = passes[address]["said"]
                except Exception as exc:                # noqa: BLE001 — one account never stops the others
                    out["accounts"][address] = {"failed": f"{type(exc).__name__}: {exc}"[:200]}
            if not passes:
                continue
            done.update(passes)
            try:
                out["persons"][name] = person_pass(Path(root) / net / person.COACH / name, passes, now_ms=now_ms,
                                                   read=read, readers_of=readers_of, spotting_root=root)
            except Exception as exc:                    # noqa: BLE001 — one person never stops the others
                out["persons"][name] = {"failed": f"{type(exc).__name__}: {exc}"[:200]}
        for address, acc in done.items():
            watchlist_step(root, net, address, acc, start_ms=now_ms, read=read,
                           now_ms=now_ms if clock is None else int(clock() * 1000))
        #: THE ENTRY CONTEXT, AFTER ALL THE REST: silent, its refused reads and its failure cost nothing else
        try:
            from openinterests.coach import entry_context
            out["entry_context"] = entry_context.run(root, net, sorted(done), now_ms=now_ms, read=read)
        except Exception as exc:                        # noqa: BLE001 — said; the next night catches up
            out["entry_context"] = {"failed": [f"{type(exc).__name__}: {exc}"[:200]]}
    except Incomplete:
        #: A READ REFUSED (`paced`): THE NIGHT STOPS THERE, AS A KILL — the account it was reading left as far as its
        #: pass had written it (S1's record before its reads' end, the context's after; `join.carried` keeps G1's
        #: rows), no further account, no person's part after it
        pass
    #: THE READS REFUSED (`paced`), each said once in its order
    unread = list(dict.fromkeys(getattr(read, "unread", None) or ()))
    if unread:
        out["incomplete"] = unread
    if log is not None:
        log(f"night {net}: {len(out['accounts'])} accounts {out['accounts']}; {len(out['persons'])} persons "
            f"{out['persons']}; entry context {out.get('entry_context')}" + (f"; incomplete, not read: {', '.join(unread)}" if unread else ""))
    return out


def failures(got: dict) -> list:
    """What the night could not do, said: its end reached with reads not made (`paced`: « incomplete » and those reads),
    an account that failed or whose insights pass raised, a person that failed. A pass that recorded itself partial (a
    read refused within the ceiling) is in the run's line only: its sessions wait, and the next night reads it again."""
    unread = got.get("incomplete") or ()
    out = [f"incomplete, not read: {', '.join(unread)}"[:400]] if unread else []
    out += [f"account {a[:10]}: {s.get('failed') or s.get('insights')}" for a, s in got["accounts"].items()
            if s.get("failed") or not str(s.get("insights")).startswith(("complete", "pass "))]
    out += [f"watchlist {a[:10]}: {s['watchlist_failed']}" for a, s in got["accounts"].items()
            if s.get("watchlist_failed")]
    out += [f"entry context {x}" for x in (got.get("entry_context") or {}).get("failed") or ()]
    return out + [f"person {p}: {s['failed']}" for p, s in got["persons"].items() if "failed" in s]


@contextlib.contextmanager
def only_one(root, net: str):
    """ONE NIGHT AT A TIME (adversarial review of b1193d08: two runs reading the register before either writes would
    write a session twice): an exclusive lock on `<root>/<network>/coach/.night.lock`, never waited for; yields
    whether this run holds it."""
    import fcntl
    path = Path(root) / net / "coach" / ".night.lock"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as f:
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            yield False
            return
        try:
            yield True
        finally:
            fcntl.flock(f, fcntl.LOCK_UN)
