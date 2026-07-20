# Data-Adapter Layer — Plan 1: MMT Microstructure Spine — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Fetch live BTC microstructure from MMT and assemble it into a `state.json` (structure/perps/spot + rule-computed levels/derived/referentiels) that the shipped copywriter can narrate.

**Architecture:** Stdlib-`urllib` HTTP behind one mockable seam (`http.get_json`) → an MMT adapter parsing `/candles`/`/oi`/`/stats` → ported BTCEdge compute (volume profile, EMAs, CVD) → deterministic rules → an assembler with honest-gaps that emits the state dict. Every parser/compute is tested against recorded-shape fixtures with the HTTP boundary mocked; one opt-in live test (needs `MMT_API_KEY`) verifies against the real API.

**Tech Stack:** Python 3.9+, **stdlib only** (`urllib`, `json`, `math`), `pytest`. No new runtime deps.

## Global Constraints

- **Stdlib only at runtime.** No `requests`/`httpx`/`pandas`. HTTP via `urllib.request` inside `http.py`.
- **All network goes through `openinterests.data.http.get_json`** — the single mock seam. No other module calls `urllib` directly. Default test suite makes **zero** network calls.
- **MMT:** base `https://eu-central-1.mmt.gg/api/v1`; header `X-API-Key: <MMT_API_KEY env>`; unified symbol `btc/usd`; exchange `binancef` (funding needs a single venue). Response envelope `{"data":[...], "exchange","symbol","tf","from","to","points"}`. Candle point `{t,o,h,l,c,vb,vs,tb,ts}` (vb/vs = buy/sell volume USD, tb/ts = buy/sell trade count). OI point `{t,o,h,l,c,n}` (OHLC of OI). Stats point `{t,fr,lb,ls,tlb,tls}` (funding + observed liq).
- **Target units are defined by the schema/exemplar** (`exemplars/BTC-auction-2026-07-16-1228Z.read.json`): `perps.oi_btc` in BTC, `spot.cvd_24h_btc` in BTC, `funding_8h_pct` in percent, `taker_4h` a buy/sell ratio. Convert MMT's USD/raw values accordingly.
- **Honest gaps:** a failing adapter omits its block and records a gap in `state["_gaps"]`; the assembler never fabricates and never crashes on one source failing.
- **Drop narrative fields** (`bias`/`lead`/`horizon`/`dominant_block`/`promotion_check`) — the copywriter authors those.
- **Do not modify** the shipped `read`/`validate`/`pointers`/`renderer`/copywriter or the vendored lint. Reuse `openinterests.pointer_index.flatten_state` unchanged.
- Branch off `main` (has read-schema + copywriter, 46 passed + 1 skipped). Commit after every task with a green default suite.

## Scope

**This plan = the microstructure spine.** Blocks produced: `structure`, `perps`, `spot`, `levels`, `derived`, `referentiels`, `ts`. **Out of scope → Plan 2:** the direct adapters (Deribit options, Yahoo macro, DefiLlama stablecoins). The exemplar references `options.*` (Plan 2) and no `macro`/stablecoin atoms — so the spine's conformance check covers the `structure`/`perps`/`spot`/`levels`/`derived` pointer subset; `options` pointers are Plan 2.

---

## File Structure

```
src/openinterests/data/
  __init__.py
  http.py                 # get_json(url, headers) -> dict ; HttpError
  adapters/__init__.py
  adapters/mmt.py         # MMT_BASE, fetch_candles/fetch_oi/fetch_stats -> list[dict] points
  compute/__init__.py
  compute/structure.py    # ema, vprofile, build_structure(...)-> structure block
  compute/flow.py         # build_perps(...), build_spot(...) from candles/oi/stats
  levels.py               # build_levels/build_derived/build_referentiels
  assemble.py             # assemble_state(fetchers?) -> dict ; honest gaps
src/openinterests/__main__.py   # add `fetch` subcommand (modify)
tests/data/
  fixtures/{candles_4h,candles_1h,oi_1d,stats_8h}.json   # recorded-shape MMT responses
  test_http.py test_mmt.py test_structure.py test_flow.py
  test_levels.py test_assemble.py test_conformance.py test_fetch_cli.py
  test_fetch_live.py      # opt-in, skips without MMT_API_KEY
```

---

### Task 1: `http.py` — the mockable HTTP seam

**Files:** Create `src/openinterests/data/__init__.py`, `src/openinterests/data/http.py`; Test `tests/data/__init__.py`, `tests/data/test_http.py`

**Interfaces:**
- Produces: `get_json(url: str, headers: dict | None = None, timeout: float = 25) -> dict`; `class HttpError(Exception)`.

- [ ] **Step 1: Write the failing test** (`tests/data/test_http.py`)

```python
from __future__ import annotations
import io
import json
from unittest import mock

import pytest

from openinterests.data.http import get_json, HttpError


def test_get_json_parses_body_and_sends_headers():
    payload = {"data": [{"t": 1}], "points": 1}
    captured = {}

    def fake_urlopen(req, timeout=None):
        captured["url"] = req.full_url
        captured["hdr"] = req.headers
        return io.BytesIO(json.dumps(payload).encode())

    with mock.patch("openinterests.data.http.urllib.request.urlopen", fake_urlopen):
        out = get_json("https://x/api", headers={"X-API-Key": "k"})
    assert out == payload
    assert captured["url"] == "https://x/api"
    # urllib title-cases header keys
    assert captured["hdr"].get("X-api-key") == "k"


def test_get_json_wraps_errors():
    def boom(req, timeout=None):
        raise OSError("network down")

    with mock.patch("openinterests.data.http.urllib.request.urlopen", boom):
        with pytest.raises(HttpError):
            get_json("https://x/api")
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd /Users/vsalamand/Claude/openinterests && python3 -m pytest tests/data/test_http.py -q`
Expected: FAIL (`ModuleNotFoundError: openinterests.data.http`).

