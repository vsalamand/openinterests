"""THE HOME'S SCENES (framing 90, lot 4): Markets' facts of a real capture (`tests/fixtures/market_reading/real-capture-
2026-11-30`, 357 markets) and the open interest's hours written as the capture writes them (`market/home_oi.py`'s files,
read by its own `window`), shared by the Home's tests and its captures.

The six states keep the names the screens' registry pins (`tests/fixtures/ux/SURFACES.json`, Vincent's to change); what
each now shows (the capture's hours after Ironflow's history from May 2023, `home_oi.HISTORY`, lot 5: every period
offered while a capture is kept):
- « several »: the Home as served: nine days of capture, the capture current;
- « one »: thirty hours of capture (without the history, the periods from 7D greyed: `test_home_page`);
- « watching »: four hundred days of capture, the history before them, no gap;
- « none »: nothing kept yet, no capture — the cards « — », Markets « Data delayed »;
- « out »: nine days of history, no capture read — Markets « Data delayed », its cards « — »;
- « stale »: nine days of history, the capture 2 h 18 min old — the same, the chart still drawn."""
from __future__ import annotations

import gzip
import json
import math
import tempfile
from pathlib import Path

from openinterests.app import columns

HERE = Path(__file__).resolve().parent
REAL = HERE / "fixtures" / "market_reading" / "real-capture-2026-11-30.json.gz"
H = 3_600_000
DAY = 24 * H
STATES = ("none", "watching", "one", "several", "out", "stale")
#: HOURS OF HISTORY PER STATE (none: nothing kept)
HISTORY = {"none": 0, "one": 30, "several": 9 * 24, "out": 9 * 24, "stale": 9 * 24, "watching": 400 * 24}


def real():
    """`(capture, bases, facts document)` of the real capture."""
    doc = json.loads(gzip.decompress(REAL.read_bytes()))
    return doc["capture"], doc["bases"], doc["facts"]


def rows(now_ms=None):
    cap, bases, facts = real()
    return columns.facts(cap, bases, facts, now_ms=cap["t_ms"] if now_ms is None else now_ms)


def levels(k: int) -> tuple:
    """`(Total, Crypto, TradFi, BTC)` in dollars at the k-th hour: deterministic waves around the mock-ups' levels
    ($8.84B, 59.8 %, 40.2 %, 25.0 %); 7 M$ without a family in the Total only."""
    crypto = int(5.28e9 + 0.30e9 * math.sin(k / 9.0) + 0.08e9 * math.sin(k / 2.3))
    tradfi = int(3.56e9 + 0.12e9 * math.sin(k / 17.0))
    btc = int(2.21e9 + 0.10e9 * math.sin(k / 7.0))
    return crypto + tradfi + 7_000_000, crypto, tradfi, btc


def write_history(root, hours: int, last_ms: int) -> None:
    """The open interest's files as `home_oi` writes them: `hours` closed hours up to `last_ms`, then the open hour."""
    from openinterests.market import home_oi
    root = Path(root)
    if not hours:
        return
    first = last_ms // H * H - hours * H
    by_year: dict = {}
    for k in range(hours):
        t = first + k * H
        by_year.setdefault(home_oi._year(t), []).append(",".join(str(x) for x in (t, *levels(k))))
    for year, lines in by_year.items():
        path = home_oi._file(root, year)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("".join(x + "\n" for x in lines))
    (root / home_oi.NOW).write_text(json.dumps({"t_ms": last_ms, **dict(zip(home_oi.FAMILIES, levels(hours)))}))


def window(state: str, last_ms=None) -> dict:
    """The open interest's All period of a scene, read by `home_oi.window` from its files."""
    from openinterests.market import home_oi
    cap, _b, _f = real()
    with tempfile.TemporaryDirectory() as d:
        write_history(d, HISTORY[state], cap["t_ms"] if last_ms is None else last_ms)
        return home_oi.window(d, "All")


def now_of(state: str) -> int:
    cap, _b, _f = real()
    return cap["t_ms"] + ((2 * 60 + 18) * 60_000 if state == "stale" else 60_000)


def page(state: str) -> str:
    """The Home of a scene, as the common pass renders it (`pages.home`), a minute after the capture — « stale »,
    2 h 18 min after it; « none » and « out » without a capture."""
    from openinterests.app import pages
    cap, bases, facts = real()
    with tempfile.TemporaryDirectory() as d:
        write_history(d, HISTORY[state], cap["t_ms"])
        return pages.home(Path(d), None if state in ("none", "out") else cap, bases, facts, now_ms=now_of(state))
