"""REFERENCE FEES OF A PLAN — Momentum Breakout Swing, mandate §3 (Vincent,
2026-09-30).

The reference plan is entered and exited once each at the TAKER rate, never
a maker rate, and never an account's personal discounts: the first market's
tier-0 taker, 0.045 %, is the convention. A contract of a deployed market
whose fees differ gets the rate of Hyperliquid's official formula
(docs, trading/fees, `feeRates`), from its public `deployerFeeScale` and
`growthMode`:

    scaleIfHip3 = deployerFeeScale + 1 if deployerFeeScale < 1, else deployerFeeScale × 2
    growthModeScale = 0.1 in growth mode, else 1

The same formula also scales the taker by an aligned-quote factor when the
market's collateral is an « aligned quote token ». Hyperliquid's public API
does not publish that status (`alignedQuoteTokenInfo` answers 422 for every
token, `spotMeta` carries no flag), so a deployed contract's reference fee
is NOT CONFIRMED: its R is shown provisional, never final. The fees really
paid on an executed trade are a different measure, read from its fills.
"""
from __future__ import annotations

from decimal import Decimal

from openinterests.market.capture import FIRST, market_of

BASE_TAKER = Decimal("0.00045")
UNCONFIRMED = ("reference fee not confirmed: whether the market's collateral is an aligned "
               "quote token, which changes Hyperliquid's official rate, is not published by "
               "its public API")


def reference_fee(contract: str, params: dict) -> dict:
    """{taker_rate, basis, confirmed} of a contract, frozen on its plan."""
    if market_of(contract) == FIRST:
        return {"taker_rate": str(BASE_TAKER), "basis": "first market: taker 0.045 %",
                "confirmed": True}
    scale = params.get("deployer_fee_scale")
    if scale is None:
        return {"taker_rate": str(BASE_TAKER),
                "basis": "deployer fee scale not published: first market's taker 0.045 %",
                "confirmed": False}
    s = Decimal(str(scale))
    hip3 = s + 1 if s < 1 else s * 2
    growth = Decimal("0.1") if params.get("growth_mode") else Decimal(1)
    rate = BASE_TAKER * hip3 * growth
    basis = (f"deployer fee scale {scale} (×{hip3.normalize()})"
             + (", growth mode (×0.1)" if params.get("growth_mode") else "")
             + ": taker " + f"{(rate * 100).normalize()} %")
    return {"taker_rate": str(rate.normalize()), "basis": basis, "confirmed": False}
