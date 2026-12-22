"""THE WATCHLIST KEPT BY THE AGENT, ITS DAILY PASS (epic agent-watchlist, story 8.2, part A; technical design AD-4 to AD-6,
AD-12): the last step of the night (`coach.night`), after every account's history pass and every person's part.

It adds the liquid markets the account won on and removes its own that turned negative, went thin or untraded; never a
starred market, an open position or a live event. It decides by net dollars alone (AW-REQ-20), in one pure function
(`decide`), and writes once, through the list's one write function (`watchlist.change`).

THE AGENT IS OFF (`ON`): `kept_by_agent` answers no account, and the night only rehearses for the account spotting
follows: what the pass would do goes to `<account>/watchlist/rehearsal.json`, replaced each night, and nowhere else.

Its reads: the night's own history rows, the live events, the captures and the log, all files; and one positions read a
dex, before anything is written. A read the night refuses (`coach.night.Incomplete`) goes through: nothing changed."""
from __future__ import annotations

import json
from decimal import Decimal as D
from pathlib import Path
from statistics import median

from openinterests.app import watchlist as wl

HOUR, DAY = 3_600_000, 86_400_000
#: THE AGENT KEEPS A LIST: off until the Home shows its markets (part B); then the followed account's only (AW-REQ-55)
ON = False
#: AW-REQ-08, AW-REQ-21, AW-REQ-18, AW-REQ-17 and 19, AW-REQ-12
SLOTS, FLOOR, SAMPLE, TRADED_MS, HELD_MS = 4, D(5_000_000), 5, 90 * DAY, 30 * DAY
MEDIAN_DAYS = 7
#: NO CATCH-UP (AW-REQ-06): the night's timer starts a missed night late (`Persistent`), and a night can be run by hand;
#: one that starts at or after 02:00 UTC keeps no list that day
NIGHT_UNTIL_MS = 2 * HOUR
RESULTS, LIQUIDITY, UNTRADED = "results", "liquidity", "untraded"
REHEARSAL = ("watchlist", "rehearsal.json")


# -- whose list ----------------------------------------------------------------------------------------------------------

def followed(root, address) -> bool:
    """Is `address` the operator's account, the one spotting follows? Never « every account » (AW-REQ-55), whatever
    spotting's own switch says (`spotting.live.checked`)."""
    from openinterests.spotting import limits
    return bool(address) and str(address).lower() == limits.followed(root)


def kept_by_agent(root, address) -> bool:
    """THE AGENT'S SCOPE, THE ONE FUNCTION (AD-12): no account while the agent is off, the operator's once on."""
    return ON and followed(root, address)


# -- the decision, pure --------------------------------------------------------------------------------------------------

def results(rows) -> dict:
    """`{coin: {net, trades, last_ms, r, r_trades}}` over closed trades as the history record keeps them (AW-REQ-15)."""
    out: dict = {}
    for t in rows:
        g = out.setdefault(t["coin"], {"net": D(0), "trades": 0, "last_ms": 0, "r": D(0), "r_trades": 0})
        g["net"] += D(t["net"])
        g["trades"] += 1
        g["last_ms"] = max(g["last_ms"], int(t["closed_ms"]))
        if t.get("r") is not None:
            g["r"] += D(t["r"])
            g["r_trades"] += 1
    return out


def r_said(g: dict) -> dict:
    """R AND ITS SAMPLE, only while more than half of the trades have a stop known (AW-REQ-20): beside the dollars, never
    deciding."""
    return {"r": str(g["r"]), "r_trades": g["r_trades"]} if 2 * g["r_trades"] > g["trades"] else {}


def _reason(g: dict) -> dict:
    return {"net_usd": str(g["net"]), "trades": g["trades"], **r_said(g)}


def held(entries, now_ms: int) -> set:
    """The markets the user took out in the last 30 days, an add undone included (AW-REQ-12), from the log."""
    return {e.get("coin") for e in entries if e.get("by") == "user" and e.get("change") == "remove"
            and now_ms - e["t_ms"] < HELD_MS}


