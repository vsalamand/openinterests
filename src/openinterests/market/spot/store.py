"""ONE STORE FOR THE SPOT MEASURES (swing product mandate, lot 5).

    <root>/<venue>/<period>/<market>.jsonl.gz       the measures and the gaps, append-only
    <root>/<venue>/<period>/<market>.cursor.json    the next candle to read (resumable)

`<root>` is `$OI_SPOT_DIR`, `/var/lib/openinterests/spot` in production. One JSON line per record:

- a MEASURE: venue, market, period, open and close instants (UTC ms; the close is open + period,
  the instant every venue and Hyperliquid share), base volume, quote volume, taker buy and taker sell
  in base units and in quote units (None when the venue's candle carries no side), trade count;
- a GAP: the candles opening in [from, to) that the venue did not serve, and why. A gap is recorded,
  never filled; no measure stands in for it.

A measure whose close is after the instant it is written is refused: no measure on an unclosed candle.
"""
from __future__ import annotations

import gzip
import json
from pathlib import Path

DEFAULT_ROOT = Path("/var/lib/openinterests/spot")
PERIODS = {"1h": 3_600_000, "4h": 14_400_000, "1d": 86_400_000}
FIELDS = ("volume", "quote_volume", "taker_buy", "taker_sell", "taker_buy_quote", "taker_sell_quote", "trades")


class Unclosed(ValueError):
    """A measure on a candle not closed at the instant it is written."""


def measure(venue: str, market: str, period: str, open_ms: int, **values) -> dict:
    out = {"venue": venue, "market": market, "period": period, "open_ms": open_ms,
           "close_ms": open_ms + PERIODS[period]}
    out.update({f: values.get(f) for f in FIELDS})
    return out


def gap(venue: str, market: str, period: str, from_ms: int, to_ms: int, why: str) -> dict:
    return {"venue": venue, "market": market, "period": period, "gap_from_ms": from_ms, "gap_to_ms": to_ms,
            "why": why}


def _path(root, venue: str, period: str, market: str, suffix: str) -> Path:
    return Path(root) / venue / period / f"{market}{suffix}"


def assemble(venue: str, market: str, period: str, served: dict, *, start_ms: int, now_ms: int,
             why: str) -> "tuple[list, int | None]":
    """(records, next open) of the candles a venue served, `{open_ms: values}`, from `start_ms`: the
    closed ones as measures, every hole between two served candles as a gap. A candle not yet closed
    at `now_ms` is dropped; the missing candles after the last served one are not a gap yet — the
    next read starts there."""
    step = PERIODS[period]
    opens = sorted(t for t in served if t >= start_ms and t + step <= now_ms)
    records, expected = [], start_ms
    for t in opens:
        if t > expected:
            records.append(gap(venue, market, period, expected, t, why))
        records.append(measure(venue, market, period, t, **served[t]))
        expected = t + step
    return records, (expected if opens else None)


def append(root, records: list, *, now_ms: int) -> int:
    """Append records to their series; refuse the whole batch if one measure is not closed by `now_ms`."""
    for r in records:
        if "close_ms" in r and r["close_ms"] > now_ms:
            raise Unclosed(f"{r['venue']} {r['market']} {r['period']} candle of {r['open_ms']} closes at "
                           f"{r['close_ms']}, after {now_ms}: no measure on an unclosed candle")
    series: dict = {}
    for r in records:
        series.setdefault((r["venue"], r["period"], r["market"]), []).append(r)
    for (venue, period, market), rows in series.items():
        path = _path(root, venue, period, market, ".jsonl.gz")
        path.parent.mkdir(parents=True, exist_ok=True)
        with gzip.open(path, "at", encoding="utf-8") as f:
            f.writelines(json.dumps(r, separators=(",", ":")) + "\n" for r in rows)
    return len(records)


def read(root, venue: str, period: str, market: str) -> "tuple[dict, list]":
    """({open_ms: measure}, [gap]) of a series; a candle written twice (a run interrupted between its
    write and its cursor) is read once."""
    path = _path(root, venue, period, market, ".jsonl.gz")
    measures, gaps = {}, []
    if path.exists():
        with gzip.open(path, "rt", encoding="utf-8") as f:
            for line in f:
                r = json.loads(line)
                if "gap_from_ms" in r:
                    if r not in gaps:
                        gaps.append(r)
                else:
                    measures[r["open_ms"]] = r
    return measures, gaps


def cursor(root, venue: str, period: str, market: str) -> "dict | None":
    path = _path(root, venue, period, market, ".cursor.json")
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def set_cursor(root, venue: str, period: str, market: str, state: dict) -> None:
    path = _path(root, venue, period, market, ".cursor.json")
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, separators=(",", ":")), encoding="utf-8")
    tmp.replace(path)