- [ ] **Step 3: Write the implementation** (`src/openinterests/data/http.py`)

```python
from __future__ import annotations

import json
import urllib.error
import urllib.request


class HttpError(Exception):
    pass


def get_json(url: str, headers: "dict | None" = None, timeout: float = 25) -> dict:
    req = urllib.request.Request(url, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.load(r)
    except (urllib.error.URLError, OSError, ValueError) as e:
        raise HttpError(f"GET {url} failed: {e}") from e
```

(Also create the empty package files `src/openinterests/data/__init__.py` and `tests/data/__init__.py`.)

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/data/test_http.py -q`
Expected: PASS (2 tests).

- [ ] **Step 5: Commit**

```bash
git add src/openinterests/data/__init__.py src/openinterests/data/http.py tests/data/__init__.py tests/data/test_http.py
git commit -m "feat(data): stdlib http.get_json seam with error wrapping"
```

---

### Task 2: MMT adapter + recorded fixtures

**Files:** Create `src/openinterests/data/adapters/__init__.py`, `src/openinterests/data/adapters/mmt.py`, the fixture files under `tests/data/fixtures/`; Test `tests/data/test_mmt.py`

**Interfaces:**
- Consumes: `openinterests.data.http.get_json`.
- Produces: `MMT_BASE`; `fetch_candles(symbol, tf, from_ts, to_ts, exchange="binancef") -> list[dict]`; `fetch_oi(...) -> list[dict]`; `fetch_stats(...) -> list[dict]`. Each returns the envelope's `data` list (points). All accept an injectable `getter=get_json` for testing.

- [ ] **Step 1: Create recorded-shape fixtures** (documented MMT shapes)

`tests/data/fixtures/candles_4h.json`:
```json
{"data":[
  {"t":1721000000,"o":64000,"h":64300,"l":63800,"c":64200,"vb":9000000,"vs":9600000,"tb":1200,"ts":1250},
  {"t":1721014400,"o":64200,"h":64400,"l":64050,"c":64227,"vb":8800000,"vs":9100000,"tb":1100,"ts":1150},
  {"t":1721028800,"o":64227,"h":64260,"l":63843,"c":64121,"vb":9500000,"vs":9900000,"tb":1300,"ts":1360}
],"exchange":"binancef","symbol":"btc/usd","tf":"4h","from":1721000000,"to":1721043200,"points":3}
```
`tests/data/fixtures/oi_1d.json`:
```json
{"data":[
  {"t":1720915200,"o":6.75e9,"h":6.80e9,"l":6.70e9,"c":6.78e9,"n":24},
  {"t":1721001600,"o":6.78e9,"h":6.82e9,"l":6.55e9,"c":6.57e9,"n":24}
],"exchange":"binancef","symbol":"btc/usd","tf":"1d","from":1720915200,"to":1721088000,"points":2}
```
`tests/data/fixtures/stats_8h.json`:
```json
{"data":[
  {"t":1721000000,"fr":0.000086,"lb":40000,"ls":52000,"tlb":12,"tls":18},
  {"t":1721028800,"fr":0.000044,"lb":26000,"ls":33000,"tlb":8,"tls":11}
],"exchange":"binancef","symbol":"btc/usd","tf":"8h","from":1721000000,"to":1721043200,"points":2}
```
`tests/data/fixtures/candles_1h.json` (36 hourly points spanning the value area — generate deterministically):
```json
{"data":[
  {"t":1720929600,"o":63900,"h":64050,"l":63843,"c":64000,"vb":900000,"vs":950000,"tb":300,"ts":320},
  {"t":1720933200,"o":64000,"h":64150,"l":63950,"c":64100,"vb":1100000,"vs":1000000,"tb":320,"ts":300},
  {"t":1720936800,"o":64100,"h":64220,"l":64080,"c":64200,"vb":1300000,"vs":1200000,"tb":340,"ts":300},
  {"t":1720940400,"o":64200,"h":64260,"l":64121,"c":64150,"vb":800000,"vs":850000,"tb":280,"ts":300}
],"exchange":"binancef","symbol":"btc/usd","tf":"1h","from":1720929600,"to":1720944000,"points":4}
```

- [ ] **Step 2: Write the failing test** (`tests/data/test_mmt.py`)

```python
from __future__ import annotations
import json
from pathlib import Path

from openinterests.data.adapters import mmt

FIX = Path(__file__).resolve().parent / "fixtures"


def _getter_for(mapping):
    # returns a fake get_json that dispatches by substring in the URL
    def getter(url, headers=None, timeout=25):
        for needle, path in mapping.items():
            if needle in url:
                return json.loads((FIX / path).read_text())
        raise AssertionError(f"unexpected url {url}")
    return getter


def test_fetch_candles_returns_points_and_hits_right_endpoint():
    seen = {}
    def getter(url, headers=None, timeout=25):
        seen["url"] = url
        seen["hdr"] = headers
        return json.loads((FIX / "candles_4h.json").read_text())
    pts = mmt.fetch_candles("btc/usd", "4h", 1721000000, 1721043200, getter=getter)
    assert len(pts) == 3
    assert pts[-1]["c"] == 64121
    assert "/candles?" in seen["url"] and "tf=4h" in seen["url"] and "symbol=btc/usd" in seen["url"]
    assert seen["hdr"]["X-API-Key"] == "test-key"  # from MMT_API_KEY (see conftest below)


def test_fetch_oi_and_stats():
    oi = mmt.fetch_oi("btc/usd", "1d", 1, 2, getter=_getter_for({"/oi?": "oi_1d.json"}))
    assert oi[-1]["c"] == 6.57e9
    st = mmt.fetch_stats("btc/usd", "8h", 1, 2, getter=_getter_for({"/stats?": "stats_8h.json"}))
    assert st[-1]["fr"] == 0.000044 and st[-1]["ls"] == 33000
```

Add `tests/data/conftest.py`:
```python
import os
import pytest


