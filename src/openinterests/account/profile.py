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
from contextlib import contextmanager
from decimal import Decimal
from pathlib import Path

from .files import mine
from openinterests.orders.record import iso

D = Decimal
PROFILE = "profile.json"
#: THE ONE LOCK of every read-modify-write of `profile.json` (Portfolio mandate §1.5), a file beside it
LOCK = "profile.json.lock"


def profile_path(root) -> Path:
    """THE ACCOUNT'S PROFILE, under its address (plan A2, lot L2): the account the request or the process names."""
    return mine(root) / PROFILE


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
    path = mine(root) / LOCK
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(f, fcntl.LOCK_UN)


class Unread(OSError):
    """`profile.json` exists and is not read: never written over (the desk's « Not saved »)."""


class Broken(Unread):
    """`profile.json` read, its content not a JSON object (bytes that are not UTF-8, text that is not JSON, JSON that is
    not an object): set aside by the capital typed only (`update`), refused by every other writer."""


def to_write(root) -> dict:
    """THE PROFILE AS WRITTEN, READ TO WRITE OVER IT, under the lock (framing 90, lot 2; second adversarial pass on
    bfdb43a3, residual R1): none is `{}`; a read that failed refuses (`Unread`), a content that is not a JSON object too
    (`Broken`) — never `{}`: a write over it would keep only the setting saved, the capital gone, read as « no capital »
    and a cap lifted. Every writer of `profile.json` reads it here."""
    try:
        text = profile_path(root).read_text()
    except FileNotFoundError:
        return {}
    except UnicodeDecodeError as exc:
        raise Broken("the Profile is not read") from exc
    except OSError as exc:
        raise Unread("the Profile is not read") from exc
    try:
        doc = json.loads(text)
    except ValueError as exc:
        raise Broken("the Profile is not read") from exc
    if not isinstance(doc, dict):
        raise Broken("the Profile is not read")
    return doc


def _set_aside(root, at_ms) -> Path:
    """A BROKEN PROFILE KEPT BESIDE IT, NEVER DELETED: `profile.json.unreadable-<ms>` (a name already taken, numbered)."""
    import time
    path = profile_path(root)
    stamp = int(at_ms if at_ms is not None else time.time() * 1000)
    aside, n = path.with_name(f"{path.name}.unreadable-{stamp}"), 1
    while aside.exists():
        aside, n = path.with_name(f"{path.name}.unreadable-{stamp}-{n}"), n + 1
    os.rename(path, aside)
    return aside


def update(root, change: dict, *, at_ms=None) -> dict:
    """`profile.json` with `change` written over it, every other key kept, read and written under the lock; the
    file as written. A read that failed refuses (`Unread`), nothing written. A content that is not a JSON object is set
    aside (`_set_aside`) ONLY by the capital the user just typed (`allocated_usd` in `change`): the account never blocked
    for good, and the capital written with it — never « no capital » in its place; any other setting refuses (`Broken`)."""
    with locked(root):
        try:
            whole = to_write(root)
        except Broken:
            if "allocated_usd" not in change:
                raise
            _set_aside(root, at_ms)
            whole = {}
        doc = {**whole, **change}
        _atomic(profile_path(root), doc)
    return doc


#: EACH SETTING ITS OWN DATE (Portfolio mandate §1.5): setting one never re-dates another — the send checks the
#: capital's (`trader._plan_of`); a file written before them reads its one `set_at`
DATED = {"allocated_usd": "allocated_at", "risk": "risk_at", "max_drawdown_pct": "max_drawdown_at"}


def dated(doc: dict, key: str) -> "str | None":
    """The date `key` was set (`DATED`), or the legacy `set_at` of a file written before, or None."""
    return doc.get(DATED[key]) or doc.get("set_at")


# -- the allocated capital -------------------------------------------------------------------

def _positive(text, what: str) -> D:
    from openinterests.app.typed import plain
    try:
        #: THE ONE RULE OF A TYPED NUMBER (`typed.plain`): « 0,40 » is $0.40, never $40
        value = D(plain(text))
    except (ArithmeticError, ValueError, TypeError):
        raise ValueError(what) from None
    if not value.is_finite() or value <= 0 or value > D("1e9"):
        raise ValueError(what)
    return value


def _doc(root) -> dict:
    """The file as written (an unreadable one is empty: never a default figure)."""
    try:
        doc = json.loads(profile_path(root).read_text())
        return doc if isinstance(doc, dict) else {}
    except (OSError, ValueError):
        return {}


