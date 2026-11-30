"""A SIGNED ACCOUNT'S JOURNAL, RECONCILED READ-ONLY — trading plan, lot L8; beta Mainnet mandate rev. 3 §4.3, §6.7.

The only work of the server while the user is away: it READS, it never acts. Each entry our relay placed is journaled
in the same write as its record (`state.State.put`); here, for each account with a trade not yet reconciled, the
account's own fills and funding at Hyperliquid — `account_history.account_fills` and `.funding`, the files Portfolio
reads, kept once each by trade id and read on from where they stopped: the account's durable cursor — give each trade
its fills, from its entry's (its order's cloid; a record without one, the first fill from flat on its side after its
press) until the position is flat again. Its net is `testnet.net_result`'s; while an event is missing — its funding not
read past its exit, when an hour of funding lies within its holding (`no_funding_hour`) — it is « to reconcile », never a
figure. Run at each visit (`reconcile`, the session's Portfolio
and Journal, lot P2 — rendered by the decisions service, `/api/account/pages`) and every hour in that same process
(`hourly`), page closed. It writes its own `journal.json` and the history files `account_history` keeps — one account's,
under its own folder, whatever account the thread names —; of the relay's `trading.json` it writes one thing only: the
record of a trade its fills proved flat, retired (`State.retire`, lot L4; Fable's plan of 2026-11-20, B-1). HIP-3 markets (`dex:COIN`, lot H3) reconciled as any: their fills and their
funding are in the account's own reads, named by their dex (`userFunding`, read on Mainnet 2026-11-19: `xyz:XYZ100`
rows beside `BTC`'s); the relay enters none whose collateral is not USDC (`relay.NOT_USDC`)."""
from __future__ import annotations

import json
import logging
import os
import re
import threading
import time
from decimal import Decimal as D

from openinterests.account import files as account_files, history as AH, usage
from openinterests.execution import testnet

from . import state

FILE = "journal.json"
#: WHAT IT ASKS HYPERLIQUID, ALL OF IT: `info` reads
READS = ("userFills", "userFillsByTime", "userFunding")
UNFILLED, NOT_FILLED, OPEN, TO_RECONCILE, RECONCILED = "unfilled", "not_filled", "open", "to_reconcile", "reconciled"
FINAL = (NOT_FILLED, RECONCILED)
#: AN EXIT'S FUNDING SAID ONLY ONCE READ THIS LONG AFTER IT (`account_history.funding` reads it once a minute)
SETTLE_MS = 300_000
#: FUNDING IS PAID ON THE HOUR (`no_funding_hour`); a minute's margin on each side of a holding
HOUR_MS, FUNDING_MARGIN_MS = 3_600_000, 60_000
#: A FILL STAMPED BY HYPERLIQUID A LITTLE BEFORE OUR CLOCK'S PRESS
SKEW_MS = 5_000
EVERY_S = 3_600
_ADDRESS = re.compile(r"0x[0-9a-f]{40}")
_GUARD, _LOCKS = threading.Lock(), {}
_log = logging.getLogger(__name__)


def _path(root, account: str, net: str):
    return account_files.account_root(root, account, net) / FILE


def trades(root, account: str, net: str) -> dict:
    """The account's journal, `coin@at` → its trade — what Portfolio and the Journal of its session render (lot P2)."""
    try:
        return json.loads(_path(root, account, net).read_text()).get("trades") or {}
    except FileNotFoundError:
        return {}


def _save(root, account: str, net: str, got: dict) -> None:
    p = _path(root, account, net)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(FILE + ".tmp")
    tmp.write_text(json.dumps({"trades": got}, sort_keys=True))
    os.replace(tmp, p)


def _segment(t: dict, rows: list, taken: set) -> tuple:
    """`(its fills, flat again)`: from its entry's, each next fill the one that starts where the last left the position
    (Codex adversarial review of ca5a0f84: never an order of fills in one millisecond), until flat — or turned. A fill
    missing breaks the chain: open, never flat. Two fills that could come next in one millisecond (`ambiguous`), or a fill
    that turns the position (`turned`): its end said, never its figures (Codex adversarial re-pass of ee9d5f6a)."""
    side, cloid = ("B" if t["long"] else "A"), t.get("cloid") or (t.get("cloids") or {}).get("entry")
    mine = [x for x in rows if x["coin"] == t["coin"] and x["tid"] not in taken]
    x = next((x for x in mine if int(x["time"]) >= int(t["at"]) - SKEW_MS and D(str(x["startPosition"])) == 0
              and x["side"] == side and (not cloid or x.get("cloid") == cloid)), None)
    out, pos = [], D(0)
    while x is not None:
        out.append(x)
        pos += D(str(x["sz"])) if x["side"] == "B" else -D(str(x["sz"]))
        if pos == 0 or (pos > 0) != t["long"]:
            return out, True if pos == 0 else "turned"
        nxt = [y for y in mine if y not in out and int(y["time"]) >= int(x["time"]) and D(str(y["startPosition"])) == pos]
        nxt = [y for y in nxt if int(y["time"]) == min(int(z["time"]) for z in nxt)]
        if len(nxt) > 1:
            return out, "ambiguous"
        x = nxt[0] if nxt else None
    return out, False


