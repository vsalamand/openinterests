# Macro + Stablecoins Context Blocks Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add two keyless, stdlib-only context blocks to the assembled `state.json` — `macro` (BTC↔NQ / BTC↔DXY 30-day return correlations from Yahoo Finance, plus an upcoming US high/medium-impact econ-calendar string from ForexFactory) and `stablecoins` (total supply + 7d/30d change from DefiLlama) — each honest-gap-safe behind the existing `safe()` guard.

**Architecture:** Three thin clock-free adapters (`yahoo`, `forexfactory`, `defillama`) fetch raw rows; a new `compute/context.py` ports the BTCEdge Pearson/returns math verbatim and does all clock-dependent filtering/formatting from an injected `now_ts`; the assembler wires four `safe()` fetches and two `safe()`-wrapped compute steps so any single-source failure records a `_gaps` entry and omits only its block (a ForexFactory failure is a sub-gap: correlations still compute, `events=None`). No conformance change — the read narrates neither block yet.

**Tech Stack:** Python 3, standard library only (`math`, `json`, `urllib`, `datetime`), pytest. Pearson correlation via `math.sqrt`. No pandas/numpy/scipy/new dependencies.

## Global Constraints

- STDLIB ONLY (`math`/`json`/`urllib`/`datetime`). No pandas/numpy/new deps.
- No keys — Yahoo/ForexFactory/DefiLlama all keyless (Yahoo + ForexFactory need a `User-Agent: Mozilla/5.0` header).
- Determinism: library code never reads the clock; the only time input is the injected `now_ts` (for the events filter/format). Adapters are clock-free (return raw rows); compute does the filtering.
- Honest gaps: `macro` and `stablecoins` are NON-CRITICAL — each source is `safe()`-guarded; a failure records a `_gaps` entry and omits ONLY that block. Within macro, a ForexFactory failure leaves `events=None` while correlations still compute. Compute is itself `safe()`-wrapped (like `options`) so a malformed payload can't crash assembly.
- Clean field names (no legacy suffixes). No conformance change (the read narrates neither block yet — `SPINE_BLOCKS` stays as-is; do NOT add macro/stablecoins to it).
- No network in the default suite (mock the http boundary with recorded fixtures). TDD, frequent commits.
- Ported math (from `BTCEdge/scripts/macro_and_premium.py` and `BTCEdge/scripts/stablecoins.py`): `pearson`/`rets` are VERBATIM ports (stdlib `math`); `pearson` returns `float("nan")` when either standard deviation is 0 and raises `ZeroDivisionError` when the overlap length is 0 — compute must map both to `None` because `safe()` does NOT catch `ZeroDivisionError`.
- Stablecoin supply lives at `row["totalCirculating"]["peggedUSD"]` (a numeric field inside the `totalCirculating` dict); port `total()` exactly as `row["totalCirculating"].get("peggedUSD", 0)`.
- Branch: `context-blocks` (already off `main`; already checked out).

---

### Task 1: Record fixtures (NETWORK) + extend `record_fixtures.py`

**Files:**
- Modify: `scripts/record_fixtures.py`
- Create (live capture, committed): `tests/data/fixtures/yahoo_nq.json`, `tests/data/fixtures/yahoo_dxy.json`, `tests/data/fixtures/forexfactory_calendar.json`, `tests/data/fixtures/defillama_stablecoins.json`

**Interfaces:**
- Consumes: nothing (dev-only capture script).
- Produces: four new committed fixtures. `yahoo_nq.json`/`yahoo_dxy.json` KEEP the full Yahoo `{"chart": {"result": [{"indicators": {"quote": [{"close": [...]}]}}]}}` envelope. `forexfactory_calendar.json` is the raw JSON list of `{title, country, date, impact, forecast, previous}` event dicts. `defillama_stablecoins.json` is the DefiLlama history list TRIMMED to the last 40 rows (each `{"totalCirculating": {"peggedUSD": <number>}, ...}`) — 40 keeps ≥31 rows for the 30d delta while staying small.

- [ ] **Step 1: Add the new source constants to `scripts/record_fixtures.py`**

In `scripts/record_fixtures.py`, add these constants after the existing `UA = {...}` line (near line 24):

```python
YAHOO = "https://query1.finance.yahoo.com/v8/finance/chart"
FF_CAL = "https://nfs.faireconomy.media/ff_calendar_thisweek.json"
LLAMA_STBL = "https://stablecoins.llama.fi/stablecoincharts/all"
BROWSER_UA = {"User-Agent": "Mozilla/5.0"}
```

- [ ] **Step 2: Add the four captures to `main()`**

In `scripts/record_fixtures.py`, inside `main()`, add these lines just before the `deribit_full = ...` line (after the `hyperliquid_ctx.json` write):