def write_profile(root, amount, *, at_ms: int) -> dict:
    """The allocated capital; the max risk already set is kept. EACH CAPITAL TYPED IS APPENDED, DATED
    (`allocated_history`; epic-spotting-notifications, AD-13): the day loss's capital is the one at 00:00, a raise
    applying from the next 00:00 (`spotting.limits.capital_of_day`) — never rewritten."""
    from openinterests.spotting.limits import capital_entries
    value = _positive(amount, "the allocated capital is a positive amount in dollars")
    with locked(root):
        try:
            whole = to_write(root)
        except Broken:
            _set_aside(root, at_ms)
            whole = {}
        doc = {**whole, "allocated_usd": format(value, "f"), "allocated_at": iso(at_ms),
               "allocated_history": capital_entries(whole) + [{"at_ms": int(at_ms), "usd": format(value, "f")}]}
        _atomic(profile_path(root), doc)
    return doc


#: THE TWO DAY LIMITS (epic-spotting-notifications, S3, SP-REQ-37): the daily loss limit in % of the trading capital,
#: and trades per day; each change appended with its time to `spotting.limits`, never rewriting an earlier one (AD-13)
LIMITS = ("day_loss", "trades")
#: A DAILY LOSS LIMIT IS A SHARE OF THE TRADING CAPITAL: none without it (AD-12)
NO_CAPITAL = "Trading capital not set"


def write_limit(root, which: str, value, *, at_ms: int) -> dict:
    """ONE LIMIT SET OR TURNED OFF (`value` None) FROM PORTFOLIO › RISK: the two limits as they stand after it appended,
    dated, to `spotting.limits` (SP-REQ-46). A daily loss limit: within (0, 100] % of the trading capital, refused while
    the capital is unset; trades per day: a whole number from 1 to 1,000. ValueError with the refusal, nothing written."""
    from openinterests.spotting import limits as lm
    if which not in LIMITS:
        raise ValueError("unknown limit")
    key = "day_loss_pct" if which == "day_loss" else "trades_per_day"
    if value in (None, ""):
        new = None
    elif which == "day_loss":
        v = _positive(value, "the daily loss limit is a positive percentage")
        if v > 100:
            raise ValueError("the daily loss limit is at most 100% of the trading capital")
        new = format(v.normalize(), "f")
    else:
        v = _positive(value, "trades per day is a whole number")
        if v != v.to_integral_value() or v > 1000:
            raise ValueError("trades per day is a whole number up to 1,000")
        new = int(v)
    with locked(root):
        whole = to_write(root)
        if which == "day_loss" and new is not None and lm._money(whole.get("allocated_usd")) is None:
            raise ValueError(NO_CAPITAL)
        spot = dict(whole.get("spotting") or {}) if isinstance(whole.get("spotting"), dict) else {}
        hist = lm.history(whole)
        last = lm.latest(hist)
        entry = {"at_ms": int(at_ms),
                 "day_loss_pct": None if last["day_loss_pct"] is None else format(last["day_loss_pct"], "f"),
                 "trades_per_day": last["trades_per_day"]}
        entry[key] = new
        spot["limits"] = hist + [entry]
        doc = {**whole, "spotting": spot}
        _atomic(profile_path(root), doc)
    return doc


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


#: THE PROFILE'S STYLE (epic-pre-order-review S5, PO-REQ-82, mock-ups of framing 99-pre-order-review-s5): « swing » or
#: « intraday » (`market.horizon.STYLES`), Swing until set; read by the review's horizon (`horizon.read`) and G1, which
#: does not run on Intraday (PO-REQ-78, PO-REQ-83)
STYLE, STYLE_AT = "style", "style_at"


def style_of(doc) -> "str | None":
    """The style a Profile document holds, or None (not set, or not one of `horizon.STYLES`: never another value)."""
    from openinterests.market import horizon
    got = doc.get(STYLE) if isinstance(doc, dict) else None
    return got if got in horizon.STYLES else None


def read_style(root) -> "str | None":
    """THE STYLE AS SET on the account named now, or None (not set, or a file that does not read)."""
    return style_of(_doc(root))


def write_style(root, style, *, at_ms: int) -> dict:
    """THE STYLE, set from Portfolio › Risk's « Style » sheet, dated alone. ValueError for anything but a style."""
    from openinterests.market import horizon
    if style not in horizon.STYLES:
        raise ValueError("the style is swing or intraday")
    return update(root, {STYLE: style, STYLE_AT: iso(at_ms)})