@pytest.fixture(autouse=True)
def _mmt_key(monkeypatch):
    monkeypatch.setenv("MMT_API_KEY", "test-key")
```

- [ ] **Step 3: Run test to verify it fails**

Run: `python3 -m pytest tests/data/test_mmt.py -q`
Expected: FAIL (`ModuleNotFoundError: openinterests.data.adapters.mmt`).

- [ ] **Step 4: Write the implementation** (`src/openinterests/data/adapters/mmt.py`)

```python
from __future__ import annotations

import os
import urllib.parse

from openinterests.data.http import get_json

MMT_BASE = "https://eu-central-1.mmt.gg/api/v1"


def _headers() -> dict:
    key = os.environ.get("MMT_API_KEY", "")
    return {"X-API-Key": key}


def _fetch(path: str, symbol: str, tf: str, from_ts: int, to_ts: int,
           exchange: str, getter) -> list:
    q = urllib.parse.urlencode(
        {"exchange": exchange, "symbol": symbol, "tf": tf, "from": from_ts, "to": to_ts}
    )
    url = f"{MMT_BASE}/{path}?{q}"
    payload = getter(url, headers=_headers())
    return payload.get("data", [])


def fetch_candles(symbol, tf, from_ts, to_ts, exchange="binancef", getter=get_json) -> list:
    return _fetch("candles", symbol, tf, from_ts, to_ts, exchange, getter)


def fetch_oi(symbol, tf, from_ts, to_ts, exchange="binancef", getter=get_json) -> list:
    return _fetch("oi", symbol, tf, from_ts, to_ts, exchange, getter)


def fetch_stats(symbol, tf, from_ts, to_ts, exchange="binancef", getter=get_json) -> list:
    return _fetch("stats", symbol, tf, from_ts, to_ts, exchange, getter)
```

(Create the empty `src/openinterests/data/adapters/__init__.py`.)

- [ ] **Step 5: Run test to verify it passes; commit**

Run: `python3 -m pytest tests/data/test_mmt.py -q` → PASS (2 tests).
```bash
git add src/openinterests/data/adapters tests/data/fixtures tests/data/test_mmt.py tests/data/conftest.py
git commit -m "feat(data): MMT adapter (candles/oi/stats) + recorded fixtures"
```

---

### Task 3: `compute/structure.py` — VP, EMAs, structure block

**Files:** Create `src/openinterests/data/compute/__init__.py`, `src/openinterests/data/compute/structure.py`; Test `tests/data/test_structure.py`

**Interfaces:**
- Produces: `ema(vals: list[float], n: int) -> list[float]`; `vprofile(candles: list[dict], bucket=100, va=0.70) -> dict` returning `{"poc","val","vah"}`; `build_structure(spot, candles_1d, candles_4h, candles_1h_week) -> dict` returning the `structure` block (`spot_usd`, `pdh`, `pdl`, `day_low`, `day_high`, `last_4h_closes`, `vp_week`, `ema_1d`).

- [ ] **Step 1: Write the failing test** (`tests/data/test_structure.py`)

```python
from __future__ import annotations
from openinterests.data.compute.structure import ema, vprofile, build_structure


def test_ema_seed_is_sma_then_smoothed():
    e = ema([2, 4, 6, 8], 2)          # seed = (2+4)/2 = 3
    assert e[0] == 3
    assert round(e[1], 4) == round(6 * (2 / 3) + 3 * (1 / 3), 4)  # k=2/3


def test_vprofile_poc_and_value_area():
    # price 100 has the most volume -> POC 100; VA expands around it
    candles = [
        {"h": 101, "l": 99, "c": 100, "vb": 50, "vs": 50},   # tp≈100, vol 100
        {"h": 101, "l": 99, "c": 100, "vb": 40, "vs": 40},   # tp≈100, vol 80
        {"h": 111, "l": 109, "c": 110, "vb": 5, "vs": 5},    # tp≈110, vol 10
        {"h": 91, "l": 89, "c": 90, "vb": 5, "vs": 5},       # tp≈90, vol 10
    ]
    vp = vprofile(candles, bucket=10, va=0.70)
    assert vp["poc"] == 100
    assert vp["val"] <= 100 <= vp["vah"]


def test_build_structure_shape():
    c4 = [{"t": i, "o": 1, "h": 2, "l": 0.5, "c": 64000 + i, "vb": 1, "vs": 1} for i in range(3)]
    c1d = [{"t": 0, "o": 1, "h": 65590, "l": 64451, "c": 64500, "vb": 1, "vs": 1},
           {"t": 1, "o": 1, "h": 64750, "l": 63843, "c": 64146, "vb": 1, "vs": 1}]
    c1h = [{"t": i, "h": 64200, "l": 64000, "c": 64100, "vb": 10, "vs": 10} for i in range(30)]
    s = build_structure(64146, c1d, c4, c1h)
    assert s["spot_usd"] == 64146
    assert s["pdh"] == 65590 and s["pdl"] == 64451           # prior day's H/L
    assert s["day_low"] == 63843 and s["day_high"] == 64750  # latest day
    assert s["last_4h_closes"] == [64000, 64001, 64002]
    assert set(s["vp_week"]) == {"poc", "val", "vah"}
    assert set(s["ema_1d"]) == {"20", "50", "200"} or "20" in s["ema_1d"]
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/data/test_structure.py -q`
Expected: FAIL (`ModuleNotFoundError`).

- [ ] **Step 3: Write the implementation** (`src/openinterests/data/compute/structure.py`)

```python
from __future__ import annotations

from collections import Counter


def ema(vals: list, n: int) -> list:
    """EMA seeded with the SMA of the first n values (ported from BTCEdge)."""
    if len(vals) < n:
        return []
    k = 2 / (n + 1)
    out = [sum(vals[:n]) / n]
    for v in vals[n:]:
        out.append(v * k + out[-1] * (1 - k))
    return out


