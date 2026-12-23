"""THE FIGURES AS SHOWN — Markets' and Data's one rounding (lot 2, fifth review: « one rule for every threshold »): every
threshold of Markets and Data judges the figure the trader reads, rounded as `columns.value_text` and Data's detail
round it — « 2.0× » is 2×, « +2.0% » is 2 %, « $1.0M » is a million.

Moved here from `app/columns.py`, which imports them back unchanged, so that Data's questions (`market/readings.py`)
run without the app's page module — the market reading of Trading Intelligence (lot 1, `market/market_reading.py`)
reads them on a machine pass that loads no order, account or page code. Pure: no file, no network, no clock."""
from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

D = Decimal

#: THE MEASURES IN DOLLARS: shown to a tenth of their thousand, million or billion
MONEY = ("oi", "volume", "volume_usd", "volume_spot", "spot_cvd", "cvd_perps")
#: FUNDING'S RATE PER HOUR OR PER 8 HOURS, FOUR DECIMALS (lot 2, sixth review): as Data's detail writes it (« 0.0050%/h »)
#: — never « 0.0% »; per year, the APR's one
RATE_UNITS = ("%/h", "%/8h")


#: THE SHARE HELD LONG BY A GROUP OF ACCOUNTS (framing 110), `{metric: oi_levels.GROUPS' name}`
HELD = {"top_long": "top", "whales_long": "whales", "retail_long": "retail"}


def as_shown(metric: str, x, window: "str | None" = None) -> "Decimal | None":
    if x is None:
        return None
    x = D(str(x))
    if metric == "funding":
        return x.quantize(D("0.0001") if window in RATE_UNITS else D("0.1"))
    if metric in HELD:
        return x.quantize(D("1"), ROUND_HALF_UP)
    if metric == "volume_x":
        return x.quantize(D("0.1") if abs(x) < 100 else D("1"))
    if metric in MONEY:
        for size in (D(10) ** 9, D(10) ** 6, D(10) ** 3):
            if abs(x) >= size:
                return (x / size).quantize(D("0.1")) * size
        return x.quantize(D("1"))
    q = x.quantize(D("0.1"))
    #: A SMALL CHANGE KEEPS ITS SIGN as `value_text` writes it (« +0.04% »), two decimals; under 0.005 % it is 0.00 %, no
    #: direction anywhere (sixth review)
    return x.quantize(D("0.01")) if q == 0 and x != 0 and metric not in ("rsi", "adx") else q


def pct(x, places="0.1") -> str:
    """« 7.8% », « −13.1% »: the minus spelled, no space before % (Vincent, 2026-11-02)."""
    q = D(str(x)).quantize(D(places))
    return ("−" if q < 0 else "") + f"{abs(q)}%"


def side_text(x) -> str:
    """« Shorts 63% », « Longs 69% », « Even »: a group's side, from the share it holds long."""
    q = as_shown("top_long", x)
    return "Even" if q == 50 else f"Longs {q}%" if q > 50 else f"Shorts {100 - q}%"


def ratio_text(x) -> str:
    """« 1.4× », « 434× »: a ratio (Volume ×), one decimal under 100 — its figure as shown."""
    return f"{as_shown('volume_x', x)}×"


def change(now, before) -> "Decimal | None":
    """A CHANGE IN PERCENT, Markets' (the open interest against its capture a window earlier): None when either is not
    read or the base is not positive — never zero."""
    return None if now is None or before is None or before <= 0 else (now / before - 1) * 100
