"""THE HOME'S SCENES (framing 90, lot 4): Markets' facts of a real capture (`tests/fixtures/market_reading/real-capture-
2026-11-30`, 357 markets) and the open interest's hours written as the capture writes them (`market/home_oi.py`'s files,
read by its own `window`), shared by the Home's tests and its captures.

The six states keep the names the screens' registry pins (`tests/fixtures/ux/SURFACES.json`, Vincent's to change), the
capture from 2026-12-01 00:00 UTC as served, after Ironflow's history cut at 2026-07-31 20:00 (`HISTORY_CUT`):
- « several »: nine days of capture, the capture current; « one », thirty hours; « watching », four days (no 7d change);
- « none »: nothing kept, no capture; « out »: nine days kept, no capture read; « stale »: the capture 2 h 18 min old —
  « Data delayed », every figure's place blurred."""
from __future__ import annotations

import contextlib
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
HISTORY = {"none": 0, "one": 30, "several": 9 * 24, "out": 9 * 24, "stale": 9 * 24, "watching": 4 * 24}
#: THE SCENES' CAPTURE STARTS AS THE SERVED PRODUCT'S: 2026-12-01 00:00 UTC
CAPTURE_START = 1_796_083_200_000
#: THE HISTORY THE SCENES READ, CUT AT A FIXED HOUR (2026-07-31 20:00 UTC, Ironflow's last on 2026-12-09)
HISTORY_CUT = 1_785_528_000_000


#: EACH MARKET'S PERIOD HIGHS AND LOWS AT THE CAPTURE (framing 93-markets-levels): `markets_facts.period_levels_of` on
#: Hyperliquid's daily candles of the 70 markets the mock-ups read (bmad/design-direction-home-swing/mockups/data/levels),
#: the split cut as the facts pass cuts it — the capture predates the pass that writes them
LEVELS = HERE / "fixtures" / "market_reading" / "period-levels-2026-11-30.json"


def real():
    """`(capture, bases, facts document)` of the real capture, its markets' period levels added."""
    doc = json.loads(gzip.decompress(REAL.read_bytes()))
    day = doc["capture"]["t_ms"] - doc["capture"]["t_ms"] % 86_400_000
    for coin, got in json.loads(LEVELS.read_text()).items():
        doc["facts"]["markets"].setdefault(coin, {}).update(got, period_of={"": str(day)})
    #: XYZ:SNDK'S DAILY ATR, READ ACROSS ITS 8-FOR-1 SPLIT OF 2026-11-20 by the pass of the capture, which predates the cut
    #: (framing 84): 82 % of its price; the pass since reads its series from after the split, 10 days short of an ATR 14
    for coin in ("xyz:SNDK", "io:SNDK"):
        ((doc["facts"]["markets"].get(coin) or {}).get("atr") or {}).pop("1D", None)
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


def cut(path: Path) -> Path:
    """The repository's history file (`home_oi.HISTORY`, module default) written to `path` up to `HISTORY_CUT`."""
    from openinterests.market import home_oi
    source = Path(home_oi.__file__).with_name("home_oi_history.csv")
    lines = source.read_text().splitlines(keepends=True)
    path.write_text("".join(x for x in lines if not x[:1].isdigit() or int(x.split(",", 1)[0]) <= HISTORY_CUT))
    return path


@contextlib.contextmanager
def history(on: bool = True):
    """`home_oi.HISTORY` for a scene: the repository's file cut at `HISTORY_CUT`, or none (`on` false), then restored."""
    from openinterests.market import home_oi
    was = home_oi.HISTORY
    with tempfile.TemporaryDirectory() as d:
        path = cut(Path(d) / "history.csv") if on else Path(d) / "none.csv"
        home_oi.HISTORY = path
        try:
            yield path
        finally:
            home_oi.HISTORY = was


def write_history(root, hours: int, last_ms: "int | None" = None) -> None:
    """The open interest's files as `home_oi` writes them: `hours` closed hours from `CAPTURE_START` (or up to
    `last_ms`), then the open hour, 33 minutes in."""
    from openinterests.market import home_oi
    root = Path(root)
    if not hours:
        return
    if last_ms is None:
        last_ms = CAPTURE_START + hours * H + 33 * 60_000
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


#: THE MARKETS THE SCENES' SCAN FOUND, in its order (framing 109-spotting, `build/LOT-1.md`)
SPOTTED = {"Crypto": ("ZEC", "HYPE", "SOL", "SUI", "ETH", "XRP", "BTC"),
           "TradFi": ("xyz:MU", "xyz:SILVER", "xyz:TSLA", "xyz:SNDK", "xyz:CL", "xyz:GOLD")}