def decide(x: dict) -> dict:
    """THE PASS'S CHANGES, PURE: no clock, file or network. `x`: `kept` (the list, `watchlist.load`), `entries` (its log),
    `trades` (this night's complete record's; None: judge nothing by results, AW-REQ-14), `positions` and `live` (sets of
    markets; None, not read: remove nothing, AW-REQ-10, AW-REQ-11), `judged` (the markets spotting judged at its last
    close: any other, watched or not, may have an event, so it stays), `medians` (`{coin: 7-day median | None}`), `now_ms`.

    `{changes: [{coin, change, criterion, reason}], candidates: [...], skipped: [{criterion, coin?, why}]}`: removals
    first, then the free results slots by net dollars, highest first."""
    kept, now_ms, medians = x["kept"], x["now_ms"], x["medians"]
    agent = kept.get(wl.AGENT) or {}
    protected = [c for c in kept["coins"] if c not in agent]
    changes, candidates, skipped = [], [], []
    per = None if x["trades"] is None else results(x["trades"])
    if per is None:
        skipped.append({"criterion": RESULTS, "why": "this night's history is not complete"})
    unread = [w for w, got in (("open positions not read", x["positions"]), ("live events not known", x["live"]))
              if got is None]
    skipped += [{"criterion": "removals", "why": w} for w in unread]

    def leaves(coin) -> "tuple | None":
        """Why the agent's market is due to leave: `(criterion, reason)`, or None."""
        g = None if per is None else per.get(coin)
        if g and g["net"] < 0 and g["trades"] >= SAMPLE:
            return RESULTS, _reason(g)
        if medians.get(coin) is None:
            skipped.append({"criterion": LIQUIDITY, "coin": coin, "why": "fewer than 7 daily volumes kept"})
        elif medians[coin] < FLOOR:
            return LIQUIDITY, {"median_usd": str(medians[coin])}
        if per is not None and agent[coin]["criterion"] == RESULTS and (g is None or now_ms - g["last_ms"] >= TRADED_MS):
            return UNTRADED, {"last_closed_ms": g["last_ms"]} if g else {}
        return None

    for coin in [c for c in kept["coins"] if wl.may_remove(c, kept["coins"], protected)]:
        due = leaves(coin)
        if due is None or unread:
            continue
        why = "open position" if coin in x["positions"] else "live event" if coin in x["live"] else \
            None if coin in x["judged"] else "not judged by spotting at its last close"
        if why:
            skipped.append({"criterion": due[0], "coin": coin, "why": why})
        else:
            changes.append({"coin": coin, "change": "remove", "criterion": due[0], "reason": due[1]})
    gone = {c["coin"] for c in changes}
    free = min(SLOTS - sum(1 for c, p in agent.items() if p["criterion"] == RESULTS and c not in gone),
               wl.MAX - len(kept["coins"]) + len(gone))
    out_30_days = held(x["entries"], now_ms)
    for coin, g in sorted((per or {}).items(), key=lambda kv: (-kv[1]["net"], kv[0])):
        if g["net"] <= 0 or now_ms - g["last_ms"] >= TRADED_MS or coin in kept["coins"]:
            continue
        m = medians.get(coin)
        if coin in out_30_days:
            fate = "taken out by the user in the last 30 days"
        elif m is None:
            fate = "fewer than 7 daily volumes kept"
            skipped.append({"criterion": LIQUIDITY, "coin": coin, "why": fate})
        elif m < FLOOR:
            fate = "under the floor"
        elif free <= 0:
            fate = "no free slot"
        else:
            fate, free = "added", free - 1
            changes.append({"coin": coin, "change": "add", "criterion": RESULTS, "reason": _reason(g)})
        candidates.append({"coin": coin, **_reason(g), "median_usd": None if m is None else str(m), "fate": fate})
    return {"changes": changes, "candidates": candidates, "skipped": skipped}


# -- the inputs ----------------------------------------------------------------------------------------------------------