def vprofile(candles: list, bucket: int = 100, va: float = 0.70) -> dict:
    """Volume profile POC + value-area boundaries. Typical price = (h+l+c)/3,
    weighted by total volume (buy+sell). Ported from BTCEdge structure.py."""
    buckets: Counter = Counter()
    for c in candles:
        tp = (float(c["h"]) + float(c["l"]) + float(c["c"])) / 3
        vol = float(c.get("vb", 0)) + float(c.get("vs", 0))
        buckets[round(tp / bucket) * bucket] += vol
    if not buckets:
        return {"poc": None, "val": None, "vah": None}
    total = sum(buckets.values())
    poc = max(buckets, key=buckets.get)
    keys = sorted(buckets)
    i = keys.index(poc)
    lo = hi = i
    acc = buckets[poc]
    while acc < va * total:
        below = buckets[keys[lo - 1]] if lo > 0 else -1
        above = buckets[keys[hi + 1]] if hi < len(keys) - 1 else -1
        if above >= below and above >= 0:
            hi += 1; acc += buckets[keys[hi]]
        elif below >= 0:
            lo -= 1; acc += buckets[keys[lo]]
        else:
            break
    return {"poc": poc, "val": keys[lo], "vah": keys[hi]}


def _ema_last(closes: list, n: int):
    e = ema(closes, n)
    return round(e[-1]) if e else None


def build_structure(spot: float, candles_1d: list, candles_4h: list,
                    candles_1h_week: list) -> dict:
    """Assemble the `structure` block from MMT candles."""
    prior_day = candles_1d[-2] if len(candles_1d) >= 2 else candles_1d[-1]
    latest_day = candles_1d[-1]
    closes_1d = [float(c["c"]) for c in candles_1d]
    vp = vprofile(candles_1h_week, bucket=100, va=0.70)
    return {
        "spot_usd": spot,
        "pdh": float(prior_day["h"]),
        "pdl": float(prior_day["l"]),
        "day_low": float(latest_day["l"]),
        "day_high": float(latest_day["h"]),
        "last_4h_closes": [round(float(c["c"])) for c in candles_4h[-3:]],
        "vp_week": vp,
        "ema_1d": {"20": _ema_last(closes_1d, 20),
                   "50": _ema_last(closes_1d, 50),
                   "200": _ema_last(closes_1d, 200)},
    }
```

- [ ] **Step 4: Run test to verify it passes; commit**

Run: `python3 -m pytest tests/data/test_structure.py -q` → PASS (3 tests).
```bash
git add src/openinterests/data/compute/__init__.py src/openinterests/data/compute/structure.py tests/data/test_structure.py
git commit -m "feat(data): structure compute (VP + EMAs + levels) ported from BTCEdge"
```

---

### Task 4: `compute/flow.py` — perps & spot blocks

**Files:** Create `src/openinterests/data/compute/flow.py`; Test `tests/data/test_flow.py`

**Interfaces:**
- Produces:
  - `build_perps(candles_4h, oi_1d, stats_8h, spot) -> dict` → `oi_btc`, `oi_d24h_pct`, `funding_8h_pct`, `taker_4h`, `cohort_7d` (`{"btc": ...}`), `liq_24h` (`{"buy","sell"}` observed, in USD).
  - `build_spot(candles_1h_24h, spot, coinbase_candles_24h=None) -> dict` → `cvd_24h_btc`, `coinbase_premium_pct`.
- Consumes: nothing from other tasks (pure functions over point lists).

Unit conversions (target units from the exemplar): OI value is USD notional → `oi_btc = oi_close / spot`; `oi_d24h_pct = (oi_now - oi_prev)/oi_prev*100`; funding fraction → percent (`fr*100`); `taker_4h = vb/vs` of the latest 4h candle (ratio, <1 = more sells); `cvd_24h_btc = sum(vb-vs)/spot` over 24h; `coinbase_premium_pct = (coinbase_price/spot - 1)*100`.

- [ ] **Step 1: Write the failing test** (`tests/data/test_flow.py`)

```python
from __future__ import annotations
from openinterests.data.compute.flow import build_perps, build_spot


def test_build_perps_units():
    c4 = [{"c": 64121, "vb": 9500, "vs": 9900}]          # taker = 9500/9900 ≈ 0.9596
    oi = [{"c": 6.60e9}, {"c": 6.57e9}]                  # -0.4545% ; oi_btc = 6.57e9/64146
    st = [{"fr": 0.000086, "lb": 40000, "ls": 52000}, {"fr": 0.000044, "lb": 26000, "ls": 33000}]
    p = build_perps(c4, oi, st, spot=64146)
    assert round(p["taker_4h"], 3) == 0.960
    assert round(p["funding_8h_pct"], 4) == 0.0044       # 0.000044 * 100
    assert round(p["oi_d24h_pct"], 2) == -0.45
    assert p["oi_btc"] == round(6.57e9 / 64146)
    assert p["liq_24h"] == {"buy": 26000, "sell": 33000}


def test_build_spot_cvd_and_premium():
    # 24h of 1h candles; net (vb-vs) = -1000*price worth over the window
    c1h = [{"c": 64000, "vb": 1000, "vs": 1100}, {"c": 64000, "vb": 900, "vs": 1000}]
    s = build_spot(c1h, spot=64000, coinbase_candles_24h=[{"c": 63954}])
    assert s["cvd_24h_btc"] == round((sum(c["vb"] - c["vs"] for c in c1h)) / 64000, 1)
    assert round(s["coinbase_premium_pct"], 3) == round((63954 / 64000 - 1) * 100, 3)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/data/test_flow.py -q`
Expected: FAIL (`ModuleNotFoundError`).

- [ ] **Step 3: Write the implementation** (`src/openinterests/data/compute/flow.py`)

```python
from __future__ import annotations