```python
    _write("yahoo_nq.json",
           _get(f"{YAHOO}/NQ%3DF?range=3mo&interval=1d", headers=BROWSER_UA))
    _write("yahoo_dxy.json",
           _get(f"{YAHOO}/DX-Y.NYB?range=3mo&interval=1d", headers=BROWSER_UA))
    _write("forexfactory_calendar.json",
           _get(FF_CAL, headers=BROWSER_UA))
    stbl_hist = _get(LLAMA_STBL)
    _write("defillama_stablecoins.json", stbl_hist[-40:])
    print(f"  stablecoins: kept last 40 of {len(stbl_hist)} rows; "
          f"latest peggedUSD ~ {stbl_hist[-1]['totalCirculating'].get('peggedUSD')}")
```

- [ ] **Step 3: Run the capture live (NETWORK)**

Run: `python3 scripts/record_fixtures.py`
Expected: four new `wrote ...` lines plus the `stablecoins:` summary line. If any of the three hosts (`query1.finance.yahoo.com`, `nfs.faireconomy.media`, `stablecoins.llama.fi`) is unreachable, STOP and report BLOCKED with the failing URL + HTTP status; do NOT commit an empty or partial fixture.

- [ ] **Step 4: Verify the captured fixtures offline + collect the reality-check numbers**

Run:
```bash
PYTHONPATH=src python3 - <<'PY'
import json, pathlib
F = pathlib.Path("tests/data/fixtures")
nq = json.loads((F/"yahoo_nq.json").read_text())
dxy = json.loads((F/"yahoo_dxy.json").read_text())
cal = json.loads((F/"forexfactory_calendar.json").read_text())
stbl = json.loads((F/"defillama_stablecoins.json").read_text())
nq_c = [x for x in nq["chart"]["result"][0]["indicators"]["quote"][0]["close"] if x is not None]
dx_c = [x for x in dxy["chart"]["result"][0]["indicators"]["quote"][0]["close"] if x is not None]
print("NQ closes:", len(nq_c), "latest:", nq_c[-1])
print("DXY closes:", len(dx_c), "latest:", dx_c[-1])
print("calendar events:", len(cal))
usd_high = next((e for e in cal if e.get("country") == "USD" and e.get("impact") == "High"), None)
print("sample USD High:", usd_high)
print("stbl rows:", len(stbl), "latest peggedUSD:", stbl[-1]["totalCirculating"].get("peggedUSD"))
PY
```
Expected: NQ ~60+ closes with a plausible Nasdaq-100 futures level (tens of thousands), DXY ~60+ closes near ~90–110, tens of calendar events, a plausible USD High event dict, ~40 stablecoin rows with `peggedUSD` in the low hundreds of billions (~2.xxe11). Note these numbers — they are the Task 1 reality-check to REPORT.

- [ ] **Step 5: Commit**

```bash
git add scripts/record_fixtures.py \
        tests/data/fixtures/yahoo_nq.json tests/data/fixtures/yahoo_dxy.json \
        tests/data/fixtures/forexfactory_calendar.json tests/data/fixtures/defillama_stablecoins.json
git commit -m "feat(data): record Yahoo/ForexFactory/DefiLlama fixtures for macro + stablecoins"
```

---

### Task 2: Three thin adapters + tests

**Files:**
- Create: `src/openinterests/data/adapters/yahoo.py`
- Create: `src/openinterests/data/adapters/forexfactory.py`
- Create: `src/openinterests/data/adapters/defillama.py`
- Create: `tests/data/test_context_adapters.py`

**Interfaces:**
- Consumes: `openinterests.data.http.get_json` (injectable `getter`); the four fixtures from Task 1.
- Produces:
  - `yahoo.fetch_closes(symbol, *, getter=get_json) -> list[float]` — GETs `https://query1.finance.yahoo.com/v8/finance/chart/<url-encoded symbol>?range=3mo&interval=1d` with the `Mozilla/5.0` UA header; returns `[float(close), ...]` from `chart.result[0].indicators.quote[0].close`, dropping `None`s. CLOCK-FREE, no error handling (`HttpError` bubbles).
  - `forexfactory.fetch_calendar(*, getter=get_json) -> list[dict]` — GETs the weekly feed with the UA header; returns the raw event list unchanged. CLOCK-FREE.
  - `defillama.fetch_stablecoin_history(*, getter=get_json) -> list[dict]` — GETs `stablecoincharts/all`; returns the raw history rows unchanged. CLOCK-FREE.

- [ ] **Step 1: Write the failing tests**

Create `tests/data/test_context_adapters.py`:

