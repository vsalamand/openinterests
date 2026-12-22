"""THE WATCHLIST'S MONTH (epic agent-watchlist, story 8.2; AW-REQ-56 to AW-REQ-61, OKR-1): what the list was worth, one
file an account and a UTC month ended, `<account>/watchlist/report-<YYYY-MM>.json`, written by the night's watchlist step
from this night's complete history record, read by the day's digest.

A trade is in the month it closed, as in the value measure's month ends. Whether its market was on the list is read at
its opening, from the change log (`watchlist.at`); unknown, the trade is left out and counted, never « off the list ».
Every share and sum carries its sample; over nothing it is None, never 0. No request; spotting's own monthly report is
read for one figure, never written."""
from __future__ import annotations

import json
from decimal import Decimal as D
from pathlib import Path

from openinterests.app import watchlist as wl
from openinterests.app.watchlist_pass import DAY, SAMPLE, r_said, results
from openinterests.coach import week

STARRED = "starred"


def path(account_dir, month: str) -> Path:
    return Path(account_dir) / "watchlist" / f"report-{month}.json"


def _share(n: int, of: int) -> "dict | None":
    return {"n": n, "of": of, "pct": str((D(100) * n / of).quantize(D(1)))} if of else None


def known_since(entries, kept) -> "int | None":
    """The list's first known time: the first line in force, or the kept list's version without a log."""
    first = entries[0] if entries else None
    if first is None:
        return kept["v"]
    return first["since_ms"] if first.get("since_ms") is not None else first["t_ms"]


def origin(entries, coin: str, t_ms: int) -> str:
    """WHOSE MARKET IT WAS at `t_ms`, once on the list: the agent's by the criterion of its add, or starred."""
    who = STARRED
    for e in entries:
        if e.get("coin") == coin and e["change"] == "add" and e["t_ms"] <= t_ms:
            who = str(e.get("criterion")) if e.get("by") == wl.AGENT else STARRED
    return who


def on_the_list(trades, entries, kept) -> dict:
    """AW-REQ-57: the share of `trades` opened on a market then on the list, and how many are left out, the list
    unknown."""
    at = [(t["coin"], wl.at(entries, kept, int(t["opened_ms"]))) for t in trades]
    known = [coin in coins for coin, coins in at if coins is not None]
    return {"share": _share(sum(known), len(known)), "unknown": len(at) - len(known)}


def on_a_losing_record(trades, every) -> "dict | None":
    """AW-REQ-59: the share of `trades` opened on a market below zero over 5 trades or more, closed by then."""
    n = 0
    for t in trades:
        g = results(p for p in every if p["coin"] == t["coin"] and int(p["closed_ms"]) <= int(t["opened_ms"]))
        n += any(x["trades"] >= SAMPLE and x["net"] < 0 for x in g.values())
    return _share(n, len(trades))


def by_origin(trades, entries, kept) -> dict:
    """AW-REQ-60: net dollars and trades, R while more than half the stops are known, of the trades opened on the
    agent's markets, by the criterion of their add, and on starred ones."""
    groups: dict = {}
    for t in trades:
        if t["coin"] in (wl.at(entries, kept, int(t["opened_ms"])) or ()):
            groups.setdefault(origin(entries, t["coin"], int(t["opened_ms"])), []).append(dict(t, coin=""))
    return {k: {"net_usd": str(g["net"]), "trades": g["trades"], **r_said(g)}
            for k, rows in sorted(groups.items()) for g in results(rows).values()}


def mean_size(entries, kept, start: int, end: int) -> "str | None":
    """The list's mean size over [start, end), each size weighed by how long it held; its unknown part left out."""
    turns = {start, end, *(e[k] for e in entries for k in ("t_ms", "since_ms") if e.get(k) is not None),
             *([kept["v"]] if kept["v"] is not None else [])}
    turns = sorted(t for t in turns if start <= t <= end)
    held = [(b - a, len(got)) for a, b in zip(turns, turns[1:]) if (got := wl.at(entries, kept, a)) is not None]
    whole = sum(ms for ms, _n in held)
    return str((D(sum(ms * n for ms, n in held)) / whole).quantize(D("0.1"))) if whole else None