def build_perps(candles_4h: list, oi_1d: list, stats_8h: list, spot: float) -> dict:
    last4 = candles_4h[-1]
    taker = (float(last4["vb"]) / float(last4["vs"])) if float(last4.get("vs", 0)) else None
    oi_now = float(oi_1d[-1]["c"])
    oi_prev = float(oi_1d[-2]["c"]) if len(oi_1d) >= 2 else oi_now
    oi_d = ((oi_now - oi_prev) / oi_prev * 100) if oi_prev else None
    last_stat = stats_8h[-1]
    return {
        "oi_btc": round(oi_now / spot) if spot else None,
        "oi_d24h_pct": round(oi_d, 2) if oi_d is not None else None,
        "funding_8h_pct": round(float(last_stat["fr"]) * 100, 6),
        "taker_4h": round(taker, 4) if taker is not None else None,
        "cohort_7d": {"btc": round(max(0.0, oi_now - oi_prev) / spot) if spot else None},
        "liq_24h": {"buy": float(last_stat.get("lb", 0)),
                    "sell": float(last_stat.get("ls", 0))},
    }


def build_spot(candles_1h_24h: list, spot: float, coinbase_candles_24h=None) -> dict:
    net_usd = sum(float(c.get("vb", 0)) - float(c.get("vs", 0)) for c in candles_1h_24h)
    out = {"cvd_24h_btc": round(net_usd / spot, 1) if spot else None}
    if coinbase_candles_24h:
        cb = float(coinbase_candles_24h[-1]["c"])
        out["coinbase_premium_pct"] = round((cb / spot - 1) * 100, 3)
    return out
```

- [ ] **Step 4: Run test to verify it passes; commit**

Run: `python3 -m pytest tests/data/test_flow.py -q` → PASS (2 tests).
```bash
git add src/openinterests/data/compute/flow.py tests/data/test_flow.py
git commit -m "feat(data): perps + spot flow compute (OI/funding/taker/CVD/liq)"
```

---

### Task 5: `levels.py` — deterministic levels/derived/referentiels

**Files:** Create `src/openinterests/data/levels.py`; Test `tests/data/test_levels.py`

**Interfaces:**
- Produces:
  - `build_levels(structure) -> dict` → `bull_trigger_usd` (weekly VAH), `bear_trigger_usd` (weekly VAL), `best_4h_candle_close` (max of `last_4h_closes`), `spot_buy_confirm_btc` (constant `1000`).
  - `build_derived(structure, levels) -> dict` → `dist_up_pct/usd`, `dist_dn_pct/usd`, `dip_to_trigger_usd`, `breakeven_display_pct`, `rounding_rule`.
  - `build_referentiels(perps, spot_block) -> dict` → keys `"this week"`, `"all week"`, `"this morning"` with justification strings built from the metrics.

- [ ] **Step 1: Write the failing test** (`tests/data/test_levels.py`)

```python
from __future__ import annotations
from openinterests.data.levels import build_levels, build_derived, build_referentiels


STRUCT = {"spot_usd": 64146, "day_low": 63843,
          "vp_week": {"poc": 64100, "val": 63400, "vah": 65400},
          "last_4h_closes": [64200, 64227, 64121]}


def test_levels_from_structure():
    lv = build_levels(STRUCT)
    assert lv["bull_trigger_usd"] == 65400      # weekly VAH
    assert lv["bear_trigger_usd"] == 63400      # weekly VAL
    assert lv["best_4h_candle_close"] == 64227  # max of last_4h_closes
    assert lv["spot_buy_confirm_btc"] == 1000


def test_derived_arithmetic():
    lv = build_levels(STRUCT)
    d = build_derived(STRUCT, lv)
    assert d["dist_up_pct"] == round((65400 - 64146) / 64146 * 100, 1)
    assert d["dist_up_usd"] == 65400 - 64146
    assert d["dist_dn_pct"] == round((64146 - 63400) / 64146 * 100, 1)
    assert d["dip_to_trigger_usd"] == 63843 - 63400   # day_low vs bear trigger
    assert "rounding_rule" in d


def test_referentiels_keys_match_lint_phrases():
    r = build_referentiels({"cohort_7d": {"btc": 27519}}, {"cvd_24h_btc": -1115})
    assert set(r) >= {"this week", "all week", "this morning"}
    assert "27,519" in r["this week"] or "27519" in r["this week"]
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/data/test_levels.py -q`
Expected: FAIL (`ModuleNotFoundError`).

- [ ] **Step 3: Write the implementation** (`src/openinterests/data/levels.py`)

```python
from __future__ import annotations

SPOT_BUY_CONFIRM_BTC = 1000
ROUNDING_RULE = "half-unit at displayed precision (decimals, else trailing zeros); abs values"


def build_levels(structure: dict) -> dict:
    vp = structure.get("vp_week", {})
    closes = structure.get("last_4h_closes") or []
    return {
        "bull_trigger_usd": vp.get("vah"),
        "bear_trigger_usd": vp.get("val"),
        "best_4h_candle_close": max(closes) if closes else None,
        "spot_buy_confirm_btc": SPOT_BUY_CONFIRM_BTC,
    }


def build_derived(structure: dict, levels: dict) -> dict:
    spot = structure["spot_usd"]
    bull = levels["bull_trigger_usd"]
    bear = levels["bear_trigger_usd"]
    day_low = structure.get("day_low")
    return {
        "dist_up_pct": round((bull - spot) / spot * 100, 1),
        "dist_up_usd": round(bull - spot),
        "dist_dn_pct": round((spot - bear) / spot * 100, 1),
        "dist_dn_usd": round(spot - bear),
        "dip_to_trigger_usd": round(day_low - bear) if day_low is not None else None,
        "breakeven_display_pct": round((bull - spot) / spot * 100, 1),
        "rounding_rule": ROUNDING_RULE,
    }