def medians(root, coins, now_ms: int) -> dict:
    """`{coin: the median of its seven daily volumes in dollars, or None with fewer}`: Hyperliquid's 24-hour notional
    volume as captured now and at the same hour of each of the six days before (AW-REQ-21)."""
    from openinterests.market import capture
    days = []
    for k in range(MEDIAN_DAYS):
        try:
            days.append(capture.ctx_at(root, now_ms - k * DAY))
        except Exception:                               # noqa: BLE001 — a day unread: its markets are not judged
            days.append({})
    volumes = {c: [D(d[c][capture.DAY_NOTIONAL]) for d in days if c in d] for c in coins}
    #: IN WHOLE DOLLARS, ROUNDED DOWN: never a median under the floor said at it
    return {c: median(got) // 1 if len(got) == MEDIAN_DAYS else None for c, got in volumes.items()}


def positions(read, address: str, coins) -> "set | None":
    """The markets the account holds a position on, one read a dex: the main one, `xyz` and any other of `coins`; None
    when one is not read (UNKNOWN is never FLAT). The night's refusal is no failure to read: it goes through."""
    from openinterests.spotting import counters
    out: set = set()
    try:
        for dex in sorted({*counters.DEXES, *(counters.dex_of(c) for c in coins)}):
            out |= set(counters._positions(read({"type": "clearinghouseState", "user": address, "dex": dex}))[0])
    except Exception:                                   # noqa: BLE001 — unread: nothing removed tonight
        return None
    return out


def wanted(root, now_ms: int) -> "int | None":
    """How many markets the funding fill was asked for in the last day (AW-REQ-51); None when not read."""
    from openinterests.market import kept_series as ks
    try:
        doc = json.loads((Path(root) / ks.WANTED).read_text())
        return sum(1 for t in doc.values() if isinstance(t, int) and now_ms - t < ks.WANTED_MS)
    except (OSError, ValueError, AttributeError):
        return None


# -- the pass ------------------------------------------------------------------------------------------------------------

def run(root, address: str, *, trades: "list | None", start_ms: int, now_ms: int, read, rehearse: bool) -> str:
    """ONE ACCOUNT'S PASS, within `account_files.account(address)`; what the night's line says of it. `trades`: the rows of
    the record this same night completed, else None. `start_ms`: the night's start; `now_ms`: now."""
    from openinterests.account.files import mine
    from openinterests.spotting import live
    kept, entries = wl.load_strict(root), wl.entries(root)
    if not rehearse:
        if any(e["change"] == "pass" and e["t_ms"] // DAY == now_ms // DAY for e in entries):
            return "a pass already ran today"
        if start_ms % DAY >= NIGHT_UNTIL_MS:
            return "no pass: the night was missed, nothing is caught up"
    agent = list(kept.get(wl.AGENT) or {})
    alive, judged = live.known(root, now_ms) or (None, set())
    got = decide({"kept": kept, "entries": entries, "trades": trades, "now_ms": now_ms,
                  "positions": positions(read, address, agent),
                  "live": alive, "judged": judged,
                  "medians": medians(root, {*agent, *(t["coin"] for t in trades or ())}, now_ms)})
    if rehearse:
        path = mine(root).joinpath(*REHEARSAL)
        path.parent.mkdir(parents=True, exist_ok=True)
        part = path.with_name(f".{path.name}.tmp")
        part.write_text(json.dumps({"at_ms": now_ms, "list": kept["coins"], **got, "wanted": wanted(root, now_ms)},
                                   indent=1) + "\n")
        part.replace(path)
        done = got["changes"]
    else:
        after = wl.change(root, got["changes"], by=wl.AGENT, base=None, at_ms=now_ms, read=kept, skipped=got["skipped"])
        #: AS WRITTEN: a market the user changed meanwhile was left to him
        done = [c for c in got["changes"] if (c["coin"] in (after.get(wl.AGENT) or {})) == (c["change"] == "add")]
    n = {k: sum(1 for c in done if c["change"] == k) for k in ("add", "remove")}
    why = "; ".join(f"{s['criterion']}{' ' + s['coin'] if s.get('coin') else ''}: {s['why']}" for s in got["skipped"])
    return (f"{'rehearsed, ' if rehearse else ''}{n['add']} added, {n['remove']} removed"
            + (f", skipped {why}" if why else ""))