```python
from __future__ import annotations
import json
from pathlib import Path

from openinterests.data.adapters import yahoo, forexfactory, defillama

FIX = Path(__file__).resolve().parent / "fixtures"


def _load(name):
    return json.loads((FIX / name).read_text())


# ---------------- yahoo ----------------
def test_yahoo_url_symbol_and_ua_header():
    seen = {}

    def g(url, headers=None, timeout=25):
        seen["url"] = url
        seen["headers"] = headers
        return {"chart": {"result": [{"indicators": {"quote": [{"close": [1.0]}]}}]}}

    yahoo.fetch_closes("NQ=F", getter=g)
    assert "finance/chart/" in seen["url"]
    assert "range=3mo" in seen["url"] and "interval=1d" in seen["url"]
    assert "NQ%3DF" in seen["url"]                       # "=" is url-encoded
    assert seen["headers"] == {"User-Agent": "Mozilla/5.0"}


def test_yahoo_returns_floats_dropping_nulls():
    raw = _load("yahoo_nq.json")

    def g(url, headers=None, timeout=25):
        return raw

    closes = yahoo.fetch_closes("NQ=F", getter=g)
    assert closes, "expected some closes"
    assert all(isinstance(c, float) for c in closes)
    assert None not in closes
    src = raw["chart"]["result"][0]["indicators"]["quote"][0]["close"]
    assert len(closes) == len([x for x in src if x is not None])


def test_yahoo_dxy_symbol_not_encoded_extra():
    seen = {}

    def g(url, headers=None, timeout=25):
        seen["url"] = url
        return {"chart": {"result": [{"indicators": {"quote": [{"close": [1.0]}]}}]}}

    yahoo.fetch_closes("DX-Y.NYB", getter=g)
    assert "chart/DX-Y.NYB?" in seen["url"]              # hyphen/dot are safe, unchanged


# ------------- forexfactory -------------
def test_forexfactory_url_ua_and_raw_passthrough():
    raw = _load("forexfactory_calendar.json")
    seen = {}

    def g(url, headers=None, timeout=25):
        seen["url"] = url
        seen["headers"] = headers
        return raw

    out = forexfactory.fetch_calendar(getter=g)
    assert "ff_calendar_thisweek.json" in seen["url"]
    assert seen["headers"] == {"User-Agent": "Mozilla/5.0"}
    assert out is raw                                    # raw passthrough, unfiltered
    assert isinstance(out, list) and out
    assert {"title", "country", "date", "impact"} <= set(out[0])


# -------------- defillama --------------
def test_defillama_url_and_rows():
    raw = _load("defillama_stablecoins.json")
    seen = {}

    def g(url, headers=None, timeout=25):
        seen["url"] = url
        return raw

    out = defillama.fetch_stablecoin_history(getter=g)
    assert "stablecoincharts/all" in seen["url"]
    assert out is raw
    assert isinstance(out, list) and len(out) >= 31
    assert "peggedUSD" in out[-1]["totalCirculating"]
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `PYTHONPATH=src python3 -m pytest tests/data/test_context_adapters.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'openinterests.data.adapters.yahoo'`.

- [ ] **Step 3: Write the yahoo adapter**

Create `src/openinterests/data/adapters/yahoo.py`:

```python
from __future__ import annotations

from urllib.parse import quote

from openinterests.data.http import get_json

YAHOO = "https://query1.finance.yahoo.com/v8/finance/chart"
_UA = {"User-Agent": "Mozilla/5.0"}


def fetch_closes(symbol, *, getter=get_json) -> list:
    url = f"{YAHOO}/{quote(symbol, safe='-.')}?range=3mo&interval=1d"
    j = getter(url, headers=_UA)
    closes = j["chart"]["result"][0]["indicators"]["quote"][0]["close"]
    return [float(x) for x in closes if x is not None]
```

- [ ] **Step 4: Write the forexfactory adapter**

Create `src/openinterests/data/adapters/forexfactory.py`:

```python
from __future__ import annotations

from openinterests.data.http import get_json

FF_CAL = "https://nfs.faireconomy.media/ff_calendar_thisweek.json"
_UA = {"User-Agent": "Mozilla/5.0"}


def fetch_calendar(*, getter=get_json) -> list:
    return getter(FF_CAL, headers=_UA)
```

- [ ] **Step 5: Write the defillama adapter**

Create `src/openinterests/data/adapters/defillama.py`:

```python
from __future__ import annotations

from openinterests.data.http import get_json

LLAMA_STBL = "https://stablecoins.llama.fi/stablecoincharts/all"


def fetch_stablecoin_history(*, getter=get_json) -> list:
    return getter(LLAMA_STBL)
```

- [ ] **Step 6: Run tests to verify they pass**

Run: `PYTHONPATH=src python3 -m pytest tests/data/test_context_adapters.py -v`
Expected: PASS (5 tests).

- [ ] **Step 7: Commit**

```bash
git add src/openinterests/data/adapters/yahoo.py \
        src/openinterests/data/adapters/forexfactory.py \
        src/openinterests/data/adapters/defillama.py \
        tests/data/test_context_adapters.py
