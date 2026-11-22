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

from openinterests.simulation.exp1.engine import MODELS, slip_for_rank

# -- identity ---------------------------------------------------------------

#: THE ACTIVE DRIVER, and the versions before it. A change of rules is a new
#: version with its own file and its own hash (`MACHINE-V2.md` §2quater.3,
#: identity): the journal gains a new SEGMENT, the trades of the previous
#: version keep their rules and are never recomputed.
STRATEGY = "driver-ema-v2"
VERSION = 2
#: The strategy key in the SHARED approval registries. Distinct from the
#: driver's own identifier so that a paper proposal can never invalidate, or
#: be invalidated by, a future testnet or live proposal of the same driver.
#: It does NOT change with the driver version: the key is the paper pilot's,
#: and two live intentions of the same key must still exclude each other.
L4_STRATEGY = "paper:driver-ema-v1"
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
#: THE TAKE PROFIT OF THE ACTIVE DRIVER, in R (Vincent, 2026-09-23). `None`
#: for `driver-ema-v1`, which had no target: a v1 trade closed at its stop or
#: on an opposite cross, and stays that way.
TARGET_R = Decimal("2")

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
#: A SPECIALIST'S DEMONSTRATION (contract MVP 2 §8): a real past setup,
#: replayed in its own journal, under the `demo` network, never an order.
DEMO = "demo"
SOURCES = (LIVE, TEST, DEMO)

STOP, RULE, TARGET = "stop", "exit rule", "take profit"
#: A specialist's plan also ends on its date: the open after `max_bars`.
TIME = "time stop"
#: How a closed trade reads: by the SIGN of its net result, with the cause
#: shown beside it. A trade still open is neither.
WON, LOST = "won", "lost"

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

#: `paper-<strategy>-<n>-<minute>`: the EMA driver's ids read `paper-ema-…`,
#: a specialist's `paper-<agent id>-…`, a demonstration's `demo-<agent id>-…`.
_INTENTION = re.compile(r"^(?:paper|demo)-[a-z][a-z0-9-]*?-(\d+)-\d{8}T\d{4}Z$")


def intention_id(number: int, proposed_ts: int, prefix: str = "paper-ema") -> str:
    """The L4 identifier of signal `number`, carrying its short id."""
    return f"{prefix}-{int(number)}-{datetime.fromtimestamp(int(proposed_ts), timezone.utc):%Y%m%dT%H%MZ}"


def signal_number(intention: str) -> "int | None":
    lu = _INTENTION.match(intention or "")
    return int(lu.group(1)) if lu else None


def label(number: int) -> str:
    return f"#{int(number)}"


# -- the model version ---------------------------------------------------------

def driver_path(version: int = VERSION) -> Path:
    """The file of a driver version: the active one, or an archived one."""
    machine = Path(__file__).resolve().parents[3] / "docs" / "machine"
    return machine / ("DRIVER.json" if version == VERSION
                      else f"DRIVER-v{version}.json")


def engine_constants(target_r=None) -> dict:
    """The constants a simulation obeys. A version WITHOUT a target carries no
    target key, so its model version is exactly the one it always had."""
    constantes = {"entry_slip": str(ENTRY_SLIP), "stop_slip": str(STOP_SLIP),
                  "stop_pct": str(STOP_PCT), "risk_usd": str(RISK_USD),
                  "ema_fast": EMA_FAST, "ema_slow": EMA_SLOW, "window": WINDOW,
                  "quantization": {"px": str(_PX), "usd": str(_USD),
                                   "size": str(_SIZE), "r": str(_R)}}
    if target_r is not None:
        constantes["target_r"] = str(target_r)
    return constantes


def model_version(driver_bytes: bytes, target_r=None) -> str:
    """sha256 of the driver file and of the constants its rules use."""
    corps = driver_bytes + json.dumps(engine_constants(target_r), sort_keys=True,
                                      separators=(",", ":")).encode()
    return hashlib.sha256(corps).hexdigest()


def is_agent(identity) -> bool:
    """Does this segment identity name a specialist (not the EMA driver)?"""
    return isinstance(identity, dict) and identity.get("kind") == "agent"


