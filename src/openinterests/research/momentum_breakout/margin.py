"""ISOLATED MARGIN FOR EVERY NEW POSITION (Vincent, 2026-10-08).

Every new position is opened in isolated margin, never cross: its loss is
bounded by the margin given to it, and its liquidation does not touch the
rest of the account. Positions already open are not converted.

THE LEVERAGE is the smallest whole leverage whose initial margin the
account's free margin covers — the least leverage, the farthest
liquidation. A little of the free margin is kept aside (`HEADROOM`) for the
entry's fee and the price moving between the read and the fill.

THE SAFETY DISTANCE, measurable: the estimated liquidation must sit at
least as far below the stop as the stop sits below the entry —
`stop − liquidation ≥ entry − stop`, that is, the liquidation at least twice
the stop's distance below the entry. It is checked before the order on the
estimate, and on the position really filled on the liquidation price
Hyperliquid reports; an entry without it is refused, a position without it
is closed.

THE ESTIMATE is Hyperliquid's published formula for an isolated long,
without funding or fees (docs, « Liquidations »):
    liq = price − margin_available / size / (1 − l)
    margin_available = isolated_margin − maintenance_margin
    l = 1 / maintenance_leverage, the maintenance margin being half the
    initial margin at the asset's max leverage (l = 1 / (2 × max_leverage)).
With the initial margin `price × size / L` and the maintenance margin
`price × size × l`:
    liq = price − (price/L − price × l) / (1 − l) = price × (1 − 1/L) / (1 − l).
At 1× the estimate is 0: no liquidation above zero.
"""
from __future__ import annotations

import math
from decimal import Decimal

D = Decimal
#: The share of the free margin an entry may use — the rest covers the entry's
#: fee and the price moving between the read and the fill.
HEADROOM = D("0.98")
#: stop − liquidation ≥ SAFETY × (entry − stop)
SAFETY = D(1)


def leverage(notional, free, max_leverage: int) -> "int | None":
    """The smallest whole leverage with `notional / L ≤ free × HEADROOM`, or
    None when even the asset's max leverage does not fit (or nothing is free)."""
    notional, room = D(str(notional)), D(str(free)) * HEADROOM
    if room <= 0 or notional <= 0:
        return None
    lev = max(1, math.ceil(notional / room))
    return lev if lev <= int(max_leverage) else None


def liquidation(entry, lev: int, max_leverage: int) -> Decimal:
    """The estimated liquidation price of an isolated long opened at `entry`."""
    l = D(1) / (2 * D(int(max_leverage)))
    return max(D(0), D(str(entry)) * (1 - D(1) / D(int(lev))) / (1 - l))


def too_close(entry, stop, liq) -> "str | None":
    """Why the liquidation is too close to the stop, or None when the safety
    distance holds."""
    entry, stop, liq = D(str(entry)), D(str(stop)), D(str(liq))
    room, need = stop - liq, SAFETY * (entry - stop)
    if room >= need:
        return None
    where = (f"{_pct(room, entry)} under the stop {_px(stop)}" if room > 0 else
             f"at or above the stop {_px(stop)}")
    return (f"the liquidation {_px(liq)} is {where}, less than the stop's own "
            f"{_pct(entry - stop, entry)} under the entry {_px(entry)}")


def _px(x) -> str:
    """A price at six significant digits, as the exchange shows one."""
    return f"{D(f'{D(str(x)):.6g}').normalize():f}"


def _pct(x, of) -> str:
    return f"{(D(str(x)) / D(str(of)) * 100).quantize(D('0.1'))} %"