git commit -m "feat(data): Yahoo/ForexFactory/DefiLlama thin clock-free adapters"
```

---

### Task 3: `compute/context.py` + test

**Files:**
- Create: `src/openinterests/data/compute/context.py`
- Create: `tests/data/test_context.py`

**Interfaces:**
- Consumes: adapter outputs — `list[float]` closes (yahoo), `list[dict]` events (forexfactory), `list[dict]` history (defillama).
- Produces:
  - `pearson(a, b) -> float` and `rets(closes, n) -> list[float]` (verbatim ports; `pearson` returns `float("nan")` on zero std and raises `ZeroDivisionError` on zero overlap).
  - `build_macro(btc_closes, nq_closes, dxy_closes, ff_events, now_ts) -> dict` emitting EXACTLY `{"corr_nq", "corr_dxy", "events"}`. `corr_*` = `round(pearson(rets(btc,30), rets(x,30)), 2)` mapped to `None` on nan / `ZeroDivisionError` / `ValueError` / empty series. `events` = per the formatting spec below, or `None` if no event survives the filter.
  - `build_stablecoins(history) -> dict | None` emitting `{"total_usd", "change_7d_pct", "change_30d_pct"}` (`total_usd` = `round(cur)` int, pcts = `round(., 2)`); `None` when `<31` rows or a zero denominator.
- Events formatting (from the design spec): `now = datetime.fromtimestamp(now_ts, tz=timezone.utc)`; keep events where `country == "USD"`, `impact in {"High","Medium"}`, and the event time (`datetime.fromisoformat(date).astimezone(timezone.utc)`) is `>= now` and `<= now + 72h`; format each as `f"{dt_utc:%b %d %H:%M} UTC {title}"` plus, if present, a parenthetical joining the non-empty of `f"cons {forecast}"` / `f"prior {previous}"` with `", "`; join events with `"; "`; per-event `try/except` so one bad date doesn't drop the whole string.

- [ ] **Step 1: Write the failing tests**

Create `tests/data/test_context.py`:

```python
from __future__ import annotations
from datetime import datetime, timezone

import pytest

from openinterests.data.compute import context as C

# Fixed clock for the events filter: 2026-07-21 12:00:00 UTC
NOW = int(datetime(2026, 7, 21, 12, 0, tzinfo=timezone.utc).timestamp())


# ---------------- ported math ----------------
def test_rets_windowing_last_n_plus_one():
    # rets(closes, n) uses the last n+1 closes -> n returns
    assert C.rets([1, 2, 4, 8], 2) == [1.0, 1.0]        # from [2,4,8]
    assert C.rets([100, 110, 104.5, 125.4], 30) == pytest.approx([0.1, -0.05, 0.2])


def test_pearson_known_values():
    assert C.pearson([1, 2, 3], [1, 2, 3]) == pytest.approx(1.0)
    assert C.pearson([1, 2, 3], [3, 2, 1]) == pytest.approx(-1.0)
    # cov=4.0, va=vb=sqrt(5) -> 4/5 = 0.8 exactly
    assert C.pearson([1, 2, 3, 4], [1, 3, 2, 4]) == pytest.approx(0.8)


def test_pearson_zero_std_is_nan():
    import math
    assert math.isnan(C.pearson([1, 1, 1], [1, 2, 3]))


# ---------------- build_macro correlations ----------------
def test_build_macro_correlations_exact():
    btc = [100, 110, 104.5, 125.4]              # returns [0.1, -0.05, 0.2]
    nq = [20000, 22000, 20900, 25080]           # same returns -> corr +1.00
    dxy = [100, 90, 94.5, 75.6]                 # negated returns -> corr -1.00
    out = C.build_macro(btc, nq, dxy, [], NOW)
    assert out["corr_nq"] == 1.0
    assert out["corr_dxy"] == -1.0
    assert out["events"] is None


def test_build_macro_corr_none_on_constant_series():
    btc = [100, 110, 104.5, 125.4]
    flat = [50, 50, 50, 50]                     # zero-variance returns -> nan -> None
    out = C.build_macro(btc, flat, [], flat, NOW)
    assert out["corr_nq"] is None
    assert out["corr_dxy"] is None              # empty dxy series -> None, no crash


# ---------------- build_macro events ----------------
def _events():
    return [
        {"title": "Retail Sales m/m", "country": "USD",
         "date": "2026-07-22T14:00:00-04:00", "impact": "Medium",
         "forecast": "0.5%", "previous": ""},                 # kept -> 18:00 UTC, cons only
        {"title": "Unemployment Claims", "country": "USD",
         "date": "2026-07-23T08:30:00-04:00", "impact": "High",
         "forecast": "211K", "previous": "208K"},             # kept -> 12:30 UTC, cons+prior
        {"title": "ECB Rate", "country": "EUR",
         "date": "2026-07-22T08:00:00-04:00", "impact": "High",
         "forecast": "", "previous": ""},                     # non-USD -> dropped
        {"title": "Fed Speak Minor", "country": "USD",
         "date": "2026-07-22T10:00:00-04:00", "impact": "Low",
         "forecast": "", "previous": ""},                     # Low impact -> dropped
        {"title": "Old CPI", "country": "USD",
         "date": "2026-07-20T08:30:00-04:00", "impact": "High",
         "forecast": "", "previous": ""},                     # past -> dropped
        {"title": "Far NFP", "country": "USD",
         "date": "2026-07-26T12:00:00-04:00", "impact": "High",
         "forecast": "", "previous": ""},                     # > now+72h -> dropped
        {"title": "Broken Date", "country": "USD",
         "date": "garbage", "impact": "High",
         "forecast": "", "previous": ""},                     # unparseable -> skipped, no crash
    ]


def test_build_macro_events_filter_and_format():
    out = C.build_macro([1, 2], [1, 2], [1, 2], _events(), NOW)
    assert out["events"] == (
        "Jul 22 18:00 UTC Retail Sales m/m (cons 0.5%); "
        "Jul 23 12:30 UTC Unemployment Claims (cons 211K, prior 208K)"
    )


