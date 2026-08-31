"""Load the étape-A archives. Read-only; the research pipeline can never
write candles. The holdout lock (V5.2 §8) is temporal here — windows are
enforced by `stats.window`, and the E-step runner refuses to read past the
frozen dates; there is no separate holdout directory because the substrate
is one immutable archive keyed by time."""
from __future__ import annotations

import gzip
import json
from pathlib import Path

HL = Path(__file__).resolve().parents[4] / "data" / "hl"


def load_candles(interval: str) -> dict:
    """{coin: [bar, ...] sorted by t} — bar keys: t(sec), o,h,l,c,v (floats)."""
    out: dict = {}
    with gzip.open(HL / f"candles_{interval}.jsonl.gz", "rt", encoding="utf-8") as fh:
        for ln in fh:
            r = json.loads(ln)
            out.setdefault(r["coin"], []).append(
                {"t": r["t"], "o": float(r["o"]), "h": float(r["h"]),
                 "l": float(r["l"]), "c": float(r["c"]), "v": float(r["v"])})
    for rows in out.values():
        rows.sort(key=lambda r: r["t"])
    return out


def load_funding() -> dict:
    """{coin: {hour_ts: rate}} — hourly realized funding, may be partial."""
    out: dict = {}
    p = HL / "funding.jsonl.gz"
    if not p.exists():
        return out
    with gzip.open(p, "rt", encoding="utf-8") as fh:
        for ln in fh:
            r = json.loads(ln)
            out.setdefault(r["coin"], {})[r["t"]] = float(r["rate"])
    return out
