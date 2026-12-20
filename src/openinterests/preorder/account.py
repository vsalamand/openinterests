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


def closed_today_net(fills, funding, coin: str, now_ms: int, funding_read_ms: "int | None" = None) -> "D | None":
    """THE NET OF TODAY'S TRADES ON `coin` closed since 00:00 UTC, after fees and funding (`history_figures.netted`);
    None while the funding is not read, or when one of them closed after the funding's last read (its last hours not
    in it: `asset_page`'s guard) — never a net without its funding."""
    trades = hf.netted(fills or [], funding)
    if trades is None:
        return None
    start = int(now_ms) // DAY_MS * DAY_MS
    today = [t for t in trades if t["coin"] == coin and int(t["closed_ms"]) >= start]
    if funding_read_ms is not None and any(int(t["closed_ms"]) > int(funding_read_ms) for t in today):
        return None
    return sum((D(str(t["net"])) for t in today), D(0))


def assemble(coin: str, now_ms: int, *, fills, funding, positions, record, limits,
             fills_read_ms: "int | None" = None, journaled_ms: "int | None" = None,
             funding_read_ms: "int | None" = None, names: "dict | None" = None,
             style: "str | None" = None) -> dict:
    """THE INPUTS (contract `account_inputs`). `fills`: every kept fill (and those the page gave), or None not read;
    `funding`: the account's `userFunding` rows, or None; `positions`: `assetPositions` the page gave, or None not given;
    `record`: the history's record (`insights.record`), or None; `limits`: the Profile's limits in force
    (`spotting.limits.effective`); `fills_read_ms`: when the fills were last read; `journaled_ms`: the last entry the app
    journaled on the account; `style`: the Profile's style (`account.profile.style_of`, S5), None while not set."""
    day = int(now_ms) // DAY_MS * DAY_MS
    fresh = fills is not None and fills_read_ms is not None and int(fills_read_ms) >= max(day, int(journaled_ms or 0))
    return {
        "fills_today": [x for x in fills or () if int(x["time"]) >= day],
        "entries_today": hf.entries_today(fills, coin, now_ms) if fresh else None,
        "trades_opened_today": hf.trades_opened_today(fills, now_ms) if fresh else None,
        "closed_today_net": closed_today_net(fills, funding, coin, now_ms, funding_read_ms) if fresh else None,
        "position": position_of(positions, coin),
        "record": record,
        #: THE ORDER'S INSTANT AND HIS NAMES OF THE PROFILES (PROFILE, AD-80: the entry hour, the weekend, his title)
        "now_ms": int(now_ms),
        "names": dict(names or {}),
        "limits": dict(limits or {}),
        #: THE PROFILE'S STYLE (S5, PO-REQ-82): the horizon's when the plan has no target to judge by, and G1's
        "style": style,
        "inputs": {FILLS: _state(fresh), HISTORY: _state(record is not None), POSITIONS: _state(positions is not None)},
    }


# -- from the account's files and its page's reads ---------------------------------------------------------------------

def _given(given: "dict | None", kind: str) -> list:
    """The `(request, answer)` pairs of `kind` the page gave (`Trading.given`: `{request JSON: answer}`)."""
    out = []
    for key, answer in (given or {}).items():
        try:
            body = json.loads(key)
        except (TypeError, ValueError):
            continue
        if isinstance(body, dict) and body.get("type") == kind:
            out.append((body, answer))
    return out


def dex_of(coin: str) -> str:
    """The perp dex a market trades on, as a `clearinghouseState` request names it: « xyz » for « xyz:META », « » for
    the first dex."""
    return coin.split(":", 1)[0] if ":" in coin else ""


def merged_fills(rows, read_ms, given, now_ms: int) -> "tuple[list | None, int | None]":
    """THE KEPT FILLS WITH THOSE THE PAGE GAVE, once each by `tid`. A given read makes the fills read « now » only when it
    covers the gap since the kept read (its `startTime` at or before that read, or before 00:00 UTC when nothing is
    kept): the page asks from a position's opening (`web_decide`) or an order's send (`relay`), and fills older than
    that but newer than the kept read would be missing, read as none (adversarial review of 17e304b8)."""
    from openinterests.account.history import FILLS_CAP
    day = int(now_ms) // DAY_MS * DAY_MS
    covers = int(read_ms) if read_ms is not None else day
    newer, fresh = [], False
    for body, answer in _given(given, "userFillsByTime"):
        if not isinstance(answer, list):
            continue
        newer += answer
        #: A FULL PAGE (Hyperliquid's cap) STOPS BEFORE NOW: it covers nothing up to the request (adversarial review of
        #: 4a2a0991; the relay's own guard)
        if int(body.get("startTime") or 0) <= covers and body.get("endTime") is None and len(answer) < FILLS_CAP:
            fresh = True
    if not newer:
        return rows, read_ms
    merged = {x.get("tid"): x for x in (rows or []) + newer}
    rows = sorted(merged.values(), key=lambda x: int(x["time"]))
    return rows, (max(int(read_ms or 0), int(now_ms)) if fresh else read_ms)


def positions_given(given, coin: str) -> "list | None":
    """The positions of the market's dex the page gave (`clearinghouseState` of that `dex`); None when that dex's was
    not given: another dex's answer says nothing of this market (adversarial review of 17e304b8)."""
    dex = dex_of(coin)
    #: AN ANSWER WITHOUT ITS POSITIONS IS NOT SEEN (`relay`'s rule), never flat
    states = [a for body, a in _given(given, "clearinghouseState")
              if isinstance(a, dict) and isinstance(a.get("assetPositions"), list) and (body.get("dex") or "") == dex]
    return None if not states else [p for a in states for p in a["assetPositions"]]


def _kept_fills(folder) -> "tuple[list | None, int | None]":
    from openinterests.account import history
    try:
        doc = json.loads((Path(folder) / history.FILLS_FILE).read_text())
    except (OSError, ValueError):
        return None, None
    return (doc.get("rows"), doc.get("read_at_ms")) if "rows" in doc else (None, None)


def inputs(root, net: str, coin: str, given: "dict | None", now_ms: int, *,
           journaled_ms: "int | None" = None) -> dict:
    """THE INPUTS FROM THE FILES (AD-66): the kept fills with those the page gave, the kept funding, the positions the
    page gave for the market's dex, the history's record and the Profile's limits, all of ONE account: the one the
    request carries (`account.history.folder`, which names it by `files.mine`; resolved once, an account not named
    raises, never read as « nothing »). Reads files only, never Hyperliquid."""
    from openinterests.account import history, insights
    from openinterests.app import trades
    from openinterests.spotting import limits as lm
    folder = history.folder(root, net)
    rows, read_ms = merged_fills(*_kept_fills(folder), given, now_ms)
    kept = trades.kept_funding(folder / "portfolio")
    positions = positions_given(given, coin)
    from openinterests.account import profile
    in_force, _capital, _hist = lm.of_account(folder, now_ms)
    return assemble(coin, now_ms, fills=rows, funding=None if kept is None else kept[0], positions=positions,
                    record=insights.record(root, net), limits=in_force, fills_read_ms=read_ms,
                    journaled_ms=journaled_ms, funding_read_ms=None if kept is None else kept[1],
                    names=insights.names(root, net), style=profile.style_of(lm.profile_doc(folder)))