def test_build_macro_events_none_when_all_filtered():
    only_dropped = [_events()[2], _events()[3], _events()[4]]   # EUR / Low / past
    out = C.build_macro([1, 2], [1, 2], [1, 2], only_dropped, NOW)
    assert out["events"] is None


# ---------------- build_stablecoins ----------------
def _hist():
    rows = [{"totalCirculating": {"peggedUSD": 150e9}} for _ in range(31)]
    rows[0]["totalCirculating"]["peggedUSD"] = 100e9     # history[-31] = d30
    rows[23]["totalCirculating"]["peggedUSD"] = 200e9    # history[-8]  = d7
    rows[30]["totalCirculating"]["peggedUSD"] = 250e9    # history[-1]  = cur
    return rows


def test_build_stablecoins_exact():
    out = C.build_stablecoins(_hist())
    assert out == {
        "total_usd": 250000000000,
        "change_7d_pct": 25.0,     # 100*(250/200-1)
        "change_30d_pct": 150.0,   # 100*(250/100-1)
    }


def test_build_stablecoins_short_history_none():
    assert C.build_stablecoins([{"totalCirculating": {"peggedUSD": 1e9}}] * 30) is None
    assert C.build_stablecoins([]) is None
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `PYTHONPATH=src python3 -m pytest tests/data/test_context.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'openinterests.data.compute.context'`.

- [ ] **Step 3: Write the compute module**

Create `src/openinterests/data/compute/context.py`:

```python
from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone

_HORIZON = timedelta(hours=72)
_KEEP_IMPACT = {"High", "Medium"}


# --- ported verbatim from BTCEdge/scripts/macro_and_premium.py ---
def rets(closes, n):
    c = closes[-(n + 1):]
    return [c[i] / c[i - 1] - 1 for i in range(1, len(c))]


def pearson(a, b):
    n = min(len(a), len(b))
    a, b = a[-n:], b[-n:]
    ma, mb = sum(a) / n, sum(b) / n
    cov = sum((x - ma) * (y - mb) for x, y in zip(a, b))
    va = math.sqrt(sum((x - ma) ** 2 for x in a))
    vb = math.sqrt(sum((y - mb) ** 2 for y in b))
    return cov / (va * vb) if va and vb else float("nan")


def _corr(btc_closes, series):
    if not series:
        return None
    try:
        c = pearson(rets(btc_closes, 30), rets(series, 30))
    except (ZeroDivisionError, ValueError):
        return None
    if c is None or math.isnan(c):
        return None
    return round(c, 2)


def _format_events(ff_events, now_ts):
    now = datetime.fromtimestamp(now_ts, tz=timezone.utc)
    horizon = now + _HORIZON
    out = []
    for ev in ff_events or []:
        if ev.get("country") != "USD" or ev.get("impact") not in _KEEP_IMPACT:
            continue
        try:
            dt = datetime.fromisoformat(ev["date"]).astimezone(timezone.utc)
        except (ValueError, KeyError, TypeError):
            continue
        if dt < now or dt > horizon:
            continue
        label = f"{dt:%b %d %H:%M} UTC {ev.get('title', '')}"
        bits = []
        if ev.get("forecast"):
            bits.append(f"cons {ev['forecast']}")
        if ev.get("previous"):
            bits.append(f"prior {ev['previous']}")
        if bits:
            label += f" ({', '.join(bits)})"
        out.append(label)
    return "; ".join(out) if out else None


def build_macro(btc_closes, nq_closes, dxy_closes, ff_events, now_ts) -> dict:
    return {
        "corr_nq": _corr(btc_closes, nq_closes),
        "corr_dxy": _corr(btc_closes, dxy_closes),
        "events": _format_events(ff_events, now_ts),
    }


# --- ported from BTCEdge/scripts/stablecoins.py ---
def _total(row):
    return row["totalCirculating"].get("peggedUSD", 0)


def build_stablecoins(history) -> "dict | None":
    if not history or len(history) < 31:
        return None
    cur, d7, d30 = _total(history[-1]), _total(history[-8]), _total(history[-31])
    if not d7 or not d30:
        return None
    return {
        "total_usd": round(cur),
        "change_7d_pct": round(100 * (cur / d7 - 1), 2),
        "change_30d_pct": round(100 * (cur / d30 - 1), 2),
    }
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `PYTHONPATH=src python3 -m pytest tests/data/test_context.py -v`
Expected: PASS (9 tests). If `test_build_macro_events_filter_and_format` fails on the timestamp, confirm the offsets convert as `08:30-04:00 -> 12:30 UTC` and `14:00-04:00 -> 18:00 UTC` — assert the UTC-converted times, NOT the source wall-clock.

- [ ] **Step 5: Commit**

```bash
git add src/openinterests/data/compute/context.py tests/data/test_context.py
git commit -m "feat(data): context compute — pearson corr (macro) + stablecoin supply deltas + events formatter"
```

---

### Task 4: Assembler wiring + tests

**Files:**
- Modify: `src/openinterests/data/assemble.py`
- Modify: `tests/data/test_assemble.py`
- Modify: `tests/data/test_conformance.py`
- Modify: `tests/data/test_fetch_cli.py`

**Interfaces:**
- Consumes: `yahoo.fetch_closes` / `forexfactory.fetch_calendar` / `defillama.fetch_stablecoin_history` (Task 2); `build_macro` / `build_stablecoins` (Task 3); the assembler's existing `c1d` (Binance daily candles, rows `{"c": ...}`) and `now_ts`.
- Produces: `state["macro"] = {"corr_nq", "corr_dxy", "events"}` when `c1d and (nq or dxy)`; `state["stablecoins"] = {"total_usd", "change_7d_pct", "change_30d_pct"}` when the DefiLlama fetch succeeds and yields ≥31 rows. Both blocks non-critical; any source failure records a `_gaps` entry and omits only that block; a ForexFactory-only failure keeps `macro` present with `events=None`.

- [ ] **Step 1: Write the failing assembler tests**

In `tests/data/test_assemble.py`, extend the module-level `_getter` — add these branches BEFORE its final `raise AssertionError(url)`:

```python
    if "finance.yahoo.com" in url:
        return _load("yahoo_nq.json") if "NQ" in url else _load("yahoo_dxy.json")
    if "faireconomy.media" in url:
        return _load("forexfactory_calendar.json")
    if "stablecoins.llama.fi" in url:
        return _load("defillama_stablecoins.json")
