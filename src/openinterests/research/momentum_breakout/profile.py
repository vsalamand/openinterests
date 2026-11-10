"""PROFILE › CAPITAL AND RISK, ITS DATA (capital profile mandate; Vincent, 2026-10-12).

- THE TRADING CAPITAL, THE TOLERATED DRAWDOWN AND THE MAX LOSS PER TRADE, typed by Vincent (Portfolio mandate rev. 3
  §1.5, capital contract R6 §1.3): `profile.json` `{"allocated_usd", "max_drawdown_pct", "risk": {"mode": "usd" |
  "pct", "value"}}`, each with its own date (`allocated_at`, `max_drawdown_at`, `risk_at`; a file written before reads
  its one `set_at`), written
  atomically under one lock, positive values only. THEY SIZE THE ORDERS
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

import fcntl
import json
import os
import urllib.request
from contextlib import contextmanager
from decimal import Decimal
from pathlib import Path

from .record import iso

D = Decimal
PROFILE = "profile.json"
#: THE ONE LOCK of every read-modify-write of `profile.json` (Portfolio mandate §1.5), a file beside it
LOCK = "profile.json.lock"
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


@contextmanager
def locked(root):
    """ONE WRITER OF `profile.json` AT A TIME (Portfolio mandate §1.5): the capital, the max risk, the drawdown,
    Markets' columns and scope, Notifications — the desk's threads and any other process alike (`flock` on a file
    beside it: two opens of it exclude each other, in one process too). Never nested."""
    path = Path(root) / LOCK
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(f, fcntl.LOCK_UN)


def update(root, change: dict) -> dict:
    """`profile.json` with `change` written over it, every other key kept, read and written under the lock; the
    file as written."""
    with locked(root):
        doc = {**_doc(root), **change}
        _atomic(Path(root) / PROFILE, doc)
    return doc


#: EACH SETTING ITS OWN DATE (Portfolio mandate §1.5): setting one never re-dates another — the send checks the
#: capital's (`trader._plan_of`); a file written before them reads its one `set_at`
DATED = {"allocated_usd": "allocated_at", "risk": "risk_at", "max_drawdown_pct": "max_drawdown_at"}


def dated(doc: dict, key: str) -> "str | None":
    """The date `key` was set (`DATED`), or the legacy `set_at` of a file written before, or None."""
    return doc.get(DATED[key]) or doc.get("set_at")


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
    return update(root, {"allocated_usd": format(value, "f"), "allocated_at": iso(at_ms)})


#: THE MAX RISK PER TRADE (Vincent, 2026-10-12): a fixed amount in dollars, or a share of the allocated capital
RISK_MODES = ("usd", "pct")


def _share(mode: str, value, what: str) -> dict:
    """`usd`: a positive amount; `pct`: within (0, 100] of the allocated capital — else ValueError."""
    if mode not in RISK_MODES:
        raise ValueError(f"the {what} is a dollar amount or a percentage")
    v = _positive(value, f"the {what} is a positive value")
    if mode == "pct" and v > 100:
        raise ValueError(f"the {what} is at most 100% of the allocated capital")
    return {"mode": mode, "value": format(v, "f")}


def write_risk(root, mode: str, value, *, at_ms: int) -> dict:
    """The max risk per trade, dated alone: the capital's date is kept."""
    return update(root, {"risk": _share(mode, value, "max risk"), "risk_at": iso(at_ms)})


def write_max_drawdown(root, pct, *, at_ms: int) -> dict:
    """THE TOLERATED DRAWDOWN (Portfolio mandate rev. 3 §1.5; capital contract R6 §1.3): how far the trading capital may
    fall from its peak, a percentage within (0, 100], dated alone. A tolerance that sizes each position, never a cap
    on the account (R6 §4.3)."""
    v = _positive(pct, "the max drawdown is a positive percentage")
    if v > 100:
        raise ValueError("the max drawdown is at most 100% of the trading capital")
    return update(root, {"max_drawdown_pct": format(v, "f"), "max_drawdown_at": iso(at_ms)})


#: TRADINGRIOT'S RULE OF THUMB (R6 §1.3): a maximum drawdown is about 2.5 times the annual volatility
DRAWDOWN_TO_VOL = D("2.5")
DAYS_A_YEAR = D(365)


def daily_target(allocated, max_drawdown_pct) -> D:
    """THE TARGETED DAILY MOVE OF A POSITION (R6 §1.3): capital × drawdown ÷ 2.5 ÷ √365 — exact, never rounded here."""
    return D(str(allocated)) * D(str(max_drawdown_pct)) / 100 / DRAWDOWN_TO_VOL / DAYS_A_YEAR.sqrt()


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
    return {"amount": format(D(str(p["allocated_usd"])), "f"), "set_at": dated(p, "allocated_usd")} if p else None


def _read_share(root, key: str) -> "dict | None":
    try:
        r = _doc(root)[key]
        v = D(str(r["value"]))
        ok = r["mode"] in RISK_MODES and v.is_finite() and v > 0 and (r["mode"] == "usd" or v <= 100)
        return {"mode": r["mode"], "value": str(r["value"])} if ok else None
    except (KeyError, TypeError, ArithmeticError, ValueError):
        return None