def figures(trades, entries, kept, start: int, end: int, alerts: "int | None") -> dict:
    """THE MONTH'S FIGURES, PURE. `alerts`: the alerts spotting's own report says sent in the month, None without one."""
    mine = [t for t in trades if start <= int(t["closed_ms"]) < end]
    lines = [e for e in entries if e.get("by") == wl.AGENT and start <= e["t_ms"] < end]
    undone = {e.get("undoes") for e in entries}
    count: dict = {"add": {}, "remove": {}}
    changed = [e for e in lines if e["change"] in count]
    for e in changed:
        count[e["change"]][e["criterion"]] = count[e["change"]].get(e["criterion"], 0) + 1
    passes = [e["t_ms"] for e in entries if e["change"] == "pass"]
    since, until = known_since(entries, kept), min([end, *passes])
    before = [t for t in trades if since is not None and since <= int(t["opened_ms"]) < until and int(t["closed_ms"]) < end]
    return {"added": count["add"], "removed": count["remove"],
            "undone": _share(sum(1 for e in changed if e["id"] in undone), len(changed)),
            "on_list": on_the_list(mine, entries, kept),
            "before_agent": on_the_list(before, entries, kept)["share"],
            "losing_record": on_a_losing_record(mine, trades),
            "by_origin": by_origin(mine, entries, kept),
            "alerts_a_day": None if alerts is None else str((D(alerts) * DAY / (end - start)).quantize(D("0.1"))),
            "mean_size": mean_size(entries, kept, start, end)}


def _alerts(account_dir, month: str) -> "int | None":
    """The month's alerts sent, from spotting's own monthly report (story 7.5); absent or unread, None."""
    try:
        n = json.loads((Path(account_dir) / "spotting" / f"report-{month}.json").read_text())["alerts"]["sent"]
    except (OSError, ValueError, KeyError, TypeError):
        return None
    return n if isinstance(n, int) else None


# -- its words, for the day's digest -------------------------------------------------------------------------------------

def _pct(s: "dict | None") -> str:
    return f"{s['n']} of {s['of']} ({s['pct']} %)" if s else "none"


def _counts(by: dict) -> str:
    return f"{sum(by.values())}" + (f" ({', '.join(f'{k} {n}' for k, n in sorted(by.items()))})" if by else "")


def words(address: str, start: int, x: dict) -> list:
    """The month's lines, each figure with its sample."""
    unknown = x["on_list"]["unknown"]
    out = [f"  {week.short(address)} watchlist, {week._utc(start).strftime('%B')}: agent's adds {_counts(x['added'])}, "
           f"removals {_counts(x['removed'])}, undone {_pct(x['undone'])}",
           f"    Trades opened on the list: {_pct(x['on_list']['share'])}"
           + (f", {unknown} left out, the list then unknown" if unknown else "")
           + f"; before the agent: {_pct(x['before_agent'])}",
           f"    Trades opened on a market already losing over {SAMPLE} trades or more: {_pct(x['losing_record'])}"]
    out += [f"    {'Starred markets' if k == STARRED else f'Markets added by {k}'}: {week.money(g['net_usd'])}, "
            f"{week.count(g['trades'], 'trade')}"
            + (f", {week.r_text(g['r'])} over {g['r_trades']} with a stop known" if "r" in g else "")
            for k, g in x["by_origin"].items()]
    if x["mean_size"] is not None:
        out.append(f"    Markets on the list: {x['mean_size']} on average"
                   + (f", {x['alerts_a_day']} alerts a day" if x["alerts_a_day"] is not None else ""))
    return out


def write(root, address: str, trades: list, *, now_ms: int) -> "str | None":
    """THE MONTH BEFORE'S REPORT, written again each night from a complete record (`trades`), within
    `account_files.account(address)`: its month, or None when the list was not known yet by the month's end."""
    from openinterests.account.files import mine
    month, start, end = week.month_before(now_ms)
    entries, kept = wl.entries(root), wl.load_strict(root)
    since = known_since(entries, kept)
    if since is None or since >= end:
        return None
    x = figures(trades, entries, kept, start, end, _alerts(mine(root), month))
    out = path(mine(root), month)
    out.parent.mkdir(parents=True, exist_ok=True)
    part = out.with_name(f".{out.name}.tmp")
    part.write_text(json.dumps({"name": f"watchlist-{address}-{month}", "month": month, "at_ms": now_ms, **x,
                                "lines": words(address, start, x)}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    part.replace(out)
    return month