```

Then append these tests to `tests/data/test_assemble.py`:

```python
def test_macro_and_stablecoins_blocks_present():
    state = assemble_state(now_ts=NOW, getter=_getter, poster=_poster)
    assert "macro" in state, state.get("_gaps")
    assert set(state["macro"]) == {"corr_nq", "corr_dxy", "events"}
    assert "stablecoins" in state, state.get("_gaps")
    assert set(state["stablecoins"]) == {"total_usd", "change_7d_pct", "change_30d_pct"}
    assert state["stablecoins"]["total_usd"] > 1e11


def test_yahoo_failure_drops_only_macro():
    def bad(url, headers=None, timeout=25):
        if "finance.yahoo.com" in url:
            raise HttpError("yahoo down")
        return _getter(url, headers, timeout)

    state = assemble_state(now_ts=NOW, getter=bad, poster=_poster)
    assert "macro" not in state                 # both series gone -> no macro
    assert "stablecoins" in state               # unaffected
    assert "structure" in state and "perps" in state and "options" in state
    assert any("macro_nq" in g or "macro_dxy" in g for g in state["_gaps"])


def test_forexfactory_failure_keeps_macro_with_events_none():
    def bad(url, headers=None, timeout=25):
        if "faireconomy.media" in url:
            raise HttpError("ff down")
        return _getter(url, headers, timeout)

    state = assemble_state(now_ts=NOW, getter=bad, poster=_poster)
    assert "macro" in state                     # correlations still compute
    assert state["macro"]["events"] is None     # sub-gap: events dropped only
    assert state["macro"]["corr_nq"] is not None or state["macro"]["corr_dxy"] is not None
    assert any("macro_events" in g for g in state["_gaps"])


def test_defillama_failure_drops_only_stablecoins():
    def bad(url, headers=None, timeout=25):
        if "stablecoins.llama.fi" in url:
            raise HttpError("llama down")
        return _getter(url, headers, timeout)

    state = assemble_state(now_ts=NOW, getter=bad, poster=_poster)
    assert "stablecoins" not in state
    assert "macro" in state                     # unaffected
    assert "structure" in state and "options" in state
    assert any("stablecoins" in g for g in state["_gaps"])
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `PYTHONPATH=src python3 -m pytest tests/data/test_assemble.py -v`
Expected: FAIL — `test_macro_and_stablecoins_blocks_present` fails on missing `macro`/`stablecoins` (the other three new tests may pass vacuously until wiring lands).

- [ ] **Step 3: Wire the assembler**

In `src/openinterests/data/assemble.py`, extend the adapters import (line 6):

```python
from openinterests.data.adapters import binance, coinbase, hyperliquid, deribit, yahoo, forexfactory, defillama
```

Add the compute import after the options-compute import (after line 9):

```python
from openinterests.data.compute.context import build_macro, build_stablecoins
```

Add the four gap-guarded fetches alongside the other `safe(...)` calls (after the `chain = safe("options", ...)` line, ~line 38):

```python
    nq = safe("macro_nq", lambda: yahoo.fetch_closes("NQ=F", getter=getter))
    dxy = safe("macro_dxy", lambda: yahoo.fetch_closes("DX-Y.NYB", getter=getter))
    ff = safe("macro_events", lambda: forexfactory.fetch_calendar(getter=getter))
    stbl = safe("stablecoins", lambda: defillama.fetch_stablecoin_history(getter=getter))
```

Add the two gated blocks just before the `if gaps:` tail (after the options block, ~line 74):

