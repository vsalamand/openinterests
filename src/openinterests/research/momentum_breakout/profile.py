"""PROFILE › CAPITAL AND RISK, ITS DATA (capital profile mandate; Vincent, 2026-10-12).

- THE ALLOCATED CAPITAL AND THE MAX RISK PER TRADE, typed by Vincent: `profile.json` `{"allocated_usd", "risk":
  {"mode": "usd" | "pct", "value"}, "set_at"}`, written atomically, positive values only. THEY SIZE THE ORDERS
  (Vincent, 2026-10-12): an order's risk in dollars is the smaller of the strategy's — its risk fraction of the
  allocated capital — and the max (`budget`), read when the order's figures are computed; neither set, no
  figures and no order. The position's value is capped at the allocated capital too (Vincent, 2026-10-13: no
  longer the reference capital of `capital.json`). Not in `record.py`, pinned by the campaign's GO.
- THE ACCOUNT AS HYPERLIQUID STATES IT, on the trader's network: the account mode (`userAbstraction`), every
  the main perp dex's and the strategies' HIP-3 dexes' balances (`clearinghouseState`, with `dex`), the spot USDC (`spotClearinghouseState`).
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

def _positive(text, what: str) -> D:
    try:
        value = D(str(text).strip().replace(",", ""))
    except (ArithmeticError, ValueError):
        raise ValueError(what) from None
    if not value.is_finite() or value <= 0 or value > D("1e9"):
        raise ValueError(what)
    return value


def _doc(root) -> dict:
    """The file as written (an unreadable one is empty: never a default figure)."""
    try:
        doc = json.loads((Path(root) / PROFILE).read_text())
        return doc if isinstance(doc, dict) else {}
    except (OSError, ValueError):
        return {}


def write_profile(root, amount, *, at_ms: int) -> dict:
    """The allocated capital; the max risk already set is kept."""
    value = _positive(amount, "the allocated capital is a positive amount in dollars")
    doc = {**_doc(root), "allocated_usd": format(value, "f"), "set_at": iso(at_ms)}
    _atomic(Path(root) / PROFILE, doc)
    return doc


#: THE MAX RISK PER TRADE (Vincent, 2026-10-12): a fixed amount in dollars, or a share of the allocated capital
RISK_MODES = ("usd", "pct")


def write_risk(root, mode: str, value, *, at_ms: int) -> dict:
    """The max risk per trade — `usd`: a positive amount; `pct`: within (0, 100] of the allocated capital."""
    if mode not in RISK_MODES:
        raise ValueError("the max risk is a dollar amount or a percentage")
    v = _positive(value, "the max risk is a positive value")
    if mode == "pct" and v > 100:
        raise ValueError("the max risk is at most 100% of the allocated capital")
    doc = {**_doc(root), "risk": {"mode": mode, "value": format(v, "f")}, "set_at": iso(at_ms)}
    _atomic(Path(root) / PROFILE, doc)
    return doc


def read_profile(root) -> "dict | None":
    """The allocated capital as typed, or None (not set, or a file that does not read)."""
    try:
        doc = json.loads((Path(root) / PROFILE).read_text())
        return doc if D(str(doc["allocated_usd"])) > 0 else None
    except (OSError, ValueError, KeyError, TypeError, ArithmeticError):
        return None


def allocated(root) -> "dict | None":
    """THE ONE CAPITAL EVERY FIGURE IS SIZED ON, and its date — `{"amount", "set_at"}` — or None. The economic
    parameters are the Profile's (Vincent, 2026-10-19; Mainnet readiness plan, M1b): the admin's reference capital
    is retired, never read as a fallback."""
    p = read_profile(root)
    return {"amount": format(D(str(p["allocated_usd"])), "f"), "set_at": p.get("set_at")} if p else None


def read_risk(root) -> "dict | None":
    """The max risk as set — `{"mode", "value"}` — or None (not set, or not readable as one)."""
    try:
        r = _doc(root)["risk"]
        v = D(str(r["value"]))
        ok = r["mode"] in RISK_MODES and v.is_finite() and v > 0 and (r["mode"] == "usd" or v <= 100)
        return {"mode": r["mode"], "value": str(r["value"])} if ok else None
    except (KeyError, TypeError, ArithmeticError, ValueError):
        return None


# -- the risk an order takes (Vincent, 2026-10-12) ---------------------------------------------

NOT_ALLOCATED, NO_MAX = "Allocated capital not set", "Max risk not set"
#: A MANUAL TRADE'S PLAN (`recommendations.as_plan`): sized on the max alone
MANUAL = "manual"
#: A PLAN WITHOUT ITS STRATEGY'S RISK FRACTION HAS NO SIZE (Mainnet readiness plan, M1b): no default fraction
NO_FRACTION = "Risk per plan not set"


def read_max_drawdown(root) -> "D | None":
    """THE TOLERATED DRAWDOWN as set (Portfolio mandate rev. 3 §1.5), in % of the trading capital, or None (not set,
    or not readable as one: a positive percentage at most 100)."""
    try:
        v = D(str(_doc(root)["max_drawdown_pct"]))
        return v if v.is_finite() and 0 < v <= 100 else None
    except (KeyError, TypeError, ValueError, ArithmeticError):
        return None


def risk_steps(root) -> int:
    """HOW MANY OF THE THREE RISK SETTINGS ARE SET (§1.2, « Risk profile · N of 3 »): the trading capital, the tolerated
    drawdown, the max loss per trade."""
    return sum(x is not None for x in (read_profile(root), read_max_drawdown(root), read_risk(root)))


def money(x) -> str:
    x = D(str(x))
    return f"${x:,.0f}" if x == x.to_integral() else f"${x:,.2f}"


def pct_text(x) -> str:
    return f"{D(str(x)).normalize():f}%"


def max_usd(risk: dict, allocated) -> D:
    return D(risk["value"]) if risk["mode"] == "usd" else D(risk["value"]) / 100 * D(str(allocated))


def budget(root, fraction=None) -> "tuple[dict | None, str]":
    """`(budget, "")` — the risk in dollars an order of a plan with this risk `fraction` takes: the smaller of
    the strategy's (its fraction of the ALLOCATED capital) and the profile's max — or `(None, why)`: no
    allocated capital, no max risk, no risk fraction, an unreadable profile. Never a default figure."""
    p, r = read_profile(root), read_risk(root)
    if p is None:
        return None, NOT_ALLOCATED
    if r is None:
        return None, NO_MAX
    if not fraction:
        return None, NO_FRACTION
    allocated = D(str(p["allocated_usd"]))
    f = D(str(fraction))
    strategy = allocated * f
    cap = max_usd(r, allocated)
    by_max = cap < strategy
    usd = (cap if by_max else strategy).quantize(D("0.01"))
    if by_max:
        basis = f"max {money(cap)}" if r["mode"] == "usd" else f"max {pct_text(r['value'])} of {money(allocated)}"
    else:
        basis = f"{pct_text(f * 100)} of {money(allocated)}"
    return {"usd": str(usd), "source": "max" if by_max else "strategy", "basis": basis,
            "strategy_usd": str(strategy.quantize(D("0.01"))), "max_usd": str(cap.quantize(D("0.01"))),
            "allocated_usd": format(allocated, "f"), "fraction": format(f, "f")}, ""


def manual_budget(root) -> "tuple[dict | None, str]":
    """A MANUAL TRADE'S SIZING BUDGET (manual trade process mandate §1.2, A1): the Profile's max risk per trade, in
    dollars or as its share of the allocated capital — never a fraction, never a default. Its effective risk is the
    order's own, quantity × |entry − stop|, at most this budget."""
    p, r = read_profile(root), read_risk(root)
    if p is None:
        return None, NOT_ALLOCATED
    if r is None:
        return None, NO_MAX
    allocated = D(str(p["allocated_usd"]))
    cap = max_usd(r, allocated)
    basis = f"max {money(cap)}" if r["mode"] == "usd" else f"max {pct_text(r['value'])} of {money(allocated)}"
    return {"usd": str(cap.quantize(D("0.01"))), "source": "max", "basis": basis,
            "max_usd": str(cap.quantize(D("0.01"))), "allocated_usd": format(allocated, "f")}, ""