def read_risk(root) -> "dict | None":
    """The max risk as set — `{"mode", "value"}` — or None (not set, or not readable as one)."""
    return _read_share(root, "risk")


# -- the risk an order takes (Vincent, 2026-10-12) ---------------------------------------------

NOT_ALLOCATED, NO_MAX = "Allocated capital not set", "Max risk not set"
#: WITHOUT ITS TOLERATED DRAWDOWN, NO FIGURE AND NO ORDER (capital contract R6 §2.1): never a default
NO_DRAWDOWN = "Max drawdown not set"
#: A MANUAL TRADE'S PLAN (`recommendations.as_plan`): sized on the max alone
MANUAL = "manual"
#: A PLAN WITHOUT ITS STRATEGY'S RISK FRACTION HAS NO SIZE (Mainnet readiness plan, M1b): no default fraction
NO_FRACTION = "Risk per plan not set"
#: A MANUAL TRADE WITH NEITHER A RISK TYPED NOR A MAX LOSS SET: no size, its Risk line « Set › » (R6 §2.2)
NO_RISK = "Risk not set"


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
    p, r, dd = read_profile(root), read_risk(root), read_max_drawdown(root)
    if p is None:
        return None, NOT_ALLOCATED
    if r is None:
        return None, NO_MAX
    if dd is None:
        return None, NO_DRAWDOWN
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
            "allocated_usd": format(allocated, "f"), "fraction": format(f, "f"),
            **_targeted(allocated, dd)}, ""


def _targeted(allocated, dd) -> dict:
    """The tolerated drawdown and the targeted daily move it gives (R6 §1.3), carried with the budget."""
    return {"max_drawdown_pct": format(dd, "f"), "daily_target_usd": format(daily_target(allocated, dd), "f")}


def manual_budget(root, forced=None) -> "tuple[dict | None, str]":
    """A MANUAL TRADE'S SIZING BUDGET (manual trade process mandate §1.2, A1): its risk forced for this trade (R6 §2.2),
    else the Profile's max loss per trade, in dollars or as its share of the trading capital — never a fraction, never
    a default. EACH SETTING APPLIES WHEN IT IS SET (Vincent, 2026-11-10: « ne pas bloquer l'utilisateur s'il n'a pas
    rempli son profil de risque »): the max loss caps a forced risk, the capital caps the value, the drawdown gives the
    daily move; none set, the risk typed alone. Neither a forced risk nor a max loss: no risk (`NO_RISK`)."""
    p, r, dd = read_profile(root), read_risk(root), read_max_drawdown(root)
    allocated = D(str(p["allocated_usd"])) if p else None
    cap = None if r is None or (r["mode"] != "usd" and allocated is None) else max_usd(r, allocated).quantize(D("0.01"))
    if forced is not None:
        #: AT MOST THE MAX LOSS PER TRADE when one is set — above it, read after the Profile changed, no figure and no
        #: order; the Profile unchanged
        try:
            usd = D(str(forced))
        except ArithmeticError:
            usd = D(0)
        if not (usd.is_finite() and usd > 0):
            return None, NO_RISK
        if cap is not None and usd > cap:
            return None, f"Max {money(cap)}"
        b = {"source": "forced", "forced": True, "basis": f"forced {money(usd)}"}
    elif cap is None:
        return None, NO_RISK
    else:
        usd = cap
        b = {"source": "max", "basis": f"max {money(cap)}" if r["mode"] == "usd"
             else f"max {pct_text(r['value'])} of {money(allocated)}"}
    return dict(b, usd=str(usd.quantize(D("0.01"))), max_usd=None if cap is None else str(cap),
                allocated_usd=None if allocated is None else format(allocated, "f"),
                **(_targeted(allocated, dd) if allocated is not None and dd is not None else {})), ""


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


def _volatility(root, coin: str, *, now_ms: int):
    """THE ASSET'S DAILY VOLATILITY FOR ITS SIZE (R6 §2.2): the kept Mainnet Daily candles' (`chart.volatility_1d`) —
    the one seam the test scenes replace (`tests/conftest.py`)."""
    from .chart import volatility_1d
    return volatility_1d(root, coin, now_ms=now_ms)


def attach(root, plan: dict, *, now_ms: "int | None" = None) -> dict:
    """The plan with the risk its order takes (`risk_budget`) and its asset's daily volatility (`vol_1d`, R6 §2.2),
    both read now — or why no risk (`risk_unset`); a volatility not readable is None, never a value."""
    import time
    #: A MANUAL TRADE (mandate §1.2): its risk forced for this trade, else the Profile's max — a fraction it would carry
    #: is never read
    manual = plan.get("origin") == MANUAL
    b, why = (manual_budget(root, plan.get("forced_risk_usd")) if manual else budget(root, fraction_of(plan)))
    out = {k: v for k, v in plan.items() if k not in ("risk_budget", "risk_unset", "vol_1d")}
    out.update({"risk_budget": b} if b else {"risk_unset": why})
    try:
        vol = _volatility(root, plan.get("instrument"), now_ms=int(time.time() * 1000) if now_ms is None else now_ms)
    except Exception:                                   # noqa: BLE001 — not readable: None, never a value
        vol = None
    out["vol_1d"] = None if vol is None else format(vol, "f")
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
