"""THE CANONICAL PAPER MODEL — constants, identities, arithmetic, closed vocabularies.

Pure: no file is written, no clock is read, no socket is opened. Every other
paper module takes its numbers and its words from here, so Telegram and the
dashboard can never disagree on a value or a label.

WHERE THE NUMBERS COME FROM
---------------------------
The strategy parameters are those of `docs/machine/DRIVER.json` (a test
holds the two equal). The execution constants are IMPORTED from the frozen
research engine, never copied: the pessimistic slippage of a rank-1 market
(0.04 %) for entries and rule exits, and the pessimistic stop slippage
(0.10 %). The pessimistic doubled fee is NOT used: fees are read from
Hyperliquid (`userFees.userCrossRate`) and recorded with every simulation
(`MACHINE-V2.md` §2quater.3, paper cells, revision 2026-09-22).

DECIMAL, QUANTIZED AT THE BOUNDARIES
------------------------------------
Every number that leaves a function of this package is a `Decimal` quantized
by one of the helpers below, and every number written to a journal is its
string. Binary floats would make the replay hash depend on the platform.
"""
from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from decimal import ROUND_DOWN, ROUND_HALF_EVEN, Decimal
from pathlib import Path

from ..exp1.engine import MODELS, slip_for_rank

# -- identity ---------------------------------------------------------------

STRATEGY = "driver-ema-v1"
#: The strategy key in the SHARED approval registries. Distinct from the
#: driver's own identifier so that a paper proposal can never invalidate, or
#: be invalidated by, a future testnet or live proposal of the same driver.
L4_STRATEGY = "paper:driver-ema-v1"
VERSION = 1
DISPLAY = "BTC EMA 20/50 — 1h"
COIN = "BTC"
MARKET = "BTC-PERP"
NETWORK = "paper"
TIMEFRAME = "1h"
TRADINGVIEW_SYMBOL = "HYPERLIQUID:BTCUSDC.P"
TRADINGVIEW_INTERVAL = "60"
TIMEZONE = "Europe/Paris"

# -- strategy parameters (DRIVER.json) --------------------------------------

EMA_FAST, EMA_SLOW, WINDOW = 20, 50, 200
HOUR_S = 3600
DECISION_OFFSET_S = 60
APPROVAL_WINDOW_S = 3600
CONFIRM_S = 60
RISK_USD = Decimal("10")
STOP_PCT = Decimal("0.02")

# -- execution model, imported from the frozen research engine --------------

ENTRY_SLIP = Decimal(str(slip_for_rank(1, pessimistic=True)))
STOP_SLIP = Decimal(str(MODELS["pessimistic"]["stop_slip"]))

# -- closed vocabularies ----------------------------------------------------

LONG, SHORT = 1, -1
SIDES = {LONG: "LONG", SHORT: "SHORT"}
L4_SIDES = {LONG: "buy", SHORT: "sell"}

PENDING, APPROVED, REJECTED, EXPIRED, INVALIDATED = (
    "pending", "approved", "rejected", "expired", "invalidated")
DECISIONS = (APPROVED, REJECTED, EXPIRED, INVALIDATED)
DECISION_LABELS = {PENDING: "Awaiting approval", APPROVED: "Approved",
                   REJECTED: "Rejected", EXPIRED: "Expired",
                   INVALIDATED: "Invalidated"}

LIVE, TEST = "live", "test"
SOURCES = (LIVE, TEST)

STOP, RULE = "stop", "exit rule"

#: The optional rejection reasons, in the order the keyboard shows them.
#: A reason never changes the strategy nor its simulated outcome.
REASONS = ("Market context", "Risk", "Signal quality", "Existing exposure",
           "Unavailable", "Other")

# -- arithmetic --------------------------------------------------------------

_PX = Decimal("0.01")
_USD = Decimal("0.0001")
_SIZE = Decimal("0.00001")
_R = Decimal("0.0001")


def D(value) -> Decimal:
    """A Decimal from a recorded value — never from a binary float."""
    if isinstance(value, Decimal):
        return value
    if isinstance(value, bool) or isinstance(value, float):
        raise TypeError(f"refusing {type(value).__name__} {value!r}: record "
                        f"numbers as strings")
    return Decimal(str(value))