def share_text(plan: dict, risk_usd) -> str:
    """A risk in dollars as a share of the ALLOCATED capital the plan was read with (Vincent, 2026-10-13):
    « 1.25 % of allocated capital »; without one, what is missing — never a share of another capital."""
    b = plan.get("risk_budget")
    if not b:
        return plan.get("risk_unset") or NOT_ALLOCATED
    pct = (D(str(risk_usd)) / D(str(b["allocated_usd"])) * 100).quantize(D("0.01"))
    return f"{pct:f}% of allocated capital"


def fraction_of(plan: dict) -> "D | None":
    """THE PLAN'S OWN STRATEGY FRACTION, never a default (M1b): a recommendation carries its strategy's
    (`risk_fraction`); a Momentum plan fiche (`scan_at`) takes Momentum's order rule, 1 % (`plans.RISK_FRACTION_V3`,
    rules v3); anything else, None — no size."""
    if plan.get("risk_fraction"):
        return D(str(plan["risk_fraction"]))
    if plan.get("scan_at"):
        from .plans import RISK_FRACTION_V3
        return RISK_FRACTION_V3
    return None


def attach(root, plan: dict) -> dict:
    """The plan with the risk its order takes (`risk_budget`), read now — or why none (`risk_unset`)."""
    #: A MANUAL TRADE (mandate §1.2): the Profile's max alone — a fraction it would carry is never read
    b, why = manual_budget(root) if plan.get("origin") == MANUAL else budget(root, fraction_of(plan))
    out = {k: v for k, v in plan.items() if k not in ("risk_budget", "risk_unset")}
    out.update({"risk_budget": b} if b else {"risk_unset": why})
    return out