#: TRADINGRIOT'S RULE OF THUMB (R6 §1.3): a maximum drawdown is about 2.5 times the annual volatility
DRAWDOWN_TO_VOL = D("2.5")
DAYS_A_YEAR = D(365)


def daily_target(allocated, max_drawdown_pct) -> D:
    """THE TARGETED DAILY MOVE OF A POSITION (R6 §1.3): capital × drawdown ÷ 2.5 ÷ √365 — exact, never rounded here."""
    return D(str(allocated)) * D(str(max_drawdown_pct)) / 100 / DRAWDOWN_TO_VOL / DAYS_A_YEAR.sqrt()


def read_profile(root) -> "dict | None":
    """The allocated capital as typed, or None (not set, or a file that does not read)."""
    try:
        doc = json.loads(profile_path(root).read_text())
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
    #: A FORCED RISK KEPT EXACT (Vincent, 2026-11-19, the Size sheet): a size typed is the risk size × distance to the
    #: stop, sub-cent — rounded to the cent it sized one step or more under the size typed; never above the max (above)
    cents = usd.quantize(D("0.01"))
    return dict(b, usd=format(usd, "f") if b.get("forced") and usd != cents else str(cents),
                max_usd=None if cap is None else str(cap),
                allocated_usd=None if allocated is None else format(allocated, "f"),
                **(_targeted(allocated, dd) if allocated is not None and dd is not None else {})), ""


#: THE BASIS OF A TRADE SIZED BY ITS SIZE TYPED, WITHOUT A STOP (framing 74, lot 4B)
TYPED = "size typed"


def typed_budget(root) -> dict:
    """A MANUAL TRADE WITHOUT A STOP (framing 74, lot 4B; capital contract R8 §2.2 proposed): sized by the size typed —
    no risk (`usd` None: no loss at a stop exists), no max loss, no daily move; the trading capital, when set, its one
    bound."""
    p = read_profile(root)
    return {"source": "typed", "forced": True, "basis": TYPED, "usd": None, "max_usd": None,
            "allocated_usd": None if not p else format(D(str(p["allocated_usd"])), "f")}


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
        from openinterests.ideas.plans import RISK_FRACTION_V3
        return RISK_FRACTION_V3
    return None


def _volatility(root, coin: str, *, now_ms: int):
    """THE ASSET'S DAILY VOLATILITY FOR ITS SIZE (R6 §2.2): the kept Mainnet Daily candles' (`chart.volatility_1d`) —
    the one seam the test scenes replace (`tests/conftest.py`)."""
    from openinterests.market.chart import volatility_1d
    return volatility_1d(root, coin, now_ms=now_ms)


def attach(root, plan: dict, *, now_ms: "int | None" = None) -> dict:
    """The plan with the risk its order takes (`risk_budget`) and its asset's daily volatility (`vol_1d`, R6 §2.2),
    both read now — or why no risk (`risk_unset`); a volatility not readable is None, never a value."""
    import time
    #: A MANUAL TRADE (mandate §1.2): its risk forced for this trade, else the Profile's max — a fraction it would carry
    #: is never read
    manual = plan.get("origin") == MANUAL
    if manual and plan.get("initial_stop") in (None, ""):
        #: A MANUAL TRADE WITHOUT A STOP (framing 74, lot 4B; R8 §2.1, §2.2 proposed): no risk — its size typed, the
        #: trading capital its one bound when set (`sizing._typed_size`); nothing else of the Profile applies
        b, why = typed_budget(root), ""
    else:
        b, why = (manual_budget(root, plan.get("forced_risk_usd")) if manual else budget(root, fraction_of(plan)))
    out = {k: v for k, v in plan.items() if k not in ("risk_budget", "risk_unset", "vol_1d")}
    out.update({"risk_budget": b} if b else {"risk_unset": why})
    try:
        vol = _volatility(root, plan.get("instrument"), now_ms=int(time.time() * 1000) if now_ms is None else now_ms)
    except Exception:                                   # noqa: BLE001 — not readable: None, never a value
        vol = None
    out["vol_1d"] = None if vol is None else format(vol, "f")
    return out


def short_address(address: "str | None") -> str:
    return f"{address[:6]}…{address[-4:]}" if address and len(address) > 12 else (address or "")