def px(value) -> Decimal:
    return D(value).quantize(_PX, rounding=ROUND_HALF_EVEN)


def usd(value) -> Decimal:
    return D(value).quantize(_USD, rounding=ROUND_HALF_EVEN)


def size(value) -> Decimal:
    #: DOWN, never up: a size rounded up would risk more than 1 R.
    return D(value).quantize(_SIZE, rounding=ROUND_DOWN)


def r_of(net_usd) -> Decimal:
    return (D(net_usd) / RISK_USD).quantize(_R, rounding=ROUND_HALF_EVEN)


# -- time --------------------------------------------------------------------

FORMAT_UTC = "%Y-%m-%dT%H:%M:%SZ"


def utc(ts: int) -> str:
    return datetime.fromtimestamp(int(ts), timezone.utc).strftime(FORMAT_UTC)


def parse_utc(text: str) -> int:
    lu = datetime.strptime(text, FORMAT_UTC).replace(tzinfo=timezone.utc)
    if lu.strftime(FORMAT_UTC) != text:
        raise ValueError(f"not a UTC instant {FORMAT_UTC}: {text!r}")
    return int(lu.timestamp())


def floor_hour(ts: int) -> int:
    return int(ts) - int(ts) % HOUR_S


def utc_day(ts: int) -> str:
    return utc(ts)[:10]


# -- identities shared by Telegram and the dashboard --------------------------

_INTENTION = re.compile(r"^paper-ema-(\d+)-\d{8}T\d{4}Z$")


def intention_id(number: int, proposed_ts: int) -> str:
    """The L4 identifier of signal `number`, carrying its short id."""
    return f"paper-ema-{int(number)}-{datetime.fromtimestamp(int(proposed_ts), timezone.utc):%Y%m%dT%H%MZ}"


def signal_number(intention: str) -> "int | None":
    lu = _INTENTION.match(intention or "")
    return int(lu.group(1)) if lu else None


def label(number: int) -> str:
    return f"#{int(number)}"


# -- the model version ---------------------------------------------------------

def driver_path() -> Path:
    return Path(__file__).resolve().parents[4] / "docs" / "machine" / "DRIVER.json"


def engine_constants() -> dict:
    return {"entry_slip": str(ENTRY_SLIP), "stop_slip": str(STOP_SLIP),
            "stop_pct": str(STOP_PCT), "risk_usd": str(RISK_USD),
            "ema_fast": EMA_FAST, "ema_slow": EMA_SLOW, "window": WINDOW,
            "quantization": {"px": str(_PX), "usd": str(_USD),
                             "size": str(_SIZE), "r": str(_R)}}


def model_version(driver_bytes: bytes) -> str:
    """sha256 of `DRIVER.json` and of the engine constants, on every simulation."""
    corps = driver_bytes + json.dumps(engine_constants(), sort_keys=True,
                                      separators=(",", ":")).encode()
    return hashlib.sha256(corps).hexdigest()


# -- display, shared so Telegram and the dashboard print the same thing --------

MINUS = "−"


def fmt_int(value) -> str:
    """85646.24 -> '85 646' (a price as the trader reads it)."""
    n = int(D(value).quantize(Decimal(1), rounding=ROUND_HALF_EVEN))
    signe = MINUS if n < 0 else ""
    return signe + f"{abs(n):,}".replace(",", " ")


def fmt_signed(value, places=2, unit="") -> str:
    q = D(value).quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_EVEN)
    signe = "+" if q >= 0 else MINUS
    return f"{signe}{abs(q):.{places}f}{(' ' + unit) if unit else ''}"


def fmt_r(value) -> str:
    return fmt_signed(value, 2, "R")


def fmt_usd(value) -> str:
    return fmt_signed(value, 2, "$")


def fmt_size(value) -> str:
    return f"{size(value):.5f}"


def local_time(ts: int, with_date: bool = False) -> str:
    """The Europe/Paris wall clock the product shows everywhere."""
    from zoneinfo import ZoneInfo
    lu = datetime.fromtimestamp(int(ts), timezone.utc).astimezone(ZoneInfo(TIMEZONE))
    return lu.strftime("%Y-%m-%d %H:%M" if with_date else "%H:%M")


def stop_sign_text(side: int) -> str:
    return f"{MINUS if side == LONG else '+'}2 % from entry"
