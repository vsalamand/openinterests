"""THE CLOSED HOUR'S READINGS (technical design AD-3, AD-15): for a market with an event, the asset page's own row,
computed by spotting at the run's instant with the page's functions (`markets_facts.reading`, `markets_reading`,
`facts_of`, then `columns.facts` on the latest capture and its window bases, as the asset page builds it), and the
words of the alert's own readings that are not usual (`market_data.alert_readings`). Its rows are written to
`<root>/spotting/facts.json`, which the asset page reads when they are newer than the facts pass's."""
from __future__ import annotations

from decimal import Decimal

from openinterests.spotting import store
from openinterests.spotting.detect import FUNDING_FLIP

#: AN EVENT'S WINDOW: the hour of its close; 24 hours for a funding flip (epic PRD, « Spot share », « Readings »)
WINDOW = {FUNDING_FLIP: "24h"}
#: A ROW KEPT IN `facts.json` AS LONG AS THE PAGE WOULD READ IT (`columns.FACTS_FRESH_MS`)
KEPT_MS = 2 * 3_600_000


def window(kind: str) -> str:
    """THE EVENT'S OWN WINDOW: the closed hour, 24 hours for a funding flip. Spot agreement is judged on it (`spot`,
    `detect.agrees`), whatever the style (framing 99-pre-order-review-s5, decision 7)."""
    return WINDOW.get(kind, "1h")


def readings_window(kind: str, style: "str | None" = None) -> str:
    """THE WINDOW AN ALERT'S READINGS ARE READ ON (epic-pre-order-review S5, PO-OQ-3; framing 99-pre-order-review-s5,
    validated by Vincent on 2026-12-20): the window the asset page opens on and the review reads, the account's style's
    `move` (`horizon.WINDOWS`): 24 hours on Swing (also while not set), the closed hour on Intraday. A funding flip
    keeps its 24 hours whatever the style: its mean is a 24-hour mean."""
    from openinterests.market import horizon
    if kind in WINDOW:
        return WINDOW[kind]
    return horizon.WINDOWS[style if style in horizon.STYLES else horizon.DEFAULT_STYLE]["move"]


def reading_windows(kind: str) -> list:
    """Every window an event's readings may be asked on, one per style that reads it differently."""
    from openinterests.market import horizon
    return sorted({readings_window(kind, s) for s in horizon.STYLES})


def merged(root, coin: str, *, now_ms: int, capture: dict, read, daily_read, spot_rows=None, perps_rows=None,
           markets_spot_rows=None, coinbase_rows=None) -> tuple:
    """`(facts, row)`: the facts pass's values of `coin` at `now_ms`, and the asset page's merged row of them."""
    from openinterests.app import columns
    from openinterests.market import binance
    from openinterests.market import markets_facts as mf
    r, perps = mf.reading(root, coin, now_ms=now_ms, read=read, daily_read=daily_read,
                          spot_rows=spot_rows or binance.spot_rows, perps_rows=perps_rows, renew=False,
                          writer="spotting")
    spot_kept = mf.spot_daily_kept(root, markets_spot_rows or binance.facts_spot_rows)
    got, _why = mf.facts_of(mf.markets_reading(r, coin, spot_kept, now_ms=now_ms), perps,
                            (coinbase_rows or mf.coinbase_hours)(coin))
    row = columns.facts(capture, columns.bases(root, capture), {"markets": {coin: got}, "at": {coin: now_ms}},
                        now_ms=now_ms).get(coin) or {}
    return got, row


def spot(facts: dict, kind: str) -> "dict | None":
    """The event window's spot flow (`spot.flow`'s venue rule, as the facts pass computed it), or None unread; with
    `floor_volume_usd`, the volume the CVD Spot tile judges its floor on (`readings.spot_pressure`): Binance spot's,
    Coinbase's on a market Coinbase alone reads, None unread."""
    w = window(kind)
    try:
        delta, volume = facts["spot_cvd"][w], facts["spot_cvd_volume"][w]
    except (KeyError, TypeError):
        return None
    volume = Decimal(str(volume))
    share = Decimal(str(delta)) / volume * 100 if volume else None
    venues = (facts.get("spot_cvd_source") or {}).get(w)
    floor_volume = (facts.get("volume_spot") or {}).get(w)
    if floor_volume is None and venues == "Coinbase":
        floor_volume = volume
    return {"delta_usd": str(delta), "volume_usd": str(volume), "share": None if share is None else str(share),
            "venues": venues, "floor_volume_usd": None if floor_volume is None else str(floor_volume)}


def readings(row: dict, kind: str, at: "str | None" = None) -> list:
    """The words of the alert's readings not usual on the row (`market_data.alert_readings`), at `at` (the event's own window unless
    said: `readings_window`), the funding tile left out of a funding flip's own event."""
    from openinterests.app import market_data
    return market_data.alert_readings(row, at or window(kind), funding=kind != FUNDING_FLIP)


def keep(root, rows: dict, *, now_ms: int) -> None:
    """`rows` (`{coin: (facts, t_ms)}`) written into `facts.json` beside the rows still fresh; older ones dropped."""
    from openinterests.app import columns
    import json
    from pathlib import Path
    try:
        doc = json.loads(Path(root).joinpath(*columns.CLOSED_HOURS).read_text())
    except (OSError, ValueError):
        doc = {}
    markets, at = dict((doc or {}).get("markets") or {}), dict((doc or {}).get("at") or {})
    for coin, (got, t) in rows.items():
        markets[coin], at[coin] = got, int(t)
    fresh = {c for c, t in at.items() if now_ms - int(t) <= KEPT_MS and c in markets}
    store.replace(root, "facts.json", {"markets": {c: markets[c] for c in fresh}, "at": {c: at[c] for c in fresh}})