# -- the account's read ------------------------------------------------------------------------

def _post(body: dict, *, url=None, timeout=5):
    """One read of the circuit's network (Mainnet readiness plan, M1), or of `url`."""
    from .market import circuit_info
    url = url or circuit_info()
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def read_account(address: str, dexes=(), *, post=_post, now_ms: int) -> dict:
    """One full read of the main perp dex and `dexes` (the HIP-3 dexes the active strategies can trade) — never
    every dex Hyperliquid lists: Testnet lists ~270, 73 s of reads that the every-minute render (50 s) could
    not survive (VPS, 2026-10-13). Raises on any failed or unexpected answer (the caller keeps it unknown)."""
    mode = post({"type": "userAbstraction", "user": address})
    if not isinstance(mode, str):
        raise ValueError("userAbstraction: not a mode")
    #: ONLY THE DEXES THIS NETWORK LISTS: the strategies' dexes come from Mainnet's markets (« io » is not a
    #: Testnet dex, its read answers HTTP 500)
    listed = {d["name"] for d in post({"type": "perpDexs"}) if isinstance(d, dict) and d.get("name")}
    perps = {}
    for dex in ["", *sorted(d for d in set(dexes) if d and d in listed)]:
        state = post({"type": "clearinghouseState", "user": address, **({"dex": dex} if dex else {})})
        perps[dex] = {"value": str(D(state["marginSummary"]["accountValue"])),
                      "usable": str(D(state["withdrawable"]))}
    spot = post({"type": "spotClearinghouseState", "user": address})
    usdc = sum((D(b["total"]) for b in spot["balances"] if b.get("coin") == "USDC"), D(0))
    return {"at_ms": int(now_ms), "mode": mode, "perps": perps, "spot_usdc": str(usdc)}


def account(root, address: "str | None", *, dexes=(), now_ms: int, post=None) -> dict:
    """`{"ok": bool, "read": the latest good read or None}` — a new read only when the last attempt is five
    minutes old or the dexes to read changed; a failure keeps the last good read for its date, never its
    figures as current."""
    path = Path(root) / ACCOUNT_CACHE
    wanted = sorted(d for d in set(dexes) if d)
    try:
        cache = json.loads(path.read_text())
    except (OSError, ValueError):
        cache = {}
    if not address:
        return {"ok": False, "read": cache.get("read")}
    same = cache.get("address") == address and cache.get("dexes", []) == wanted
    if same and now_ms - int(cache.get("attempt_ms", 0)) < READ_EVERY_MS:
        return {"ok": bool(cache.get("ok")), "read": cache.get("read")}
    previous = cache.get("read") if cache.get("address") == address else None
    try:
        got, ok = read_account(address, wanted, post=post or _post, now_ms=now_ms), True
    except Exception:                                   # noqa: BLE001 — any failure is an unknown, never a zero
        got, ok = previous, False
    try:
        _atomic(path, {"address": address, "dexes": wanted, "attempt_ms": int(now_ms), "ok": ok, "read": got})
    except OSError:
        pass
    return {"ok": ok, "read": got}


def short_address(address: "str | None") -> str:
    return f"{address[:6]}…{address[-4:]}" if address and len(address) > 12 else (address or "")