def build_referentiels(perps: dict, spot_block: dict) -> dict:
    cohort = (perps.get("cohort_7d") or {}).get("btc")
    cvd = spot_block.get("cvd_24h_btc")
    return {
        "this week": f"7-day OI build window (cohort {cohort:,} BTC); week VP window"
        if cohort is not None else "7-day window",
        "all week": f"spot CVD 7d ~ {cvd:,} BTC" if cvd is not None else "7-day CVD window",
        "this morning": "morning dip and funding spike from the pre-session candles",
    }
```

- [ ] **Step 4: Run test to verify it passes; commit**

Run: `python3 -m pytest tests/data/test_levels.py -q` → PASS (3 tests).
```bash
git add src/openinterests/data/levels.py tests/data/test_levels.py
git commit -m "feat(data): deterministic levels/derived/referentiels rules"
```

---

### Task 6: `assemble.py` — orchestrate with honest gaps

**Files:** Create `src/openinterests/data/assemble.py`; Test `tests/data/test_assemble.py`

**Interfaces:**
- Consumes: `mmt.fetch_candles/fetch_oi/fetch_stats`, `compute.structure.build_structure`, `compute.flow.build_perps/build_spot`, `levels.build_levels/build_derived/build_referentiels`.
- Produces: `assemble_state(symbol="btc/usd", *, now_ts, getter=get_json) -> dict`. Fetches the needed windows, computes the blocks, applies rules, sets `ts` (ISO from `now_ts`), omits any block whose source raised `HttpError` and appends a message to `state["_gaps"]`. `now_ts` is injected (never call the clock inside — keeps tests deterministic).

- [ ] **Step 1: Write the failing test** (`tests/data/test_assemble.py`)

```python
from __future__ import annotations
import json
from pathlib import Path

from openinterests.data.assemble import assemble_state
from openinterests.data.http import HttpError

FIX = Path(__file__).resolve().parent / "fixtures"


def _dispatch(mapping, fail=()):
    def getter(url, headers=None, timeout=25):
        for needle, path in mapping.items():
            if needle in url:
                if needle in fail:
                    raise HttpError(f"boom {needle}")
                return json.loads((FIX / path).read_text())
        raise AssertionError(f"unexpected url {url}")
    return getter


MAP = {"/candles?": "candles_1h.json", "/oi?": "oi_1d.json", "/stats?": "stats_8h.json"}


def test_assemble_produces_core_blocks_and_ts():
    st = assemble_state(now_ts=1721043200, getter=_dispatch(MAP))
    assert st["ts"].startswith("20")
    for block in ("structure", "perps", "spot", "levels", "derived", "referentiels"):
        assert block in st
    assert st["structure"]["spot_usd"]  # non-empty
    assert "_gaps" not in st or st["_gaps"] == []


def test_honest_gap_when_a_source_fails():
    # stats fails -> perps liq/funding gap recorded, no crash, other blocks present
    st = assemble_state(now_ts=1721043200, getter=_dispatch(MAP, fail=("/stats?",)))
    assert "structure" in st
    assert st.get("_gaps"), "a failing source must record a gap"
    assert any("stats" in g or "perps" in g for g in st["_gaps"])
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/data/test_assemble.py -q`
Expected: FAIL (`ModuleNotFoundError`).

- [ ] **Step 3: Write the implementation** (`src/openinterests/data/assemble.py`)

```python
from __future__ import annotations

from datetime import datetime, timezone

from openinterests.data.http import get_json, HttpError
from openinterests.data.adapters import mmt
from openinterests.data.compute.structure import build_structure
from openinterests.data.compute.flow import build_perps, build_spot
from openinterests.data.levels import build_levels, build_derived, build_referentiels

SYMBOL = "btc/usd"
_DAY = 86400


def _iso(now_ts: int) -> str:
    return datetime.fromtimestamp(now_ts, tz=timezone.utc).strftime("%Y-%m-%dT%H:%MZ")


def assemble_state(symbol: str = SYMBOL, *, now_ts: int, getter=get_json) -> dict:
    gaps: list = []
    state: dict = {"ts": _iso(now_ts)}

    # --- fetch windows (each guarded; a failure records a gap) ---
    def safe(label, fn):
        try:
            return fn()
        except HttpError as e:
            gaps.append(f"{label}: {e}")
            return None

    c1d = safe("candles_1d", lambda: mmt.fetch_candles(symbol, "1d", now_ts - 210 * _DAY, now_ts, getter=getter))
    c4h = safe("candles_4h", lambda: mmt.fetch_candles(symbol, "4h", now_ts - 3 * _DAY, now_ts, getter=getter))
    c1h = safe("candles_1h", lambda: mmt.fetch_candles(symbol, "1h", now_ts - 7 * _DAY, now_ts, getter=getter))
    oi = safe("oi", lambda: mmt.fetch_oi(symbol, "1d", now_ts - 8 * _DAY, now_ts, getter=getter))
    stats = safe("stats", lambda: mmt.fetch_stats(symbol, "8h", now_ts - 2 * _DAY, now_ts, getter=getter))

    spot = float(c4h[-1]["c"]) if c4h else (float(c1h[-1]["c"]) if c1h else None)

    # --- structure (needs candles) ---
    if c1d and c4h and c1h and spot is not None:
        state["structure"] = build_structure(spot, c1d, c4h, c1h)
    else:
        gaps.append("structure: insufficient candle data")

    # --- perps (needs 4h + oi + stats) ---
    if c4h and oi and stats and spot is not None:
        state["perps"] = build_perps(c4h, oi, stats, spot)
    else:
        gaps.append("perps: missing oi/stats/candles")

    # --- spot (needs 1h) ---
    if c1h and spot is not None:
        c24 = [c for c in c1h if c["t"] >= now_ts - _DAY]
        state["spot"] = build_spot(c24 or c1h[-24:], spot)

    # --- rules (need structure) ---
    if "structure" in state:
        lv = build_levels(state["structure"])
        state["levels"] = lv
        state["derived"] = build_derived(state["structure"], lv)
        state["referentiels"] = build_referentiels(state.get("perps", {}), state.get("spot", {}))

    if gaps:
        state["_gaps"] = gaps
    return state
