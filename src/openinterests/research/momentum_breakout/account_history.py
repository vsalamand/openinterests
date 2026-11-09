"""THE ACCOUNT'S HISTORY AS HYPERLIQUID KEEPS IT (Portfolio mandate, lot B: §1.2, §1.4, §1.12).

Four reads of the network's public `info`, each kept apart per network under `<root>/<net>/` — never at the root:
- `portfolio`: the account value and the P&L of each rolling period (`day`, `week`, `month`, `allTime`), read at most
  once a minute (`web-portfolio.json`). A read that fails keeps the last answer and its instant — the caller shows it
  with « Last read HH:MM » —; never read: None, never zero.
- `ledger`: the deposits, withdrawals and transfers (`userNonFundingLedgerUpdates`), read on from the last row kept.
- `account_fills`: EVERY fill of the account, the app's and the others (`userFills`, which stops at 2 000 rows: past
  that, `userFillsByTime` page by page, forward), kept once each by trade id.
- `funding`: the funding paid or received, `trades.funding`'s pages kept in the network's folder.
The last three are read at most once a minute too; a read that fails is None — « Not available » —, never an empty
list taken for « nothing happened ».
"""
from __future__ import annotations

import json
import os
from pathlib import Path

from . import candles as cd, network, trades

PORTFOLIO_FILE = "web-portfolio.json"
LEDGER_FILE = "web-ledger.json"
FILLS_FILE = "web-account-fills.json"
#: AT MOST ONE READ A MINUTE (§1.12), a failed one included
EVERY_MS = 60_000
#: HYPERLIQUID'S CAP ON `userFills` AND ON A PAGE OF `userFillsByTime`
FILLS_CAP = 2000
PERIODS = ("day", "week", "month", "allTime")


def folder(root, net: str) -> Path:
    """The network's own folder (`trader.paths`): its history is never mixed with the other network's."""
    return Path(root) / net


def _load(path: Path, empty: dict) -> dict:
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return empty


def _keep(path: Path, kept: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.tmp")
    try:
        tmp.write_text(json.dumps(kept, separators=(",", ":")))
        os.replace(tmp, path)
    except OSError:
        pass                                            # unkept: read again next minute


def _asker(net: str, read=None, pacer=None):
    """`body → json` on the network's `info` (`network.reader`), each request counted in the shared minute when a
    pacer is given — counted, never waited for: a page does not wait on the scans."""
    read = read or network.reader(net)

    def ask(body):
        if pacer is not None:
            (pacer.count if hasattr(pacer, "count") else pacer.spend)(cd.BASE_WEIGHT)
        return read(body)
    return ask


def portfolio(root, net: str, address, *, now_ms: int, read=None, pacer=None) -> "dict | None":
    """`{"periods": {name: {accountValueHistory, pnlHistory, vlm}}, "at_ms": instant of the read, "fresh": bool}` —
    `fresh` False when the last read failed and the answer is the one before. None if nothing was ever read."""
    path = folder(root, net) / PORTFOLIO_FILE
    kept = _load(path, {"answer": None, "at_ms": None, "tried_ms": -EVERY_MS})
    if address and now_ms - kept["tried_ms"] >= EVERY_MS:
        kept["tried_ms"] = now_ms
        try:
            got = _asker(net, read, pacer)({"type": "portfolio", "user": address})
            periods = dict(got)
            if not all(isinstance(periods.get(p), dict) and periods[p].get("pnlHistory") is not None
                       for p in PERIODS):
                raise ValueError("portfolio: a period is missing")
            kept["answer"], kept["at_ms"] = got, now_ms
        except Exception:                               # noqa: BLE001 — the last answer stays, with its instant
            pass
        _keep(path, kept)
    if kept["answer"] is None:
        return None
    return {"periods": dict(kept["answer"]), "at_ms": kept["at_ms"], "fresh": kept["at_ms"] == kept["tried_ms"]}


def _forward(ask, body, start, seen: set, key, cap=None) -> list:
    """The rows from `start` on, oldest first, page by page: each page asked from the last instant it holds — that
    instant again, so that rows of the same millisecond split by a page are not lost, the rows already kept dropped
    by `key` —, until a page brings nothing new or is shorter than `cap`."""
    out = []
    while True:
        page = ask({**body, "startTime": int(start)})
        new = [x for x in page if key(x) not in seen]
        seen.update(key(x) for x in new)
        out += new
        if not new or (cap is not None and len(page) < cap):
            return out
        last = max(int(x["time"]) for x in page)
        start = last if last > start else start + 1


def _rows(path: Path, now_ms: int, fetch) -> "list | None":
    """The rows kept at `path`, read on by `fetch(kept rows) → new rows` at most once a minute."""
    kept = _load(path, {"rows": [], "read_at_ms": -EVERY_MS})
    if now_ms - kept["read_at_ms"] < EVERY_MS:
        return kept["rows"]
    try:
        rows = sorted(kept["rows"] + fetch(kept["rows"]), key=lambda x: int(x["time"]))
    except Exception:                                   # noqa: BLE001 — unread: None, never « nothing happened »
        return None
    _keep(path, {"rows": rows, "read_at_ms": now_ms})
    return rows


def _ledger_key(x) -> str:
    return json.dumps(x, sort_keys=True)


def ledger(root, net: str, address, *, now_ms: int, read=None, pacer=None) -> "list | None":
    """The account's non-funding ledger (`userNonFundingLedgerUpdates`), oldest first."""
    if not address:
        return None
    ask = _asker(net, read, pacer)

    def fetch(kept):
        start = max((int(x["time"]) for x in kept), default=0)
        return _forward(ask, {"type": "userNonFundingLedgerUpdates", "user": address}, start,
                        {_ledger_key(x) for x in kept}, _ledger_key)
    return _rows(folder(root, net) / LEDGER_FILE, now_ms, fetch)


def account_fills(root, net: str, address, *, now_ms: int, read=None, pacer=None) -> "list | None":
    """Every fill of the account, oldest first, once each (`tid`)."""
    if not address:
        return None
    ask = _asker(net, read, pacer)

    def fetch(kept):
        seen = {x["tid"] for x in kept}
        if not kept:
            got = ask({"type": "userFills", "user": address})
            if len(got) < FILLS_CAP:
                return got
            start = 0                                   # capped: the whole history, from the first fill on
        else:
            start = max(int(x["time"]) for x in kept)
        return _forward(ask, {"type": "userFillsByTime", "user": address}, start, seen, lambda x: x["tid"],
                        FILLS_CAP)
    return _rows(folder(root, net) / FILLS_FILE, now_ms, fetch)


def funding(root, net: str, address, *, now_ms: int, read=None, pacer=None) -> "list | None":
    """The funding rows of the account (`userFunding`): `trades.funding`'s pages, kept in the network's folder, read
    on when the last read is a minute old."""
    ask = _asker(net, read, pacer)
    base = folder(root, net)
    base.mkdir(parents=True, exist_ok=True)
    return trades.funding(base, address, until_ms=max(now_ms - EVERY_MS + 1, 0), now_ms=now_ms,
                          read=lambda a, start: ask({"type": "userFunding", "user": a, "startTime": int(start)}))