def agent_constants() -> dict:
    """The engine constants a specialist's simulation obeys: its plan brings
    its own levels, so only the execution model and the quantization count."""
    return {"entry_slip": str(ENTRY_SLIP), "stop_slip": str(STOP_SLIP),
            "risk_usd": str(RISK_USD),
            "quantization": {"px": str(_PX), "usd": str(_USD),
                             "size": str(_SIZE), "r": str(_R)}}


def agent_identity(followed: dict) -> dict:
    """What a segment line holds for a specialist: the store's identity, the
    L4 key, and the model version — sha256 of the version and of the engine
    constants its simulation obeys."""
    corps = {k: followed[k] for k in ("strategy", "version", "family",
                                      "family_version", "universe", "params",
                                      "version_sha")}
    empreinte = json.dumps({"agent": corps, "engine": agent_constants()},
                           sort_keys=True, separators=(",", ":")).encode()
    return {**followed, "l4": f"paper:{followed['strategy']}",
            #: A SPECIALIST'S TARGET IS A LEVEL OF ITS PLAN, not a parameter:
            #: no family has to declare `target_r` (mandate MVP 2 T2 §3).
            "target_r": None,
            "model_version": hashlib.sha256(empreinte).hexdigest()}


#: THE IDENTITY OF `driver-ema-v1`, FROZEN AS A VALUE. The journal of a
#: paper segment written before the take profit carries no driver line, so
#: this is what its signals mean; a test holds it equal to the identity
#: recomputed from the archived file, which never changes again.
DRIVER_V1 = {
    "strategy": "driver-ema-v1", "version": 1, "target_r": None,
    "driver_sha256": "c2da42d46afcacfc49feb10b00d327a66a54e626979662629f349ca6bbeccd06",
    "model_version": "7047affb754638aebdec2db878add8594f617f27a3eab35e9f0a79462842f1e2",
}


def driver(version: int = VERSION) -> dict:
    """The identity of a driver version, as a signal records it."""
    brut = driver_path(version).read_bytes()
    cible = TARGET_R if version == VERSION else None
    return {"strategy": f"driver-ema-v{version}", "version": version,
            "target_r": None if cible is None else str(cible),
            "driver_sha256": hashlib.sha256(brut).hexdigest(),
            "model_version": model_version(brut, cible)}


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


#: LE SIGNE DOLLAR SE MET DEVANT (Vincent, 2026-09-23) : « −$10.00 »,
#: « +$19.99 », « ≈$500 » — dans Telegram, sur le dashboard et dans le
#: journal. C'est un changement d'AFFICHAGE : aucune valeur enregistrée,
#: aucun calcul et aucun historique n'est réécrit.
DEVISE = "$"


def fmt_usd(value) -> str:
    """A signed amount: `−$10.00`."""
    q = D(value).quantize(Decimal("0.01"), rounding=ROUND_HALF_EVEN)
    return f"{'+' if q >= 0 else MINUS}{DEVISE}{abs(q):.2f}"


def fmt_cash(value, places: int = 2) -> str:
    """An amount with no sign: `$500` (places=0) or `$19.99`."""
    if places == 0:
        return f"{DEVISE}{fmt_int(value)}"
    q = D(value).quantize(Decimal("0.01"), rounding=ROUND_HALF_EVEN)
    return f"{DEVISE}{abs(q):.2f}"


def fmt_size(value) -> str:
    return f"{size(value):.5f}"


def local_time(ts: int, with_date: bool = False, *, seconds: bool = False) -> str:
    """The Europe/Paris wall clock the product shows everywhere.

    `seconds` is for a deadline a human races: a 60 s confirmation window
    whose limit reads « 15:04 » is a minute of ambiguity on a whole minute.
    """
    from zoneinfo import ZoneInfo
    lu = datetime.fromtimestamp(int(ts), timezone.utc).astimezone(ZoneInfo(TIMEZONE))
    return lu.strftime(("%Y-%m-%d %H:%M" if with_date else "%H:%M")
                       + (":%S" if seconds else ""))


def stop_sign_text(side: int) -> str:
    return f"{MINUS if side == LONG else '+'}2 % from entry"


def target_sign_text(side: int, target_r) -> str:
    """A target of 2 R sits 4 % from the entry, above for a long."""
    ecart = (D(target_r) * STOP_PCT * 100).quantize(Decimal("0.1")).normalize()
    return f"{'+' if side == LONG else MINUS}{ecart} % from entry"