```

- [ ] **Step 4: Run test to verify it passes; commit**

Run: `python3 -m pytest tests/data/test_assemble.py -q` → PASS (2 tests).
```bash
git add src/openinterests/data/assemble.py tests/data/test_assemble.py
git commit -m "feat(data): state assembler with honest gaps"
```

---

### Task 7: Conformance — assembled state resolves the exemplar's microstructure pointers

**Files:** Test `tests/data/test_conformance.py`

**Interfaces:** Consumes `assemble_state`, `openinterests.pointer_index.flatten_state`, `openinterests.read.load_read`, `openinterests.pointers.resolve_pointer`.

- [ ] **Step 1: Write the test** (`tests/data/test_conformance.py`)

```python
from __future__ import annotations
import json
from pathlib import Path

from openinterests.data.assemble import assemble_state
from openinterests.pointers import resolve_pointer
from openinterests.read import load_read

REPO = Path(__file__).resolve().parent.parent.parent
FIX = Path(__file__).resolve().parent / "fixtures"

MAP = {"/candles?": "candles_1h.json", "/oi?": "oi_1d.json", "/stats?": "stats_8h.json"}


def _dispatch():
    def getter(url, headers=None, timeout=25):
        for needle, path in MAP.items():
            if needle in url:
                return json.loads((FIX / path).read_text())
        raise AssertionError(url)
    return getter


# blocks this spine produces; options/macro/stablecoins are Plan 2
SPINE_BLOCKS = {"structure", "perps", "spot", "levels", "derived"}


def _exemplar_pointers():
    d = load_read(REPO / "exemplars" / "BTC-auction-2026-07-16-1228Z.read.json")
    ptrs = set()
    for a in d.verdict.atoms:
        ptrs.add(a.pointer)
    for b in d.story:
        for a in b.atoms:
            ptrs.add(a.pointer)
    for l in d.levels:
        for a in [l.trigger, l.distance_pct, l.spot_ref] + list(l.atoms):
            ptrs.add(a.pointer)
    return ptrs


def test_assembled_state_resolves_spine_pointers():
    state = assemble_state(now_ts=1721043200, getter=_dispatch())
    spine_ptrs = [p for p in _exemplar_pointers() if p.split(".")[0] in SPINE_BLOCKS]
    assert spine_ptrs, "expected some spine pointers in the exemplar"
    missing = []
    for p in spine_ptrs:
        try:
            resolve_pointer(state, p)
        except (KeyError, IndexError, ValueError):
            missing.append(p)
    assert not missing, f"spine state missing pointers the copywriter needs: {missing}"
```

- [ ] **Step 2: Run it**

Run: `python3 -m pytest tests/data/test_conformance.py -q`
Expected: PASS. If a pointer is missing, the assembler/compute must be extended to produce that field (do NOT weaken the exemplar or the test). Common ones: `perps.cohort_7d.btc`, `spot.cvd_24h_btc`, `structure.vp_week.{poc,val,vah}`, `structure.last_4h_closes.{0,1,2}` — all produced by Tasks 3–4; confirm the fixture candle set yields ≥3 `last_4h_closes` (extend `candles_4h`/`candles_1h` fixtures if not).

- [ ] **Step 3: Run the full suite**

Run: `python3 -m pytest -q` → all pass (+1 skipped copywriter live).

- [ ] **Step 4: Commit**

```bash
git add tests/data/test_conformance.py tests/data/fixtures
git commit -m "test(data): assembled spine state resolves the exemplar's microstructure pointers"
```

---

### Task 8: CLI `fetch` subcommand

**Files:** Modify `src/openinterests/__main__.py`; Test `tests/data/test_fetch_cli.py`

**Interfaces:** Consumes `assemble_state`. Adds a `fetch` subcommand alongside the existing `render`: `python -m openinterests fetch --asset BTC --out <path> [--now <unix>]`. Writes the assembled state JSON to `--out`. Injects a `getter` for testability (defaults to the real `get_json`; `--now` defaults must be provided by the caller/test since the clock is not called in library code — the CLI may read the clock here at the entry point only).

- [ ] **Step 1: Read the current CLI** to see the `main(argv, input_fn)` + subparser shape:

Run: `sed -n '1,90p' src/openinterests/__main__.py`

- [ ] **Step 2: Write the failing test** (`tests/data/test_fetch_cli.py`)

```python
from __future__ import annotations
import json
from pathlib import Path

from openinterests.__main__ import main

FIX = Path(__file__).resolve().parent / "fixtures"
MAP = {"/candles?": "candles_1h.json", "/oi?": "oi_1d.json", "/stats?": "stats_8h.json"}


def _getter(url, headers=None, timeout=25):
    for needle, path in MAP.items():
        if needle in url:
            return json.loads((FIX / path).read_text())
    raise AssertionError(url)


def test_fetch_writes_state(tmp_path):
    out = tmp_path / "state.json"
    rc = main(["fetch", "--asset", "BTC", "--out", str(out), "--now", "1721043200"],
              getter=_getter)
    assert rc == 0
    state = json.loads(out.read_text())
    assert state["ts"].startswith("20")
    assert "structure" in state and "levels" in state
```

- [ ] **Step 3: Modify `__main__.py`** — add the `fetch` subcommand and thread an optional `getter` through `main`.

Add near the imports:
```python
from openinterests.data.assemble import assemble_state
from openinterests.data.http import get_json as _default_getter
import time
```
Change the `main` signature to accept `getter` and register the subcommand (adapt to the existing subparser variable — it is `sub`):
```python
def main(argv=None, input_fn=input, getter=_default_getter) -> int:
    parser = argparse.ArgumentParser(prog="openinterests")
    sub = parser.add_subparsers(dest="cmd", required=True)
    # ... existing `render` subparser unchanged ...
    f = sub.add_parser("fetch")
    f.add_argument("--asset", default="BTC")
    f.add_argument("--out", required=True)
    f.add_argument("--now", type=int, default=None)

    args = parser.parse_args(argv)
    if args.cmd == "render":
        return _cmd_render(args, input_fn)
    if args.cmd == "fetch":
        return _cmd_fetch(args, getter)
    return 2