def no_funding_hour(entry_ms: int, exit_ms: int) -> bool:
    """NO FUNDING PAID WITHIN THE HOLDING (scene S-A rehearsal, 2026-11-19: an AVAX trade of 08:36 → 08:44 UTC left « to
    reconcile », its R « — »): Hyperliquid pays funding on the hour — its `userFunding` rows stamped there, tens of ms
    after it (read on Mainnet 2026-11-19) —; a position opened and flat again between two hours, `FUNDING_MARGIN_MS` kept
    on each side, paid none: its funding known, zero, at once — never waiting for a read past its exit."""
    return (int(entry_ms) - FUNDING_MARGIN_MS) // HOUR_MS == (int(exit_ms) + FUNDING_MARGIN_MS) // HOUR_MS


def _judge(t: dict, xs: list, flat: bool, *, live: bool, fresh: bool, funding, complete_ms, now_ms: int) -> dict:
    if not xs:
        #: « NOT FILLED » ONLY ON FILLS READ AFTER ITS RECORD LEFT, REACHING BACK TO ITS PRESS (Codex adversarial review
        #: of ca5a0f84: a history Hyperliquid no longer serves is unknown): an unread is never « nothing happened »
        gone = fresh and not live and not (complete_ms and complete_ms > int(t["at"]) - SKEW_MS)
        return {"status": NOT_FILLED if gone else UNFILLED}
    out = {"tids": sorted(x["tid"] for x in xs), "entry_ms": min(int(x["time"]) for x in xs)}
    if not flat:
        return dict(out, status=OPEN)
    exit_ms = max(int(x["time"]) for x in xs)
    if flat is not True:
        return dict(out, exit_ms=exit_ms, status=TO_RECONCILE, missing=flat)
    quiet = no_funding_hour(min(int(x["time"]) for x in xs), exit_ms)
    missing = ("history" if complete_ms and complete_ms > int(t["at"])
               else "funding" if not quiet and (funding is None or exit_ms > now_ms - SETTLE_MS) else None)
    res = testnet.net_result(xs, None if missing else funding or [], coin=t["coin"], stop=t["stop"], short=not t["long"])
    out.update({k: str(v) for k, v in res.items() if v is not None}, exit_ms=exit_ms)
    return dict(out, status=TO_RECONCILE, missing=missing) if missing else dict(out, status=RECONCILED)