```python
    if c1d and (nq or dxy):
        btc_closes = [float(c["c"]) for c in c1d]
        macro = safe("macro_compute", lambda: build_macro(btc_closes, nq or [], dxy or [], ff or [], now_ts))
        if macro:
            state["macro"] = macro

    if stbl:
        stab = safe("stablecoins_compute", lambda: build_stablecoins(stbl))
        if stab:
            state["stablecoins"] = stab
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `PYTHONPATH=src python3 -m pytest tests/data/test_assemble.py -v`
Expected: PASS (all assemble tests, including the four new ones).

- [ ] **Step 5: Patch the other assembler-driving getters additively**

The assembler now fetches the three new hosts unconditionally, so every getter that calls `assemble_state` must resolve them. In BOTH `tests/data/test_conformance.py` AND `tests/data/test_fetch_cli.py`, add the SAME three branches to their module-level `_getter`, BEFORE its final `raise AssertionError(url)`:

```python
    if "finance.yahoo.com" in url:
        return _load("yahoo_nq.json") if "NQ" in url else _load("yahoo_dxy.json")
    if "faireconomy.media" in url:
        return _load("forexfactory_calendar.json")
    if "stablecoins.llama.fi" in url:
        return _load("defillama_stablecoins.json")
```

Do NOT touch `SPINE_BLOCKS` in `test_conformance.py` — the read narrates neither block yet, so conformance coverage is intentionally unchanged.

- [ ] **Step 6: Run the full data suite to verify nothing regressed**

Run: `PYTHONPATH=src python3 -m pytest tests/data -v`
Expected: PASS (live test skipped without `OI_LIVE`). If `test_conformance.py` or `test_fetch_cli.py` raise `AssertionError: <a yahoo/faireconomy/llama url>`, a getter branch is missing — add it. `SPINE_BLOCKS` and the exemplar pointer set are unchanged, so the conformance pointer assertions still pass.

- [ ] **Step 7: Commit**

```bash
git add src/openinterests/data/assemble.py tests/data/test_assemble.py \
        tests/data/test_conformance.py tests/data/test_fetch_cli.py
git commit -m "feat(data): wire macro + stablecoins context blocks into assemble_state (safe-guarded)"
```

---

### Task 5: Live smoke + real fetch

**Files:**
- Modify: `tests/data/test_fetch_live.py`

**Interfaces:**
- Consumes: the assembled `state["macro"]` / `state["stablecoins"]` (Task 4) over the real network.
- Produces: `OI_LIVE` assertions on plausibility (`corr_nq`/`corr_dxy` in `[-1, 1]` or a gap; `stablecoins.total_usd > 1e11`; `events` a str-or-None). No committed `/tmp` files.

- [ ] **Step 1: Extend the live smoke test**

In `tests/data/test_fetch_live.py`, append to the body of `test_live_fetch_produces_microstructure` (after the existing options block, before the function ends):

```python
    # macro is non-critical: sane correlations (or a gap explains its absence)
    if "macro" in state:
        m = state["macro"]
        for k in ("corr_nq", "corr_dxy"):
            assert m[k] is None or (-1.0 <= m[k] <= 1.0)
        assert m["events"] is None or isinstance(m["events"], str)
    else:
        assert any(g.startswith(("macro_nq", "macro_dxy", "macro_compute")) for g in state.get("_gaps", []))

    # stablecoins is non-critical: plausible total supply (or a gap)
    if "stablecoins" in state:
        assert state["stablecoins"]["total_usd"] > 1e11      # ~$100B+ total supply
    else:
        assert any("stablecoins" in g for g in state.get("_gaps", []))
