"""PROFILE › CAPITAL AND RISK, ITS DATA (capital profile mandate, lot 1; Vincent, 2026-10-12): display only.

- THE ALLOCATED CAPITAL, typed by Vincent: `profile.json` `{"allocated_usd", "set_at"}`, written atomically, a
  positive amount. Stored and shown, never read by the plans or the trader: they keep sizing on `capital.json`
  (`record.read_capital`) until the switch Vincent decides (mandate §6, lot 2). Not in `record.py`, which is
  pinned by the campaign's GO.
- THE ACCOUNT AS HYPERLIQUID STATES IT, on the trader's network: the account mode (`userAbstraction`), every
  perp dex's balance (`clearinghouseState`, with `dex` for HIP-3), the spot USDC (`spotClearinghouseState`).
  One full read per five minutes at most, kept in `profile-account.json`; a failed read is never a zero — the
  page says « Unknown », with the last good read's date when there is one (UNKNOWN is never FLAT).
"""
from __future__ import annotations

import json
import os
import urllib.request
from decimal import Decimal
from pathlib import Path

from .record import iso

D = Decimal
PROFILE = "profile.json"
ACCOUNT_CACHE = "profile-account.json"
#: AT MOST ONE FULL READ PER FIVE MINUTES (the page renders every minute)
READ_EVERY_MS = 5 * 60 * 1000
TESTNET_INFO = "https://api.hyperliquid-testnet.xyz/info"
#: THE ACCOUNT MODES Hyperliquid answers (`userAbstraction`), as the page names them
MODES = {"disabled": "Standard", "default": "Standard", "unifiedAccount": "Unified",
         "portfolioMargin": "Portfolio margin", "dexAbstraction": "Dex abstraction"}
#: In these modes the spot balance is the trading balance (Hyperliquid's perpetuals page)
SPOT_TRADES = ("unifiedAccount", "portfolioMargin")


def _atomic(path: Path, doc: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(doc) + "\n")
    os.replace(tmp, path)


# -- the allocated capital -------------------------------------------------------------------

def write_profile(root, amount, *, at_ms: int) -> dict:
    try:
        value = D(str(amount).strip().replace(",", ""))
    except ArithmeticError:
        raise ValueError("the allocated capital is a positive amount in dollars") from None
    if not value.is_finite() or value <= 0 or value > D("1e9"):
        raise ValueError("the allocated capital is a positive amount in dollars")
    doc = {"allocated_usd": format(value, "f"), "set_at": iso(at_ms)}
    _atomic(Path(root) / PROFILE, doc)
    return doc


def read_profile(root) -> "dict | None":
    """The allocated capital as typed, or None (not set, or a file that does not read)."""
    try:
        doc = json.loads((Path(root) / PROFILE).read_text())
        return doc if D(str(doc["allocated_usd"])) > 0 else None
    except (OSError, ValueError, KeyError, TypeError, ArithmeticError):
        return None


# -- the account's read ------------------------------------------------------------------------

def _post(body: dict, *, url=TESTNET_INFO, timeout=5):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def read_account(address: str, *, post=_post, now_ms: int) -> dict:
    """One full read; raises on any failed or unexpected answer (the caller keeps it as unknown)."""
    mode = post({"type": "userAbstraction", "user": address})
    if not isinstance(mode, str):
        raise ValueError("userAbstraction: not a mode")
    names = [d["name"] for d in post({"type": "perpDexs"}) if isinstance(d, dict) and d.get("name")]
    perps = {}
    for dex in ["", *names]:
        state = post({"type": "clearinghouseState", "user": address, **({"dex": dex} if dex else {})})
        perps[dex] = {"value": str(D(state["marginSummary"]["accountValue"])),
                      "usable": str(D(state["withdrawable"]))}
    spot = post({"type": "spotClearinghouseState", "user": address})
    usdc = sum((D(b["total"]) for b in spot["balances"] if b.get("coin") == "USDC"), D(0))
    return {"at_ms": int(now_ms), "mode": mode, "perps": perps, "spot_usdc": str(usdc)}


def account(root, address: "str | None", *, now_ms: int, post=None) -> dict:
    """`{"ok": bool, "read": the latest good read or None}` — a new read only when the last attempt is five
    minutes old; a failure keeps the last good read for its date, never its figures as current."""
    path = Path(root) / ACCOUNT_CACHE
    try:
        cache = json.loads(path.read_text())
    except (OSError, ValueError):
        cache = {}
    if not address:
        return {"ok": False, "read": cache.get("read")}
    if cache.get("address") == address and now_ms - int(cache.get("attempt_ms", 0)) < READ_EVERY_MS:
        return {"ok": bool(cache.get("ok")), "read": cache.get("read")}
    previous = cache.get("read") if cache.get("address") == address else None
    try:
        got, ok = read_account(address, post=post or _post, now_ms=now_ms), True
    except Exception:                                   # noqa: BLE001 — any failure is an unknown, never a zero
        got, ok = previous, False
    try:
        _atomic(path, {"address": address, "attempt_ms": int(now_ms), "ok": ok, "read": got})
    except OSError:
        pass
    return {"ok": ok, "read": got}


def short_address(address: "str | None") -> str:
    return f"{address[:6]}…{address[-4:]}" if address and len(address) > 12 else (address or "")
