"""THE TAKER RATE OF A DEPLOYED HYPERLIQUID MARKET — Hyperliquid's official formula (docs, trading/fees, `feeRates`),
pure, in one place: the product's reference fee of a plan (`orders/fees.py`) and the trading systems' theoretical
results (`ideas/rdt_swing.py`; 03 M9: « les frais sont ceux du marché ») both read it here, so that neither copies it
and a system's computation never imports an order module.

    scaleIfHip3 = deployerFeeScale + 1 if deployerFeeScale < 1, else deployerFeeScale × 2
    growthModeScale = 0.1 in growth mode, else 1
    taker = base taker × scaleIfHip3 × growthModeScale

`deployerFeeScale` and `growthMode` are public per market. The same formula also scales the taker by an aligned-quote
factor that Hyperliquid's public API does not publish (`orders/fees.UNCONFIRMED`): a rate computed here for a deployed
market is never confirmed. No clock, no file, no network.
"""
from __future__ import annotations

from decimal import Decimal

GROWTH_MODE_SCALE = Decimal("0.1")


def hip3_scale(deployer_fee_scale) -> Decimal:
    """`scaleIfHip3`: the deployer's share added to the base fee."""
    s = Decimal(str(deployer_fee_scale))
    return s + 1 if s < 1 else s * 2


def deployed_taker(base, deployer_fee_scale, growth_mode: bool) -> Decimal:
    """The taker rate of a deployed market: the base taker × `scaleIfHip3` × `growthModeScale`."""
    growth = GROWTH_MODE_SCALE if growth_mode else Decimal(1)
    return Decimal(str(base)) * hip3_scale(deployer_fee_scale) * growth