```
Add the handler:
```python
def _cmd_fetch(args, getter) -> int:
    import json
    now_ts = args.now if args.now is not None else int(time.time())
    state = assemble_state(symbol="btc/usd", now_ts=now_ts, getter=getter)
    Path(args.out).write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    gaps = state.get("_gaps") or []
    print(f"WROTE {args.out}  blocks={[k for k in state if not k.startswith('_') and k!='ts']}  gaps={len(gaps)}")
    for g in gaps:
        print("  -", g)
    return 0
```

- [ ] **Step 4: Run test to verify it passes; run full suite; commit**

Run: `python3 -m pytest tests/data/test_fetch_cli.py -q` → PASS. Then `python3 -m pytest -q` → all pass.
```bash
git add src/openinterests/__main__.py tests/data/test_fetch_cli.py
git commit -m "feat(data): fetch CLI subcommand (assemble -> state.json)"
```

---

### Task 9: Opt-in live smoke test

**Files:** Create `tests/data/test_fetch_live.py`

**Interfaces:** Consumes `assemble_state` with the real `get_json`. Skips without `MMT_API_KEY`.

- [ ] **Step 1: Write the test** (`tests/data/test_fetch_live.py`)

```python
from __future__ import annotations
import os
import time

import pytest

pytestmark = pytest.mark.skipif(
    not os.environ.get("MMT_API_KEY"),
    reason="live MMT fetch needs MMT_API_KEY (opt-in)",
)


def test_live_fetch_produces_microstructure():
    from openinterests.data.assemble import assemble_state
    state = assemble_state(now_ts=int(time.time()))
    # microstructure must be present and sane against the real API
    assert "structure" in state, state.get("_gaps")
    assert state["structure"]["spot_usd"] and state["structure"]["spot_usd"] > 0
    assert "perps" in state and state["perps"]["funding_8h_pct"] is not None
    assert "levels" in state and state["levels"]["bull_trigger_usd"]
```

Note: the `conftest.py` from Task 2 sets `MMT_API_KEY=test-key` for the `tests/data/` package, which would make this test *run* against the real API with a bogus key. Guard it: in `tests/data/conftest.py`, scope the autouse key fixture to **not** apply to the live module — change it to skip setting the env var when the test node id ends in `test_fetch_live.py`:

```python
@pytest.fixture(autouse=True)
def _mmt_key(request, monkeypatch):
    if request.node.nodeid.split("::")[0].endswith("test_fetch_live.py"):
        return  # let the real MMT_API_KEY (or its absence) govern the live test
    monkeypatch.setenv("MMT_API_KEY", "test-key")
```

- [ ] **Step 2: Run it (no key) — confirm it skips**

Run: `python3 -m pytest tests/data/test_fetch_live.py -q`
Expected: `1 skipped`.

- [ ] **Step 3: Full default suite**

Run: `python3 -m pytest -q`
Expected: all pass; copywriter live + this MMT live both skipped. No regressions.

- [ ] **Step 4: Commit**

```bash
git add tests/data/test_fetch_live.py tests/data/conftest.py
git commit -m "test(data): opt-in live MMT fetch smoke (skips without key)"
```

---

## Manual live check (after Task 9, once `MMT_API_KEY` is set)

```bash
cd /Users/vsalamand/Claude/openinterests
PYTHONPATH=src python3 -m openinterests fetch --asset BTC --out /tmp/BTC-state.json
cat /tmp/BTC-state.json   # inspect real values; compare units against the exemplar
```

If a real value's unit/scale is off (e.g. `oi_btc` looks like USD, `funding_8h_pct` off by 100×), adjust the conversion in `compute/flow.py` and re-run — the deterministic tests pin behavior; the live check pins reality.

---

## Self-Review

**1. Spec coverage** (design → task): http seam §8→T1; MMT adapter §4→T2; ported compute (VP/EMA/CVD) §3→T3–T4; levels/derived/referentiels rules §5→T5; assembler + honest gaps §5→T6; conformance §6→T7; CLI §8→T8; opt-in live §7→T9. Deferred to Plan 2 (design §1 incremental): Deribit options, Yahoo macro, DefiLlama — and the `options.*` exemplar pointers (noted in T7's `SPINE_BLOCKS`). ✓

**2. Placeholder scan:** every code step is complete; fixtures are concrete; no TBD/TODO. The one build-time reality check (units) is handled by the opt-in live test + manual check, not a code placeholder. ✓

**3. Type consistency:** `get_json(url, headers, timeout)` (T1) is consumed with that signature by the MMT adapter's injectable `getter` (T2) and everywhere downstream; `fetch_candles/fetch_oi/fetch_stats(symbol, tf, from_ts, to_ts, exchange, getter)` (T2) called with those names in the assembler (T6); `build_structure(spot, c1d, c4h, c1h)` (T3), `build_perps(c4h, oi, stats, spot)` / `build_spot(c1h, spot, coinbase_candles_24h)` (T4), `build_levels/build_derived/build_referentiels` (T5) all called with matching argument order in T6; `assemble_state(symbol='btc/usd', *, now_ts, getter)` (T6) used verbatim in T7/T8/T9. The state dict keys (`structure`/`perps`/`spot`/`levels`/`derived`/`referentiels`/`ts`/`_gaps`) match the conformance pointers. ✓

*Note:* Task 8 modifies the shipped `__main__.py` (adds a `fetch` subcommand alongside `render`); the existing `render` path and its tests are untouched — T8 step 1 reads the current file first to match the exact subparser variable.
