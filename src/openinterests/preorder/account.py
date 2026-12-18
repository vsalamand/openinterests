"""THE ACCOUNT'S INPUTS TO A REVIEW (epic-pre-order-review, technical design 2.0.0, AD-66; contract `account_inputs`):
what the account's own facts (Y1, UR-1, UR-3, UR-4) read, from the account's kept files and what its page last gave of
its reads, never a read of Hyperliquid at the request.

- The day's counts are the ledger's two named functions, the ones Risk's card and the circuit breaker read
  (`history_figures.entries_today`, `trades_opened_today`; coach spine AD-53).
- The day's net on the market is `history_figures.netted`'s: each trade's net after fees and funding, the one net the
  Journal and the history show (PO-REQ-20).
- The record (the history's store) gives UR-1's and UR-3's proofs; the Profile's limits, UR-4's.
- FRESHNESS (AD-66): fills last read before 00:00 UTC, or before the last entry the app journaled, are « not read »
  for the day's counts until a newer read lands; UNKNOWN is never FLAT.

`assemble` is pure; `inputs` reads the files and hands them to it."""
from __future__ import annotations

import json
from decimal import Decimal as D
from pathlib import Path

from openinterests.app import history_figures as hf

DAY_MS = hf.DAY_MS
READ, NOT_READ = "read", "not_read"
FILLS, HISTORY, POSITIONS = "Fills", "History", "Positions"


def _state(ok: bool) -> dict:
    return {"state": READ if ok else NOT_READ}


def position_of(positions, coin: str) -> "dict | None":
    """The account's position on `coin` from Hyperliquid's `assetPositions` (`{position: {coin, szi, entryPx,
    unrealizedPnl}}`): `{side, size, entry, unrealized}`, or None when flat there."""
    for p in positions or ():
        x = p.get("position", p)
        if x.get("coin") != coin:
            continue
        szi = D(str(x.get("szi") or 0))
        if szi == 0:
            return None
        return {"side": "long" if szi > 0 else "short", "size": abs(szi),
                "entry": None if x.get("entryPx") is None else D(str(x["entryPx"])),
                "unrealized": None if x.get("unrealizedPnl") is None else D(str(x["unrealizedPnl"]))}
    return None


def closed_today_net(fills, funding, coin: str, now_ms: int) -> "D | None":
    """THE NET OF TODAY'S TRADES ON `coin` closed since 00:00 UTC, after fees and funding (`history_figures.netted`);
    None while the funding is not read — never a net without its funding."""
    trades = hf.netted(fills or [], funding)
    if trades is None:
        return None
    start = int(now_ms) // DAY_MS * DAY_MS
    return sum((D(str(t["net"])) for t in trades if t["coin"] == coin and int(t["closed_ms"]) >= start), D(0))


def assemble(coin: str, now_ms: int, *, fills, funding, positions, record, limits,
             fills_read_ms: "int | None" = None, journaled_ms: "int | None" = None) -> dict:
    """THE INPUTS (contract `account_inputs`). `fills`: every kept fill (and those the page gave), or None not read;
    `funding`: the account's `userFunding` rows, or None; `positions`: `assetPositions` the page gave, or None not given;
    `record`: the history's record (`insights.record`), or None; `limits`: the Profile's limits in force
    (`spotting.limits.effective`); `fills_read_ms`: when the fills were last read; `journaled_ms`: the last entry the app
    journaled on the account."""
    day = int(now_ms) // DAY_MS * DAY_MS
    fresh = fills is not None and fills_read_ms is not None and int(fills_read_ms) >= max(day, int(journaled_ms or 0))
    return {
        "fills_today": [x for x in fills or () if int(x["time"]) >= day],
        "entries_today": hf.entries_today(fills, coin, now_ms) if fresh else None,
        "trades_opened_today": hf.trades_opened_today(fills, now_ms) if fresh else None,
        "closed_today_net": closed_today_net(fills, funding, coin, now_ms) if fresh else None,
        "position": position_of(positions, coin),
        "record": record,
        "limits": dict(limits or {}),
        "inputs": {FILLS: _state(fresh), HISTORY: _state(record is not None), POSITIONS: _state(positions is not None)},
    }


# -- from the account's files and its page's reads ---------------------------------------------------------------------

def _given(given: "dict | None", kind: str) -> list:
    """The answers of `kind` the page gave (`Trading.given`: `{request JSON: answer}`)."""
    out = []
    for key, answer in (given or {}).items():
        try:
            body = json.loads(key)
        except (TypeError, ValueError):
            continue
        if isinstance(body, dict) and body.get("type") == kind:
            out.append(answer)
    return out


def _kept_fills(root, net: str) -> "tuple[list | None, int | None]":
    from openinterests.account import history
    try:
        doc = json.loads((history.folder(root, net) / history.FILLS_FILE).read_text())
    except (OSError, ValueError):
        return None, None
    return (doc.get("rows"), doc.get("read_at_ms")) if "rows" in doc else (None, None)


def inputs(root, net: str, account, coin: str, given: "dict | None", now_ms: int, *,
           journaled_ms: "int | None" = None) -> dict:
    """THE INPUTS FROM THE FILES (AD-66): the kept fills with those the page gave (once each by `tid`), the kept funding,
    the positions the page gave (`clearinghouseState`), the history's record and the Profile's limits of `account`, the
    person's account folder the caller resolved (`files.mine`: never resolved here, the package reaches no account's
    keys module). Reads files only."""
    from openinterests.account import history, insights
    from openinterests.app import trades
    from openinterests.spotting import limits as lm
    rows, read_ms = _kept_fills(root, net)
    newer = [x for answer in _given(given, "userFillsByTime") if isinstance(answer, list) for x in answer]
    if newer:
        merged = {x.get("tid"): x for x in (rows or []) + newer}
        rows = sorted(merged.values(), key=lambda x: int(x["time"]))
        read_ms = max(int(read_ms or 0), int(now_ms))
    kept = trades.kept_funding(history.folder(root, net) / "portfolio")
    states = [a for a in _given(given, "clearinghouseState") if isinstance(a, dict)]
    positions = None if not states else [p for a in states for p in a.get("assetPositions") or ()]
    in_force, _capital, _hist = lm.of_account(account, now_ms)
    return assemble(coin, now_ms, fills=rows, funding=None if kept is None else kept[0], positions=positions,
                    record=insights.record(root, net), limits=in_force, fills_read_ms=read_ms,
                    journaled_ms=journaled_ms)