#: A CARD'S FIVE READINGS: strong ones, an ordinary one, a minus, one without its z-score, one not read
STRIPS = ([("OI", "+4.2%", 4.3), ("Volume", "$312M", 6.1), ("CVD", "+$8.4M", 2.7), ("Funding APR", "+11.0%", 0.4), ("Longs opened", "+$22M", 2.2)],
          [("CVD spot", "−$1.9M", -3.4), ("OI", "−0.3%", -0.2), ("Volume", "$41.7M", 1.1), ("Funding APR", "−6.2%", -0.04), ("Shorts closed", None, None)],
          [("Volume", "$9.8M", 5.0), ("OI", "+0.6%", None), ("CVD", None, None), ("Funding APR", "+3.1%", 0.8), ("Longs closed", "−$1.2M", -2.1)])


def record(to_ms: int, **lists) -> dict:
    """THE SCAN'S RECORD as it writes it, `{class: coins}` in their order, the hours ending at `to_ms`, the third card's two
    hours before; one card in three without a level, one with an RSI divergence."""
    def row(i, coin):
        end = to_ms - (2 * H if i % 5 == 2 else 0)
        return {"coin": coin, "hour_from_ms": end - H, "hour_to_ms": end,
                "strip": [{"label": k, "value": v, "z": z, "strong": z is not None and abs(z) >= 2} for k, v, z in STRIPS[i % 3]],
                "level": None if i % 3 == 2 else {"words": ("Broke Prev week High", "Near Prev day Low")[i % 3], "price": ("1.02", "0.98")[i % 3]},
                "level_strong": i % 3 == 0, "rsi": "Bullish RSI divergence" if i % 3 == 1 else None}
    return {"v": 1, "close_ms": to_ms, "written_ms": to_ms + 90_000,
            "lists": {c: [row(i, x) for i, x in enumerate(lists.get(c, ()))] for c in ("Crypto", "TradFi")}}


def write_trending(root, doc: dict) -> None:
    from openinterests.app import home_page
    path = Path(root) / home_page.TRENDING
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc))


def write_marks(root, cap: dict, coins) -> None:
    """The last day's marks as `kept_series.marks` keeps them, one a quarter of an hour: a wave from the price a day ago to
    the capture's. The scenes' levels, written as a share of the price, are put on it."""
    from openinterests.app import home_page
    from openinterests.market import kept_series
    t, at = cap["t_ms"], {}
    for k in range(1, 96):
        at[t - DAY + k * 15 * 60_000] = {c: (lambda now, was: round((was + (now - was) * k / 96) * (1 + 0.006 * math.sin(k / (6 + i))), 8))(
            float(cap["ctx"][c][1]), float(cap["prev_day"][c])) for i, c in enumerate(coins)}
    path = Path(root) / kept_series.MARKS
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"at": at}))
    doc = json.loads((Path(root) / home_page.TRENDING).read_text())
    for r in (r for rows_ in doc["lists"].values() for r in rows_ if r["level"]):
        r["level"]["price"] = f'{float(r["level"]["price"]) * float(cap["ctx"][r["coin"]][1]):.5g}'
    write_trending(root, doc)


def window(state: str, w: str = "All", *, with_history: bool = True) -> dict:
    """A period of a scene's open interest (All by default), read by `home_oi.window` from its files."""
    from openinterests.market import home_oi
    with tempfile.TemporaryDirectory() as d, history(with_history):
        write_history(d, HISTORY[state])
        return home_oi.window(d, w)


def now_of(state: str) -> int:
    cap, _b, _f = real()
    return cap["t_ms"] + ((2 * 60 + 18) * 60_000 if state == "stale" else 60_000)


def page(state: str, *, with_history: bool = True, hours: "int | None" = None) -> str:
    """The Home of a scene, as the common pass renders it (`pages.home`), a minute after the capture — « stale »,
    2 h 18 min after it; « none » and « out » without a capture. `hours`: another length of capture than the
    state's (a test's own). The scan's record in every state but « none », the marks of the capture's last day."""
    from openinterests.app import pages
    cap, bases, facts = real()
    with tempfile.TemporaryDirectory() as d, history(with_history):
        write_history(d, HISTORY[state] if hours is None else hours)
        if state != "none":
            write_trending(d, record(cap["t_ms"] // H * H, **SPOTTED))
            write_marks(d, cap, [c for cs in SPOTTED.values() for c in cs])
        return pages.home(Path(d), None if state in ("none", "out") else cap, bases, facts, now_ms=now_of(state))