```

- [ ] **Step 2: Run the offline suite (confirm no network in the default run)**

Run: `PYTHONPATH=src python3 -m pytest tests/data -v`
Expected: PASS; the live test is skipped without `OI_LIVE`.

- [ ] **Step 3: Live smoke (NETWORK, opt-in)**

Run: `OI_LIVE=1 PYTHONPATH=src python3 -m pytest tests/data/test_fetch_live.py -v`
Expected: PASS. If Yahoo/ForexFactory/DefiLlama is unreachable, the `else` branches assert the recorded gap — still PASS.

- [ ] **Step 4: Real fetch eyeball (NETWORK)**

Run: `PYTHONPATH=src python3 -m openinterests fetch --asset BTC --out /tmp/BTC-state.json`
Then inspect the two blocks:
```bash
PYTHONPATH=src python3 -c "import json; s=json.load(open('/tmp/BTC-state.json')); print('macro', json.dumps(s.get('macro'), indent=2)); print('stablecoins', json.dumps(s.get('stablecoins'), indent=2)); print('gaps', s.get('_gaps'))"
```
Expected plausibility (the correctness gate):
- `macro.corr_nq` / `macro.corr_dxy` each in `[-1, 1]` (typically BTC↔NQ mildly positive, BTC↔DXY mildly negative — but any in-range value is acceptable).
- `macro.events` a plausible upcoming-US-calendar string (`"<Mon DD HH:MM> UTC <title> (cons …, prior …)"`) or `None` if nothing high/medium-impact falls in the next 72h.
- `stablecoins.total_usd` ~ low hundreds of billions (~$2xxB); `change_7d_pct` / `change_30d_pct` small ± percentages.
If any value is implausible (a correlation outside `[-1, 1]`, a supply off by orders of magnitude, an events string with a clearly wrong date/timezone), STOP and report rather than adjust thresholds. Report the real values. Do NOT commit the `/tmp` file.

- [ ] **Step 5: Commit**

```bash
git add tests/data/test_fetch_live.py
git commit -m "test(data): live smoke for macro + stablecoins context blocks"
```

---

## Self-Review

### Spec coverage (design § → task)

| Design § | Requirement | Task |
|---|---|---|
| §1 | `macro` = BTC↔NQ / BTC↔DXY correlation + upcoming US econ-calendar `events`; `stablecoins` = total supply + 7d/30d change | Tasks 3 (compute) + 4 (wiring) |
| §1 | Read narrates neither block; conformance unchanged | Task 4 Step 5 (SPINE_BLOCKS untouched) |
| §2 | Yahoo `chart/{NQ=F,DX-Y.NYB}?range=3mo&interval=1d` (UA); ForexFactory `ff_calendar_thisweek.json` (UA); DefiLlama `stablecoincharts/all`; BTC closes reuse `c1d` | Tasks 1 (fixtures) + 2 (adapters) + 4 (`c1d` reuse) |
| §3.1 | Three thin clock-free adapters, injectable `getter`, no error handling | Task 2 |
| §3.2 | `pearson`/`rets` verbatim; `build_macro(btc,nq,dxy,ff,now_ts)`→`{corr_nq,corr_dxy,events}`; `build_stablecoins(history)`→`{total_usd,change_7d_pct,change_30d_pct}`, `<31` rows → None | Task 3 |
| §3.3 | `safe()` fetches `macro_nq`/`macro_dxy`/`macro_events`/`stablecoins`; macro gated on `c1d and (nq or dxy)`; stablecoins gated on `stbl`; both compute steps `safe()`-wrapped | Task 4 |
| §4 | `now_ts`-only clock; clean names; honest `_gaps`; no non-HttpError escape (ZeroDivisionError mapped to None) | Tasks 3 + 4 |
| §5 | Adapter tests / compute hand-built tests / assemble present+gaps / live smoke | Tasks 2, 3, 4, 5 |
| §5 | Recorded fixtures keep the default suite offline | Task 1 |

All design requirements map to a task. `macro.active` is intentionally dropped (design §4) — no field emitted.

### Type consistency

- Adapter returns ↔ `build_*` inputs: `yahoo.fetch_closes → list[float]` ↔ `build_macro(btc_closes, nq_closes, dxy_closes, ...)` (lists of floats); `forexfactory.fetch_calendar → list[dict]` ↔ `ff_events`; `defillama.fetch_stablecoin_history → list[dict]` ↔ `build_stablecoins(history)`. Match.
- Block field names ↔ design §4: `macro: {corr_nq, corr_dxy, events}` and `stablecoins: {total_usd, change_7d_pct, change_30d_pct}` are asserted identically in `test_context.py` (Task 3), `test_assemble.py` (`set(...) == {...}`, Task 4), and the compute return dicts (Task 3). Match.
- `now_ts` threading: `assemble_state(now_ts=...)` → `build_macro(..., now_ts)` → `datetime.fromtimestamp(now_ts, tz=timezone.utc)` in `_format_events`. No clock read in library code. `build_stablecoins` takes no time input (pure history windowing). Match.
- `c1d` shape: rows are `{"c": float, ...}` (from `binance.fetch_candles`); the wiring reads `float(c["c"])` (Task 4), matching the existing structure/perps usage. Match.
- ZeroDivisionError safety: `pearson` raises `ZeroDivisionError` on zero overlap and returns `nan` on zero std; `_corr` catches `(ZeroDivisionError, ValueError)` and maps `nan`→`None`; `build_stablecoins` guards `not d7 or not d30`. `safe()` does NOT catch `ZeroDivisionError`, so this in-compute handling is load-bearing. Consistent.
- Adapter storage pattern: the wiring uses the OPTIONS pattern (`x = safe(...); if x: state[...] = x`) rather than design §3.3's illustrative direct `state["macro"] = safe(...)`, avoiding a `None`-valued block on compute failure. Behaviorally equivalent (a compute failure still records the `_gaps` entry); intentional and noted.

### Placeholder scan

No `TBD`/`TODO`/`implement later`/"add error handling"/"similar to Task N" placeholders. Every code step contains complete, runnable code; every run step names an exact command and expected result.

---

## Execution Handoff

**Plan complete and saved to `docs/superpowers/plans/2026-07-21-context-blocks.md`. Two execution options:**

**1. Subagent-Driven (recommended)** — a fresh subagent per task, review between tasks, fast iteration. Note: Tasks 1 and 5 need network (Yahoo / ForexFactory / DefiLlama reachability); run those where the live endpoints are reachable.

**2. Inline Execution** — execute tasks in this session using executing-plans, batch execution with checkpoints.

**Which approach?**