def reconcile(root, account: str, net: str, *, now_ms: int, read=None) -> dict:
    """The account's journal, its entries taken and its trades not yet reconciled read again — nothing read when none
    is left. A read that fails leaves each trade as it was."""
    account = str(account).lower()
    with _GUARD:
        lock = _LOCKS.setdefault(account, threading.Lock())
    with lock, account_files.account(account):
        entries, live = state.State(root, account, net).journaled()      # the relay's file, read (`_retire` aside)
        got = trades(root, account, net)
        for k, rec in entries.items():
            if got.setdefault(k, {"status": UNFILLED})["status"] not in FINAL:
                got[k].update(rec)
        _save(root, account, net, got)
        #: AT EACH PASS, BEFORE ANYTHING IS READ: a record the relay wrote again after its retirement (`relay._put` reads,
        #: then writes) is retired again — its trade already final is never judged again
        _retire(root, account, net, got, live)
        active = {k: t for k, t in got.items() if t["status"] not in FINAL}
        if not active:
            return got
        fills = AH.account_fills(root, net, account, now_ms=now_ms, read=read)
        if fills is None:
            return got
        fresh = AH._load(AH.folder(root, net) / AH.FILLS_FILE, {}).get("read_at_ms") == now_ms
        rows = sorted({x["tid"]: x for x in fills["rows"]}.values(), key=lambda x: int(x["time"]))
        taken = {tid for t in got.values() if t["status"] in FINAL for tid in t.get("tids", ())}
        found = {}
        for k, t in sorted(active.items(), key=lambda kt: int(kt[1]["at"])):
            found[k] = _segment(t, rows, taken)
            taken |= {x["tid"] for x in found[k][0]}
        #: EACH TRADE'S EXECUTIONS BEFORE THIS PASS: those it adds go to the usage events once saved (lot A0)
        before = {k: tuple(got[k].get("tids") or ()) for k in found}
        flat = any(f for _xs, f in found.values())
        fund = AH.funding(root, net, account, now_ms=now_ms, read=read) if flat else None
        for k, (xs, f) in found.items():
            got[k] = {key: v for key, v in got[k].items() if key not in ("missing",)}
            got[k].update(_judge(got[k], xs, f, live=k in live, fresh=fresh, funding=fund,
                                 complete_ms=fills.get("complete_from_ms"), now_ms=now_ms))
            #: THE PROOF BOUND TO THE ENTRY IT PROVED (Codex adversarial review of f8d53f17): its cloid, never the row's —
            #: another entry at the same instant merges its own cloid into the row, never this proof
            if _flat_proved(got[k], xs, f):
                got[k]["proved_cloid"] = got[k]["cloid"]
        #: ITS NEW EXECUTIONS, IN THE USAGE EVENTS (lot A0), BEFORE THE SAVE (adversarial review of lot A0: saved first, an
        #: event lost was never written again; queued first, a save that fails reads them again next pass — the same ids,
        #: counted once): one per trade id, queued, never waited for, never the journal's failure
        usage.journal(account, before, got, {x["tid"]: x for x in rows})
        _save(root, account, net, got)
        _retire(root, account, net, got, live)
        return got


def _flat_proved(t: dict, xs: list, flat) -> bool:
    """THE TRADE PROVED FLAT BY ITS OWN FILLS (lot L4, B-1): its chain flat again — never « turned », « ambiguous » nor
    open —, its entry's fill carrying its record's cloid (a record without one, matched by time and side, never); NEVER
    A LIMIT (Codex adversarial review of 44b8334c: its record keeps the size on the book after « Modify order », not what
    was ordered — its rest may still rest; fills never prove it left): left to the relay's fresh read (B-2)."""
    cloid = t.get("cloid")
    return bool(flat is True and cloid and xs and xs[0].get("cloid") == cloid and not t.get("gtc"))


def _retire(root, account: str, net: str, got: dict, live: set) -> None:
    """Each record still kept whose trade its fills proved flat, retired — that very one (`State.retire`)."""
    st = None
    for k in sorted(live):
        t = got.get(k) or {}
        if t.get("proved_cloid") and t.get("coin") is not None and t.get("at") is not None:
            st = st or state.State(root, account, net)
            if st.retire(t["coin"], at=t["at"], cloid=t["proved_cloid"]):
                _log.info("journal %s: %s retired, its trade proved flat", account[:10], k)


def run(root, net: str, *, now_ms: int, read=None) -> dict:
    """ONE PASS: each account of the network, its own journal — one account's failure never stops another's."""
    out = {}
    for folder in account_files.accounts_with_data(root, net):
        if not _ADDRESS.fullmatch(folder.name) or not (folder / state.FILE).is_file():
            continue
        try:
            out[folder.name] = {k: t["status"] for k, t in reconcile(root, folder.name, net, now_ms=now_ms,
                                                                       read=read).items()}
        except Exception as exc:                        # noqa: BLE001 — said, and read again next hour
            _log.warning("journal %s: %s: %s", folder.name, type(exc).__name__, exc)
    return out


def hourly(root, net: str, *, every_s: float = EVERY_S, stop: "threading.Event | None" = None, clock=time.time,
           read=None) -> threading.Thread:
    """THE PASS AT ONCE, THEN EVERY HOUR, in a thread of the decisions service — no unit of its own."""
    stop = stop or threading.Event()

    def loop():
        while True:
            try:
                run(root, net, now_ms=int(clock() * 1000), read=read)
            except Exception as exc:                    # noqa: BLE001 — the accounts unlisted: next hour
                _log.warning("journal: %s: %s", type(exc).__name__, exc)
            if stop.wait(every_s):
                return
    thread = threading.Thread(target=loop, name="journal", daemon=True)
    thread.start()
    return thread
