"""ISOLATED MARGIN FOR EVERY NEW POSITION (Vincent, 2026-10-08, re-confirmed 2026-10-12).

Every new Testnet position opens in isolated margin, never cross: its loss is bounded by the margin
given to it, and its liquidation does not touch the rest of the account. Positions already open are
not converted. A market's existing setting is never reused: the setting is sent before every order,
then read back.

THE LEVERAGE is the smallest whole leverage whose initial margin the account's free margin covers,
keeping 2 % of the free margin (`HEADROOM`) for the entry's fee and the price moving before the fill.
None fits even at the contract's maximum: no trade.

THE SAFETY DISTANCE, measurable: `|stop − liquidation| ≥ |entry − stop|`, the liquidation beyond the
stop on the losing side — under a long's stop, above a short's. Checked before the order on the
estimate below, at the order's limit; and on the position really filled, on the liquidation price
Hyperliquid reports. An entry without it is refused; a position without it is closed.

THE ESTIMATE is Hyperliquid's published isolated liquidation formula (docs, « Liquidations »),
without funding or fees:

    liq = price − side × margin_available / size / (1 − l × side)

side 1 for a long, −1 for a short; `margin_available` the isolated margin less the maintenance
margin; `l = 1 / maintenance leverage`, the maintenance margin being half the initial margin at the
contract's max leverage: `l = 1 / (2 × max_leverage)`. With the initial margin `price × size / L`
and the maintenance margin `price × size × l`, `margin_available / size = price × (1/L − l)`:

    a long:  liq = price × (1 − 1/L) / (1 − l)      (0 at 1×: no liquidation above zero)
    a short: liq = price × (1 + 1/L) / (1 + l)

Pure: the trader passes what it read and its two Testnet verbs (`isolate`).
"""
from __future__ import annotations

import math
from decimal import Decimal

D = Decimal
#: The share of the free margin an entry may use — 2 % is kept for the entry's fee and the move
#: before the fill.
HEADROOM = D("0.98")
#: |stop − liquidation| ≥ SAFETY × |entry − stop|
SAFETY = D(1)
ISOLATED = "isolated"


def leverage(notional, free, max_leverage) -> "int | None":
    """The smallest whole leverage with `notional / L ≤ free × HEADROOM`, or None when even the
    contract's max leverage does not fit (or nothing is free, or the maximum is unread)."""
    notional, room = D(str(notional)), D(str(free)) * HEADROOM
    top = int(max_leverage or 0)
    if room <= 0 or notional <= 0 or top < 1:
        return None
    lev = max(1, math.ceil(notional / room))
    return lev if lev <= top else None


def liquidation(entry, lev: int, max_leverage: int, *, short: bool = False) -> Decimal:
    """The estimated liquidation price of an isolated position opened at `entry`."""
    l = D(1) / (2 * D(int(max_leverage)))
    entry, inv = D(str(entry)), D(1) / D(int(lev))
    if short:
        return entry * (1 + inv) / (1 + l)
    return max(D(0), entry * (1 - inv) / (1 - l))


def too_close(entry, stop, liq, *, short: bool = False) -> "str | None":
    """Why the liquidation is too close to the stop, or None when the safety distance holds."""
    entry, stop, liq = D(str(entry)), D(str(stop)), D(str(liq))
    side = -1 if short else 1
    room, need = (stop - liq) * side, SAFETY * (entry - stop) * side
    if room >= need:
        return None
    where = (f"{_pct(room, entry)} {'above' if short else 'under'} the stop {_px(stop)}" if room > 0
             else f"at or {'under' if short else 'above'} the stop {_px(stop)}")
    return (f"the liquidation {_px(liq)} is {where}, less than the stop's own "
            f"{_pct(abs(entry - stop), entry)} from the entry {_px(entry)}")


def isolate(*, coin: str, notional, limit, stop, short: bool, free, max_leverage,
            set_leverage, read_leverage, confirmed=None) -> "tuple[dict | None, str]":
    """BEFORE THE ORDER: the leverage, the estimate at the order's limit and its safety distance,
    then the setting sent (`set_leverage(coin, lev)`, isolated) and READ BACK
    (`read_leverage(coin) -> (mode, value)`). `(facts, "")` when the order may leave, else
    `(None, why)` — nothing is set when the rules refuse, no order without the read-back. `confirmed`: the
    leverage the confirmed quote showed — another one now is refused, never set (shown = sent, 2026-10-13)."""
    notional, free = D(str(notional)), D(str(free))
    lev = leverage(notional, free, max_leverage)
    if lev is None:
        return None, (f"the free margin ${free:.2f} does not cover the ${notional:.2f} position even "
                      f"at the contract's {int(max_leverage or 0)}× maximum, 2 % kept")
    if confirmed is not None and lev != int(confirmed):
        return None, f"the leverage is now {lev}× isolated, not {int(confirmed)}×"
    liq = liquidation(limit, lev, max_leverage, short=short)
    why = too_close(limit, stop, liq, short=short)
    if why:
        return None, f"{why}, at {lev}× isolated"
    try:
        res = set_leverage(coin, lev) or {}
    except Exception as exc:                            # noqa: BLE001 — the read back decides
        res = {"why": type(exc).__name__}
    try:
        kind, value = read_leverage(coin)
        value = int(value)
    except Exception as exc:                            # noqa: BLE001
        return None, (f"isolated margin at {lev}× not confirmed: the setting could not be read "
                      f"back ({type(exc).__name__})")
    if (kind, value) != (ISOLATED, lev):
        said = f"; {res['why']}" if res.get("why") else ""
        return None, f"isolated margin at {lev}× not confirmed by Testnet: it reads {kind} {value}×{said}"
    return {"mode": ISOLATED, "leverage": lev, "liquidation": liq, "free": free,
            "notional": notional}, ""


def position_fault(position: dict, *, stop, short: bool = False) -> "str | None":
    """AFTER THE FILL, on a position as `clearinghouseState` states it: why it must be closed (cross
    margin, or the liquidation Hyperliquid reports too close to the stop), or None when it holds.
    Raises (KeyError, ValueError…) when it cannot be judged — read again, never assumed safe: a
    long without a liquidation price has none above zero; a short always has one."""
    kind = position["leverage"]["type"]
    if kind != ISOLATED:
        return f"the position is in {kind} margin, not isolated"
    liq = position.get("liquidationPx")
    if liq is None:
        if short:
            raise ValueError("a short's liquidation price is not reported")
        #: only a long at 1× has no liquidation above zero (review of #894): above it, read again
        if int(position["leverage"].get("value") or 0) > 1:
            raise ValueError(f"a long at {position['leverage']['value']}× has a liquidation price; it is not reported")
        return None
    return too_close(D(str(position["entryPx"])), stop, liq, short=short)


def _px(x) -> str:
    """A price at six significant digits, as the exchange shows one."""
    return f"{D(f'{D(str(x)):.6g}').normalize():f}"


def _pct(x, of) -> str:
    return f"{(D(str(x)) / D(str(of)) * 100).quantize(D('0.1'))} %"
