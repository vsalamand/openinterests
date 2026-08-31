# Free-Source Data Adapter Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the paid-MMT fetch layer with free, keyless public sources (Binance + Coinbase + Hyperliquid) and assemble the same `state.json` microstructure spine the shipped copywriter/renderer already consume.

**Architecture:** Stdlib-`urllib` HTTP behind two mockable seams (`http.get_json` for GET, `http.post_json` for POST) → three source adapters (`binance`, `coinbase`, `hyperliquid`) that normalize raw JSON into the shapes/units the ported BTCEdge compute expects → reused deterministic compute + rules (`structure`, `flow`, `levels`) → a repointed assembler with honest-gaps that threads a `getter` and a `poster` and adds an optional Hyperliquid cross-venue block. The source-agnostic base (compute, rules, assembler shape, conformance, CLI) is **ported unchanged** from the closed `data-adapters` branch via `git checkout data-adapters -- <path>`; only the fetch is new. Every adapter/compute is tested against recorded fixtures with the HTTP boundary mocked; one opt-in network test fetches real BTC.

**Tech Stack:** Python 3.9+, **stdlib only** (`urllib`, `json`, `os`, `datetime`), `pytest`. No new runtime deps.

## Global Constraints

- STDLIB ONLY at runtime (urllib/json/os/datetime). No new deps. No anthropic/pydantic/requests/httpx.
- No API keys anywhere — all sources are free/keyless/public. Never read MMT_API_KEY (that whole path is deleted).
- Honest gaps: each fetch wrapped in the assembler's `safe()`; a failure records a `_gaps` entry and omits only its dependent block(s); `_gaps` absent when empty; no non-HttpError escapes the guarded fetch.
- Determinism: library code never reads the clock; `now_ts` injected; clock only in the CLI `_cmd_fetch`. Guard every division by `spot` with `if spot else None`.
- Existing Binance-derived perps metrics stay byte-identical (conformance-pinned); Hyperliquid only ADDS fields, and its failure drops only those 4 fields.
- TDD, frequent commits, all default-suite tests offline (mock the http boundary).

---

## File Structure (delta from the ported base)

```
src/openinterests/data/
  __init__.py                 # ported unchanged
  http.py                     # ported + EDIT: add post_json (Hyperliquid POST)
  adapters/
    __init__.py               # ported unchanged
    binance.py                # NEW: fetch_candles/fetch_oi/fetch_funding
    coinbase.py               # NEW: fetch_candles -> [{c}] (premium)
    hyperliquid.py            # NEW: fetch_perp_ctx -> {funding, open_interest_btc, mark_px}
  compute/
    __init__.py               # ported unchanged
    structure.py              # ported unchanged
    flow.py                   # NEW version (drop liq_24h; rename stats->funding; optional hl)
  levels.py                   # ported unchanged
  assemble.py                 # NEW version (repointed to 3 adapters; getter+poster; safe HL)
src/openinterests/__main__.py # ported + EDIT: thread poster; drop symbol= kwarg
scripts/
  record_fixtures.py          # NEW dev-only: capture + trim live JSON into tests/data/fixtures
tests/data/
  __init__.py                 # ported unchanged
  conftest.py                 # NEW simplified (no MMT_API_KEY fixture)
  fixtures/                    # NEW recorded Binance/Coinbase/Hyperliquid JSON
  test_http.py                # ported + EDIT: add post_json tests
  test_structure.py           # ported unchanged
  test_levels.py              # ported unchanged
  test_flow.py                # NEW
  test_binance.py             # NEW
  test_coinbase.py            # NEW
  test_hyperliquid.py         # NEW
  test_assemble.py            # NEW
  test_conformance.py         # ported + EDIT: Binance/Coinbase dispatch + poster
  test_fetch_cli.py           # ported + EDIT: inject getter + poster
  test_fetch_live.py          # ported + EDIT: re-gate on OI_LIVE (opt-in network)
```

Everything ported from `data-adapters` is committed on that closed branch. For a PORTED-UNCHANGED file the instruction *is* the checkout — do not re-paste code that already exists in git. Only NEW or EDITED files carry inline code below.

---

### Task 1: Port compute/rules base + add `http.post_json`, new `flow.py`, simplified `conftest.py`

**Files:**
- Port (checkout, unchanged): `src/openinterests/data/__init__.py`, `src/openinterests/data/compute/__init__.py`, `src/openinterests/data/compute/structure.py`, `src/openinterests/data/levels.py`, `src/openinterests/data/adapters/__init__.py`, `tests/data/__init__.py`, `tests/data/test_structure.py`, `tests/data/test_levels.py`
- Port then EDIT: `src/openinterests/data/http.py`, `tests/data/test_http.py`
- Create (NEW): `src/openinterests/data/compute/flow.py`, `tests/data/test_flow.py`, `tests/data/conftest.py`

**Interfaces:**
- Consumes: nothing (base layer).
- Produces:
  - `http.get_json(url: str, headers: dict | None = None, timeout: float = 25) -> dict` (ported), `http.HttpError` (ported)
  - `http.post_json(url: str, body: dict, headers: dict | None = None, timeout: float = 25) -> dict` (NEW)
  - `compute.structure.build_structure(spot: float, candles_1d: list, candles_4h: list, candles_1h_week: list) -> dict` (ported)
  - `compute.flow.build_perps(candles_4h: list, oi_1d: list, funding: list, spot: float, *, hl: dict | None = None) -> dict` (NEW signature)
  - `compute.flow.build_spot(candles_1h_24h: list, spot: float, coinbase_candles_24h=None) -> dict` (NEW: drops liq handling)
  - `levels.build_levels(structure) -> dict`, `levels.build_derived(structure, levels) -> dict`, `levels.build_referentiels(perps, spot_block) -> dict` (ported)

- [ ] **Step 1: Port the source-agnostic base unchanged**

```bash
git checkout data-adapters -- \
  src/openinterests/data/__init__.py \
  src/openinterests/data/http.py \
  src/openinterests/data/compute/__init__.py \
  src/openinterests/data/compute/structure.py \
  src/openinterests/data/levels.py \
  src/openinterests/data/adapters/__init__.py \
  tests/data/__init__.py \
  tests/data/test_http.py \
  tests/data/test_structure.py \
  tests/data/test_levels.py
```

- [ ] **Step 2: Run the ported structure/levels tests → PASS**

Run: `PYTHONPATH=src python3 -m pytest tests/data/test_structure.py tests/data/test_levels.py -q`
Expected: PASS (these are the reviewed, green ported modules; no source dependency).

- [ ] **Step 3: Create the simplified `tests/data/conftest.py`**

The ported `conftest.py` from `data-adapters` sets `MMT_API_KEY` — we do NOT port it. Overwrite with a no-fixture file so nothing reads a key.

```python
# No autouse fixtures needed: every source is free/keyless.
# (The prior MMT_API_KEY autouse fixture was intentionally dropped — no key is ever read.)
```

- [ ] **Step 4: Write the failing `post_json` tests (append to `tests/data/test_http.py`)**

Append these two tests and add `import urllib.error` near the top imports of the ported file.

```python
def test_post_json_sends_post_body_and_parses():
    from openinterests.data.http import post_json
    captured = {}

    def fake_urlopen(req, timeout=None):
        captured["method"] = req.get_method()
        captured["url"] = req.full_url
        captured["body"] = req.data
        captured["ctype"] = req.headers.get("Content-type")
        return io.BytesIO(json.dumps({"ok": 1}).encode())

    with mock.patch("openinterests.data.http.urllib.request.urlopen", fake_urlopen):
        out = post_json("https://x/info", {"type": "z"})
    assert out == {"ok": 1}
    assert captured["method"] == "POST"
    assert json.loads(captured["body"]) == {"type": "z"}
    assert captured["ctype"] == "application/json"


def test_post_json_wraps_errors():
    from openinterests.data.http import post_json

    def boom(req, timeout=None):
        raise urllib.error.URLError("down")

    with mock.patch("openinterests.data.http.urllib.request.urlopen", boom):
        with pytest.raises(HttpError):
            post_json("https://x/info", {"a": 1})
```

- [ ] **Step 5: Run the new http tests → FAIL**

Run: `PYTHONPATH=src python3 -m pytest tests/data/test_http.py -q`
Expected: FAIL with `ImportError: cannot import name 'post_json'`.

- [ ] **Step 6: Add `post_json` to `src/openinterests/data/http.py`**

Append this function to the ported `http.py` (it already imports `json`, `urllib.error`, `urllib.request` and defines `HttpError`):

```python
def post_json(url: str, body: dict, headers: "dict | None" = None, timeout: float = 25) -> dict:
    data = json.dumps(body).encode()
    h = {"Content-Type": "application/json", **(headers or {})}
    req = urllib.request.Request(url, data=data, headers=h, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.load(r)
    except (urllib.error.URLError, OSError, ValueError) as e:
        raise HttpError(f"POST {url} failed: {e}") from e
```

- [ ] **Step 7: Run the http tests → PASS**

Run: `PYTHONPATH=src python3 -m pytest tests/data/test_http.py -q`
Expected: PASS (both ported get_json tests and both new post_json tests).

- [ ] **Step 8: Write the failing `tests/data/test_flow.py` (NEW)**

This replaces the ported flow test. It pins: `hl=None` produces exactly the five Binance-derived keys (no `liq_24h`, no HL fields); the two cohort behaviours (rising build == expected, decline clamps to 0); `oi_d24h_pct` is the 1-day delta; the four HL cross-venue fields; and `build_spot` cvd sign + coinbase premium + `spot == 0` safety.

```python
from __future__ import annotations
from openinterests.data.compute.flow import build_perps, build_spot


def test_build_perps_hl_none_has_exactly_binance_fields():
    c4 = [{"c": 100000, "vb": 60, "vs": 40}]                 # taker = 60/40 = 1.5
    oi = [{"t": i, "c": c} for i, c in enumerate(
        [900e6, 910e6, 930e6, 950e6, 960e6, 980e6, 990e6, 1000e6])]
    funding = [{"fr": 0.0001}]                               # *100 -> 0.01%
    p = build_perps(c4, oi, funding, spot=100000, hl=None)
    assert set(p.keys()) == {"oi_btc", "oi_d24h_pct", "funding_8h_pct", "taker_4h", "cohort_7d"}
    assert p["oi_btc"] == 10000                              # 1e9 / 1e5
    assert p["taker_4h"] == 1.5
    assert p["funding_8h_pct"] == 0.01
    # cohort base = index -8 = 900e6 ; build = (1000e6 - 900e6)/1e5 = 1000
    assert p["cohort_7d"] == {"btc": 1000}
    # oi_d24h_pct stays the 1-day delta (index -1 vs -2)
    assert p["oi_d24h_pct"] == round((1000e6 - 990e6) / 990e6 * 100, 2)


def test_build_perps_cohort_clamps_on_net_decline():
    oi = [{"t": i, "c": c} for i, c in enumerate([1000e6, 900e6])]
    p = build_perps([{"vb": 1, "vs": 1, "c": 100000}], oi, [{"fr": 0.0}], 100000)
    assert p["cohort_7d"]["btc"] == 0


def test_build_perps_adds_hl_cross_venue_fields():
    c4 = [{"c": 100000, "vb": 60, "vs": 40}]
    oi = [{"t": i, "c": c} for i, c in enumerate([900e6, 1000e6])]
    funding = [{"fr": 0.00005}]                              # binance 8h% = 0.005
    hl = {"funding": 0.0000125, "open_interest_btc": 12000}
    p = build_perps(c4, oi, funding, spot=100000, hl=hl)
    assert p["funding_8h_pct_hl"] == round(0.0000125 * 8 * 100, 6)   # 0.01
    assert p["funding_divergence_pts"] == round(0.01 - 0.005, 6)     # 0.005
    assert p["oi_btc_hl"] == 12000
    assert p["oi_btc_total"] == p["oi_btc"] + 12000


def test_build_spot_cvd_sign_and_premium():
    c1h = [{"c": 100, "vb": 100, "vs": 50}, {"c": 100, "vb": 80, "vs": 30}]  # net = +100
    s = build_spot(c1h, spot=100, coinbase_candles_24h=[{"c": 101}])
    assert s["cvd_24h_btc"] == round(100 / 100, 1)          # +1.0, positive sign
    assert s["coinbase_premium_pct"] == round((101 / 100 - 1) * 100, 3)      # 1.0


def test_build_spot_zero_spot_is_safe():
    out = build_spot([{"c": 0, "vb": 1, "vs": 1}], spot=0, coinbase_candles_24h=[{"c": 101}])
    assert out.get("cvd_24h_btc") is None
    assert "coinbase_premium_pct" not in out                # guarded, not computed
```

- [ ] **Step 9: Run the flow tests → FAIL**

Run: `PYTHONPATH=src python3 -m pytest tests/data/test_flow.py -q`
Expected: FAIL with `ModuleNotFoundError`/`ImportError` (flow.py not yet present).

- [ ] **Step 10: Create `src/openinterests/data/compute/flow.py` (NEW)**

```python
from __future__ import annotations


def build_perps(candles_4h: list, oi_1d: list, funding: list, spot: float, *, hl: "dict | None" = None) -> dict:
    last4 = candles_4h[-1]
    taker = (float(last4["vb"]) / float(last4["vs"])) if float(last4.get("vs", 0)) else None
    oi_now = float(oi_1d[-1]["c"])
    oi_prev = float(oi_1d[-2]["c"]) if len(oi_1d) >= 2 else oi_now
    oi_d = ((oi_now - oi_prev) / oi_prev * 100) if oi_prev else None   # 24h % change
    oi_base = float(oi_1d[-min(len(oi_1d), 8)]["c"])                    # ~7d cohort build base
    cohort_build_btc = round(max(0.0, oi_now - oi_base) / spot) if spot else None
    fr = float(funding[-1]["fr"])
    oi_btc = round(oi_now / spot) if spot else None
    out = {
        "oi_btc": oi_btc,
        "oi_d24h_pct": round(oi_d, 2) if oi_d is not None else None,
        "funding_8h_pct": round(fr * 100, 6),
        "taker_4h": round(taker, 4) if taker is not None else None,
        "cohort_7d": {"btc": cohort_build_btc},
    }
    if hl:
        f_hl = round(float(hl["funding"]) * 8 * 100, 6)
        oi_hl = round(float(hl["open_interest_btc"]))
        out["funding_8h_pct_hl"] = f_hl
        out["funding_divergence_pts"] = round(f_hl - out["funding_8h_pct"], 6)
        out["oi_btc_hl"] = oi_hl
        out["oi_btc_total"] = (oi_btc + oi_hl) if oi_btc is not None else None
    return out


def build_spot(candles_1h_24h: list, spot: float, coinbase_candles_24h=None) -> dict:
    net = sum(float(c.get("vb", 0)) - float(c.get("vs", 0)) for c in candles_1h_24h)
    out = {"cvd_24h_btc": round(net / spot, 1) if spot else None}
    if coinbase_candles_24h and spot:
        cb = float(coinbase_candles_24h[-1]["c"])
        out["coinbase_premium_pct"] = round((cb / spot - 1) * 100, 3)
    return out
```

- [ ] **Step 11: Run the flow tests → PASS**

Run: `PYTHONPATH=src python3 -m pytest tests/data/test_flow.py -q`
Expected: PASS (all five tests).

- [ ] **Step 12: Commit**

```bash
git add src/openinterests/data/__init__.py src/openinterests/data/http.py \
  src/openinterests/data/compute/ src/openinterests/data/levels.py \
  src/openinterests/data/adapters/__init__.py \
  tests/data/__init__.py tests/data/conftest.py tests/data/test_http.py \
  tests/data/test_structure.py tests/data/test_levels.py tests/data/test_flow.py
git commit -m "feat(data): port source-agnostic base; add http.post_json; new flow with hl + no liq_24h"
```

---

### Task 2: `scripts/record_fixtures.py` + capture live fixtures (NETWORK)

**Files:**
- Create (NEW): `scripts/record_fixtures.py`
- Produces (committed): `tests/data/fixtures/binance_klines_1d.json`, `binance_klines_4h.json`, `binance_klines_1h.json`, `binance_klines_1h_spot.json`, `binance_oi_1d.json`, `binance_funding.json`, `coinbase_candles.json`, `hyperliquid_ctx.json`

**Interfaces:**
- Consumes: nothing (dev tool; not imported by any test).
- Produces: the eight trimmed fixture files the adapter/assemble/conformance tests read (seven Binance/Coinbase/Hyperliquid endpoints, with Binance 1h captured for **both** futures and spot markets). This is the **first live reality check** — it confirms every endpoint is reachable and the raw shapes match §3 of the design before any adapter is written.

**Risk note (Binance geo-block):** if `fapi.binance.com` returns 451/403 (geo-block), fall back to `api.binance.com` (spot) and `data-api.binance.vision` (public data mirror) hosts and record the working host here in the plan. The klines shape is identical across hosts; `openInterestHist`/`fundingRate` are futures-only (`fapi`/`data-api` futures path). If only spot mirrors work, capture spot klines and note that OI/funding may require a VPN-run capture — flag it, don't silently skip.

**Fixture size note:** `binance_klines_1d.json` is capped at 60 rows (the assembler asks for ~210d but the fake getter ignores the window), so `structure.ema_1d.200` will resolve to `None` with 60 rows — that is expected and in-spec (the pointer still resolves).

- [ ] **Step 1: Create `scripts/record_fixtures.py` (NEW, stdlib only)**

```python
#!/usr/bin/env python3
"""Dev-only: capture + trim live JSON from the free endpoints into tests/data/fixtures/.

Run once (needs network):  python3 scripts/record_fixtures.py
Not a test — keeps the default suite offline and deterministic.

If Binance geo-blocks (451/403), retry against api.binance.com / data-api.binance.vision
and record the working host in the plan.
"""
from __future__ import annotations

import json
import urllib.request
from pathlib import Path

FIX = Path(__file__).resolve().parent.parent / "tests" / "data" / "fixtures"
FAPI = "https://fapi.binance.com"
SPOT = "https://api.binance.com"
CB = "https://api.exchange.coinbase.com"
HL = "https://api.hyperliquid.xyz/info"
UA = {"User-Agent": "openinterests/0.1"}


def _get(url, headers=None):
    req = urllib.request.Request(url, headers=headers or {})
    with urllib.request.urlopen(req, timeout=25) as r:
        return json.load(r)


def _post(url, body, headers=None):
    data = json.dumps(body).encode()
    h = {"Content-Type": "application/json", **(headers or {})}
    req = urllib.request.Request(url, data=data, headers=h, method="POST")
    with urllib.request.urlopen(req, timeout=25) as r:
        return json.load(r)


def _write(name, obj):
    FIX.mkdir(parents=True, exist_ok=True)
    (FIX / name).write_text(json.dumps(obj, indent=2), encoding="utf-8")
    n = len(obj) if isinstance(obj, list) else 1
    print(f"wrote {name}  (len={n})")


def main():
    _write("binance_klines_1d.json",
           _get(f"{FAPI}/fapi/v1/klines?symbol=BTCUSDT&interval=1d&limit=60"))
    _write("binance_klines_4h.json",
           _get(f"{FAPI}/fapi/v1/klines?symbol=BTCUSDT&interval=4h&limit=18"))
    _write("binance_klines_1h.json",
           _get(f"{FAPI}/fapi/v1/klines?symbol=BTCUSDT&interval=1h&limit=48"))
    _write("binance_klines_1h_spot.json",
           _get(f"{SPOT}/api/v3/klines?symbol=BTCUSDT&interval=1h&limit=48"))
    _write("binance_oi_1d.json",
           _get(f"{FAPI}/futures/data/openInterestHist?symbol=BTCUSDT&period=1d&limit=10"))
    _write("binance_funding.json",
           _get(f"{FAPI}/fapi/v1/fundingRate?symbol=BTCUSDT&limit=10"))
    _write("coinbase_candles.json",
           _get(f"{CB}/products/BTC-USD/candles?granularity=3600", headers=UA))
    _write("hyperliquid_ctx.json",
           _post(HL, {"type": "metaAndAssetCtxs"}))


if __name__ == "__main__":
    main()
```

- [ ] **Step 2: Run it to capture REAL data (NETWORK)**

Run: `python3 scripts/record_fixtures.py`
Expected: eight `wrote …` lines. If Binance 451/403s, apply the fallback host in the risk note above, re-run, and record the working host.

- [ ] **Step 3: Sanity-eyeball the captured shapes**

Confirm `binance_klines_1d.json[0]` is a 12-element array; `binance_oi_1d.json[0]` has `sumOpenInterestValue`/`timestamp`; `binance_funding.json[0]` has `fundingRate`; `coinbase_candles.json[0]` is a 6-element array; `hyperliquid_ctx.json` is a 2-element array `[meta, ctxs]` where `meta["universe"]` contains a `{"name": "BTC"}`.

- [ ] **Step 4: Commit the dev tool + fixtures**

```bash
git add scripts/record_fixtures.py tests/data/fixtures/
git commit -m "chore(data): add record_fixtures dev tool + capture trimmed live fixtures"
```

---

### Task 3: Binance adapter

**Files:**
- Create (NEW): `src/openinterests/data/adapters/binance.py`
- Test (NEW): `tests/data/test_binance.py`

**Interfaces:**
- Consumes: `http.get_json` (default `getter`); fixtures from Task 2.
- Produces:
  - `binance.fetch_candles(interval, from_ts, to_ts, *, symbol="BTCUSDT", market="fapi", getter=get_json) -> list[{t,o,h,l,c,vb,vs}]` — `market="fapi"` (default) hits `fapi.binance.com/fapi/v1/klines` (structure/perps); `market="spot"` hits `api.binance.com/api/v3/klines` (spot-block CVD)
  - `binance.fetch_oi(period, from_ts, to_ts, *, symbol="BTCUSDT", getter=get_json) -> list[{t,c}]`
  - `binance.fetch_funding(from_ts, to_ts, *, symbol="BTCUSDT", getter=get_json) -> list[{fr}]`
  - `from_ts`/`to_ts` are **seconds** (converted to ms internally) so the assembler's window math is unchanged.

- [ ] **Step 1: Write the failing `tests/data/test_binance.py` (NEW)**

```python
from __future__ import annotations
import json
from pathlib import Path

from openinterests.data.adapters import binance

FIX = Path(__file__).resolve().parent / "fixtures"


def _fix(name):
    return json.loads((FIX / name).read_text())


def _getter_for(name):
    def g(url, headers=None, timeout=25):
        return _fix(name)
    return g


def test_fetch_candles_normalizes_kline():
    raw = _fix("binance_klines_4h.json")
    out = binance.fetch_candles("4h", 1_700_000_000, 1_700_100_000,
                                getter=_getter_for("binance_klines_4h.json"))
    r0 = raw[0]
    assert out[0]["t"] == int(r0[0]) // 1000          # ms -> s
    assert out[0]["o"] == float(r0[1])
    assert out[0]["h"] == float(r0[2])
    assert out[0]["l"] == float(r0[3])
    assert out[0]["c"] == float(r0[4])
    assert out[0]["vb"] == float(r0[9])               # taker buy base (index 9)
    assert out[0]["vs"] == float(r0[5]) - float(r0[9])  # volume - taker buy base
    assert len(out) == len(raw)


def test_fetch_candles_builds_ms_window_url():
    seen = {}

    def g(url, headers=None, timeout=25):
        seen["url"] = url
        return []

    binance.fetch_candles("1h", 1000, 2000, getter=g)
    assert "interval=1h" in seen["url"]
    assert "startTime=1000000" in seen["url"]          # 1000 * 1000
    assert "endTime=2000000" in seen["url"]


def test_fetch_candles_market_selects_host():
    seen = {}

    def g(url, headers=None, timeout=25):
        seen.setdefault("urls", []).append(url)
        return []

    binance.fetch_candles("1h", 1000, 2000, getter=g)                 # default -> futures
    binance.fetch_candles("1h", 1000, 2000, market="fapi", getter=g)  # explicit futures
    binance.fetch_candles("1h", 1000, 2000, market="spot", getter=g)  # spot
    assert "fapi.binance.com/fapi/v1/klines" in seen["urls"][0]
    assert "fapi.binance.com/fapi/v1/klines" in seen["urls"][1]
    assert "api.binance.com/api/v3/klines" in seen["urls"][2]


def test_fetch_oi_emits_usd_notional():
    raw = _fix("binance_oi_1d.json")
    out = binance.fetch_oi("1d", 0, 1, getter=_getter_for("binance_oi_1d.json"))
    x0 = raw[0]
    assert out[0]["c"] == float(x0["sumOpenInterestValue"])   # USD notional, NOT the BTC figure
    assert out[0]["t"] == int(x0["timestamp"]) // 1000


def test_fetch_funding_maps_rate():
    raw = _fix("binance_funding.json")
    out = binance.fetch_funding(0, 1, getter=_getter_for("binance_funding.json"))
    assert out[0]["fr"] == float(raw[0]["fundingRate"])
```

- [ ] **Step 2: Run → FAIL**

Run: `PYTHONPATH=src python3 -m pytest tests/data/test_binance.py -q`
Expected: FAIL with `ImportError` (binance module absent).

- [ ] **Step 3: Create `src/openinterests/data/adapters/binance.py` (NEW)**

```python
from __future__ import annotations

from openinterests.data.http import get_json

FAPI = "https://fapi.binance.com/fapi/v1/klines"
SPOT = "https://api.binance.com/api/v3/klines"
FAPI_HOST = "https://fapi.binance.com"


def fetch_candles(interval, from_ts, to_ts, *, symbol="BTCUSDT", market="fapi", getter=get_json) -> list:
    base = SPOT if market == "spot" else FAPI
    url = (f"{base}?symbol={symbol}&interval={interval}"
           f"&startTime={from_ts * 1000}&endTime={to_ts * 1000}&limit=1500")
    out = []
    for r in getter(url):
        vol = float(r[5]); tbb = float(r[9])
        out.append({"t": int(r[0]) // 1000, "o": float(r[1]), "h": float(r[2]),
                    "l": float(r[3]), "c": float(r[4]), "vb": tbb, "vs": vol - tbb})
    return out


def fetch_oi(period, from_ts, to_ts, *, symbol="BTCUSDT", getter=get_json) -> list:
    url = (f"{FAPI_HOST}/futures/data/openInterestHist?symbol={symbol}&period={period}"
           f"&startTime={from_ts * 1000}&endTime={to_ts * 1000}&limit=500")
    return [{"t": int(x["timestamp"]) // 1000, "c": float(x["sumOpenInterestValue"])}
            for x in getter(url)]


def fetch_funding(from_ts, to_ts, *, symbol="BTCUSDT", getter=get_json) -> list:
    url = (f"{FAPI}/fapi/v1/fundingRate?symbol={symbol}"
           f"&startTime={from_ts * 1000}&endTime={to_ts * 1000}&limit=1000")
    return [{"fr": float(x["fundingRate"])} for x in getter(url)]
```

- [ ] **Step 4: Run → PASS**

Run: `PYTHONPATH=src python3 -m pytest tests/data/test_binance.py -q`
Expected: PASS (all four tests).

- [ ] **Step 5: Commit**

```bash
git add src/openinterests/data/adapters/binance.py tests/data/test_binance.py
git commit -m "feat(data): binance adapter (klines/OI-USD/funding normalization)"
```

---

### Task 4: Coinbase adapter

**Files:**
- Create (NEW): `src/openinterests/data/adapters/coinbase.py`
- Test (NEW): `tests/data/test_coinbase.py`

**Interfaces:**
- Consumes: `http.get_json` (default `getter`, called with `headers=_UA`); `tests/data/fixtures/coinbase_candles.json`.
- Produces: `coinbase.fetch_candles(*, product="BTC-USD", getter=get_json) -> list[{c}]` — 24 hourly closes, **oldest-last**, so `build_spot` reads `[-1]["c"]` as the most recent close.

- [ ] **Step 1: Write the failing `tests/data/test_coinbase.py` (NEW)**

```python
from __future__ import annotations
import json
from pathlib import Path

from openinterests.data.adapters import coinbase

FIX = Path(__file__).resolve().parent / "fixtures"


def test_fetch_candles_oldest_last_and_ua_header():
    raw = json.loads((FIX / "coinbase_candles.json").read_text())  # newest-first [[t,l,h,o,c,v],...]

    def g(url, headers=None, timeout=25):
        assert headers and "User-Agent" in headers          # Coinbase 403s without one
        return raw

    out = coinbase.fetch_candles(getter=g)
    assert all(set(d) == {"c"} for d in out)
    assert len(out) <= 24
    latest = max(raw, key=lambda r: r[0])                    # most recent by time
    assert out[-1]["c"] == float(latest[4])                  # close is index 4, oldest-last
```

- [ ] **Step 2: Run → FAIL**

Run: `PYTHONPATH=src python3 -m pytest tests/data/test_coinbase.py -q`
Expected: FAIL with `ImportError`.

- [ ] **Step 3: Create `src/openinterests/data/adapters/coinbase.py` (NEW)**

```python
from __future__ import annotations

from openinterests.data.http import get_json

CB = "https://api.exchange.coinbase.com"
_UA = {"User-Agent": "openinterests/0.1"}


def fetch_candles(*, product="BTC-USD", getter=get_json) -> list:
    url = f"{CB}/products/{product}/candles?granularity=3600"
    rows = getter(url, headers=_UA)               # [[time, low, high, open, close, vol], ...] newest-first
    rows = sorted(rows, key=lambda r: r[0])       # oldest-first
    return [{"c": float(r[4])} for r in rows[-24:]]
```

- [ ] **Step 4: Run → PASS**

Run: `PYTHONPATH=src python3 -m pytest tests/data/test_coinbase.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/openinterests/data/adapters/coinbase.py tests/data/test_coinbase.py
git commit -m "feat(data): coinbase adapter (hourly closes, oldest-last, UA header)"
```

---

### Task 5: Hyperliquid adapter

**Files:**
- Create (NEW): `src/openinterests/data/adapters/hyperliquid.py`
- Test (NEW): `tests/data/test_hyperliquid.py`

**Interfaces:**
- Consumes: `http.post_json` (default `poster`).
- Produces: `hyperliquid.fetch_perp_ctx(*, coin="BTC", poster=post_json) -> {funding: float, open_interest_btc: float, mark_px: float}` — locates BTC by index in `universe`, not by assumed position.

**Note:** the test uses a **hand-built** minimal `metaAndAssetCtxs` payload with BTC placed *after* two other coins, so the by-index lookup is proven deterministically regardless of the real universe order. (The real recorded `hyperliquid_ctx.json` is exercised end-to-end in Task 6's assemble test.)

- [ ] **Step 1: Write the failing `tests/data/test_hyperliquid.py` (NEW)**

```python
from __future__ import annotations

from openinterests.data.adapters import hyperliquid


def test_fetch_perp_ctx_finds_btc_by_index():
    universe = [{"name": "ETH"}, {"name": "SOL"}, {"name": "BTC"}]   # BTC not at position 0
    ctxs = [
        {"funding": "0.00001", "openInterest": "1.0", "markPx": "3000"},
        {"funding": "0.00002", "openInterest": "2.0", "markPx": "150"},
        {"funding": "0.0000125", "openInterest": "12000", "markPx": "65000"},
    ]
    payload = [{"universe": universe}, ctxs]

    def poster(url, body, headers=None, timeout=25):
        assert body == {"type": "metaAndAssetCtxs"}
        return payload

    out = hyperliquid.fetch_perp_ctx(poster=poster)
    assert out == {"funding": 1.25e-05, "open_interest_btc": 12000.0, "mark_px": 65000.0}
    assert all(isinstance(v, float) for v in out.values())
```

- [ ] **Step 2: Run → FAIL**

Run: `PYTHONPATH=src python3 -m pytest tests/data/test_hyperliquid.py -q`
Expected: FAIL with `ImportError`.

- [ ] **Step 3: Create `src/openinterests/data/adapters/hyperliquid.py` (NEW)**

```python
from __future__ import annotations

from openinterests.data.http import post_json

HL = "https://api.hyperliquid.xyz/info"


def fetch_perp_ctx(*, coin="BTC", poster=post_json) -> dict:
    data = poster(HL, {"type": "metaAndAssetCtxs"})
    universe = data[0]["universe"]
    ctxs = data[1]
    idx = next(i for i, u in enumerate(universe) if u["name"] == coin)
    ctx = ctxs[idx]
    return {"funding": float(ctx["funding"]),
            "open_interest_btc": float(ctx["openInterest"]),
            "mark_px": float(ctx["markPx"])}
```

- [ ] **Step 4: Run → PASS**

Run: `PYTHONPATH=src python3 -m pytest tests/data/test_hyperliquid.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/openinterests/data/adapters/hyperliquid.py tests/data/test_hyperliquid.py
git commit -m "feat(data): hyperliquid adapter (BTC-by-index metaAndAssetCtxs extraction)"
```

---

### Task 6: Assembler rewire (integration)

**Files:**
- Create (NEW, replaces ported): `src/openinterests/data/assemble.py`
- Test (NEW): `tests/data/test_assemble.py`

**Interfaces:**
- Consumes: `binance.fetch_candles/fetch_oi/fetch_funding`, `coinbase.fetch_candles`, `hyperliquid.fetch_perp_ctx`, `build_structure`, `build_perps(*, hl=…)`, `build_spot`, `build_levels/build_derived/build_referentiels`, `http.get_json`, `http.post_json`, `http.HttpError`.
- Produces: `assemble_state(*, now_ts: int, getter=get_json, poster=post_json) -> dict` — no `symbol` kwarg (dropped). Blocks: `ts`, `structure`, `perps`, `spot`, `levels`, `derived`, `referentiels`, optional `_gaps`.

- [ ] **Step 1: Write the failing `tests/data/test_assemble.py` (NEW)**

```python
from __future__ import annotations
import json
from pathlib import Path

from openinterests.data.assemble import assemble_state
from openinterests.data.http import HttpError

FIX = Path(__file__).resolve().parent / "fixtures"
NOW = 1721043200


def _load(name):
    return json.loads((FIX / name).read_text())


def _getter(url, headers=None, timeout=25):
    if "/openInterestHist" in url:
        return _load("binance_oi_1d.json")
    if "/fundingRate" in url:
        return _load("binance_funding.json")
    if "api.binance.com/api/v3/klines" in url:    # spot market 1h -> spot-block CVD
        return _load("binance_klines_1h_spot.json")
    if "fapi.binance.com" in url and "/klines" in url:
        if "interval=1d" in url:
            return _load("binance_klines_1d.json")
        if "interval=4h" in url:
            return _load("binance_klines_4h.json")
        if "interval=1h" in url:
            return _load("binance_klines_1h.json")
    if "/candles" in url:                     # coinbase premium
        return _load("coinbase_candles.json")
    raise AssertionError(url)


def _poster(url, body, headers=None, timeout=25):
    return _load("hyperliquid_ctx.json")


def test_core_blocks_no_gaps_and_hl_fields():
    state = assemble_state(now_ts=NOW, getter=_getter, poster=_poster)
    assert state["ts"].startswith("20")
    for b in ("structure", "perps", "spot", "levels", "derived", "referentiels"):
        assert b in state, state.get("_gaps")
    assert "_gaps" not in state
    p = state["perps"]
    for f in ("funding_8h_pct_hl", "funding_divergence_pts", "oi_btc_hl", "oi_btc_total"):
        assert f in p


def test_funding_failure_drops_only_perps():
    def bad(url, headers=None, timeout=25):
        if "/fundingRate" in url:
            raise HttpError("boom")
        return _getter(url, headers, timeout)

    state = assemble_state(now_ts=NOW, getter=bad, poster=_poster)
    assert "perps" not in state
    assert "structure" in state and "spot" in state and "levels" in state
    assert any("funding" in g for g in state["_gaps"])


def test_hyperliquid_failure_is_non_critical():
    def bad_poster(url, body, headers=None, timeout=25):
        raise HttpError("hl down")

    state = assemble_state(now_ts=NOW, getter=_getter, poster=bad_poster)
    assert "perps" in state                    # Binance-only perps survives
    p = state["perps"]
    assert "oi_btc" in p and "funding_8h_pct" in p
    assert "funding_8h_pct_hl" not in p         # the 4 cross-venue fields are dropped
    assert "oi_btc_total" not in p
    assert any("hyperliquid" in g for g in state["_gaps"])
```

- [ ] **Step 2: Run → FAIL**

Run: `PYTHONPATH=src python3 -m pytest tests/data/test_assemble.py -q`
Expected: FAIL — the ported `assemble.py` still imports `mmt` / takes `symbol=` / passes `stats`; assertions on HL fields and the new dispatch fail (or import errors on the removed adapter).

- [ ] **Step 3: Create `src/openinterests/data/assemble.py` (NEW, replaces ported)**

```python
from __future__ import annotations

from datetime import datetime, timezone

from openinterests.data.http import get_json, post_json, HttpError
from openinterests.data.adapters import binance, coinbase, hyperliquid
from openinterests.data.compute.structure import build_structure
from openinterests.data.compute.flow import build_perps, build_spot
from openinterests.data.levels import build_levels, build_derived, build_referentiels

_DAY = 86400


def _iso(now_ts: int) -> str:
    return datetime.fromtimestamp(now_ts, tz=timezone.utc).strftime("%Y-%m-%dT%H:%MZ")


def assemble_state(*, now_ts: int, getter=get_json, poster=post_json) -> dict:
    gaps: list = []
    state: dict = {"ts": _iso(now_ts)}

    def safe(label, fn):
        try:
            return fn()
        except HttpError as e:
            gaps.append(f"{label}: {e}")
            return None

    c1d = safe("candles_1d", lambda: binance.fetch_candles("1d", now_ts - 210 * _DAY, now_ts, getter=getter))
    c4h = safe("candles_4h", lambda: binance.fetch_candles("4h", now_ts - 3 * _DAY, now_ts, getter=getter))
    c1h = safe("candles_1h", lambda: binance.fetch_candles("1h", now_ts - 7 * _DAY, now_ts, getter=getter))
    c1h_spot = safe("candles_spot_1h",
                    lambda: binance.fetch_candles("1h", now_ts - _DAY, now_ts, market="spot", getter=getter))
    oi = safe("oi", lambda: binance.fetch_oi("1d", now_ts - 8 * _DAY, now_ts, getter=getter))
    funding = safe("funding", lambda: binance.fetch_funding(now_ts - 3 * _DAY, now_ts, getter=getter))
    hl = safe("hyperliquid", lambda: hyperliquid.fetch_perp_ctx(poster=poster))

    spot = float(c4h[-1]["c"]) if c4h else (float(c1h[-1]["c"]) if c1h else None)

    if c1d and c4h and c1h and spot is not None:
        state["structure"] = build_structure(spot, c1d, c4h, c1h)
    else:
        gaps.append("structure: insufficient candle data")

    if c4h and oi and funding and spot is not None:
        state["perps"] = build_perps(c4h, oi, funding, spot, hl=hl)
    else:
        gaps.append("perps: missing oi/funding/candles")

    if c1h and spot is not None:
        # spot-block CVD prefers Binance spot-market klines; falls back to futures 1h only
        # if the spot fetch failed (the gap is already recorded by safe()). The `spot` price
        # for the ratio still comes from the last futures close (unchanged).
        sp = c1h_spot or [c for c in c1h if c["t"] >= now_ts - _DAY] or c1h[-24:]
        cb = safe("coinbase", lambda: coinbase.fetch_candles(getter=getter))
        state["spot"] = build_spot(sp, spot, coinbase_candles_24h=cb)

    if "structure" in state:
        lv = build_levels(state["structure"])
        state["levels"] = lv
        state["derived"] = build_derived(state["structure"], lv)
        state["referentiels"] = build_referentiels(state.get("perps", {}), state.get("spot", {}))

    if gaps:
        state["_gaps"] = gaps
    return state
```

- [ ] **Step 4: Run → PASS**

Run: `PYTHONPATH=src python3 -m pytest tests/data/test_assemble.py -q`
Expected: PASS (core blocks + HL fields; funding-failure honest gap; HL non-critical drop).

- [ ] **Step 5: Commit**

```bash
git add src/openinterests/data/assemble.py tests/data/test_assemble.py
git commit -m "feat(data): repoint assembler to binance/coinbase + safe() hyperliquid add-on"
```

---

### Task 7: Conformance + fetch CLI

**Files:**
- Port then EDIT: `tests/data/test_conformance.py`
- Port then EDIT: `src/openinterests/__main__.py`
- Port then EDIT: `tests/data/test_fetch_cli.py`

**Interfaces:**
- Consumes: `assemble_state(*, now_ts, getter, poster)` (Task 6), the exemplar spine pointers, `resolve_pointer`, `_norm` legacy-suffix normalizer (all ported).
- Produces:
  - `main(argv=None, input_fn=input, getter=_default_getter, poster=_default_poster) -> int` where `_default_getter=get_json`, `_default_poster=post_json`.
  - `_cmd_fetch(args, getter, poster)` → `assemble_state(now_ts=now_ts, getter=getter, poster=poster)` (no `symbol=`).

- [ ] **Step 1: Port the conformance + CLI files**

```bash
git checkout data-adapters -- \
  tests/data/test_conformance.py \
  src/openinterests/__main__.py \
  tests/data/test_fetch_cli.py
```

- [ ] **Step 2: EDIT `tests/data/test_conformance.py` — swap the MMT dispatch for Binance/Coinbase + add a poster**

Replace the `MAP`/`_dispatch()` block. Delete the old `MAP = {...}` line and the old `_dispatch()`; insert Binance/Coinbase dispatch and a poster, then update the single `assemble_state(...)` call to pass both. (The coinbase branch is required so `spot.coinbase_premium_pct` resolves.) Keep `_norm`, `SPINE_BLOCKS`, `_exemplar_pointers`, and the two test functions unchanged except the call.

```python
def _load(name):
    return json.loads((FIX / name).read_text())


def _getter(url, headers=None, timeout=25):
    if "/openInterestHist" in url:
        return _load("binance_oi_1d.json")
    if "/fundingRate" in url:
        return _load("binance_funding.json")
    if "api.binance.com/api/v3/klines" in url:    # spot market 1h -> spot-block CVD
        return _load("binance_klines_1h_spot.json")
    if "fapi.binance.com" in url and "/klines" in url:
        if "interval=1d" in url:
            return _load("binance_klines_1d.json")
        if "interval=4h" in url:
            return _load("binance_klines_4h.json")
        if "interval=1h" in url:
            return _load("binance_klines_1h.json")
    if "/candles" in url:
        return _load("coinbase_candles.json")
    raise AssertionError(url)


def _poster(url, body, headers=None, timeout=25):
    return _load("hyperliquid_ctx.json")
```

Then change the call inside `test_assembled_state_resolves_spine_pointers`:

```python
    state = assemble_state(now_ts=1721043200, getter=_getter, poster=_poster)
```

- [ ] **Step 3: EDIT `src/openinterests/__main__.py` — thread the poster, drop `symbol=`**

Change the http import line:

```python
from openinterests.data.http import get_json as _default_getter, post_json as _default_poster
```

Change `_cmd_fetch` to accept + forward the poster and drop `symbol=`:

```python
def _cmd_fetch(args, getter, poster) -> int:
    if args.asset.upper() != "BTC":
        print(f"unsupported asset {args.asset!r}: only BTC is available in this MVP")
        return 2
    now_ts = args.now if args.now is not None else int(time.time())
    state = assemble_state(now_ts=now_ts, getter=getter, poster=poster)
    Path(args.out).write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    gaps = state.get("_gaps") or []
    print(f"WROTE {args.out}  blocks={[k for k in state if not k.startswith('_') and k!='ts']}  gaps={len(gaps)}")
    for g in gaps:
        print("  -", g)
    return 0
```

Change `main`'s signature and the fetch dispatch line:

```python
def main(argv=None, input_fn=input, getter=_default_getter, poster=_default_poster) -> int:
```

```python
    if args.cmd == "fetch":
        return _cmd_fetch(args, getter, poster)
```

(Leave the `render` subcommand, arg parsing, and `--asset != BTC` guard otherwise unchanged.)

- [ ] **Step 4: EDIT `tests/data/test_fetch_cli.py` — inject getter + poster with fixtures**

Replace the old `MAP`/`_getter` with the Binance/Coinbase dispatch and a poster, and pass both into `main`.

```python
from __future__ import annotations
import json
from pathlib import Path

from openinterests.__main__ import main

FIX = Path(__file__).resolve().parent / "fixtures"


def _load(name):
    return json.loads((FIX / name).read_text())


def _getter(url, headers=None, timeout=25):
    if "/openInterestHist" in url:
        return _load("binance_oi_1d.json")
    if "/fundingRate" in url:
        return _load("binance_funding.json")
    if "api.binance.com/api/v3/klines" in url:    # spot market 1h -> spot-block CVD
        return _load("binance_klines_1h_spot.json")
    if "fapi.binance.com" in url and "/klines" in url:
        if "interval=1d" in url:
            return _load("binance_klines_1d.json")
        if "interval=4h" in url:
            return _load("binance_klines_4h.json")
        if "interval=1h" in url:
            return _load("binance_klines_1h.json")
    if "/candles" in url:
        return _load("coinbase_candles.json")
    raise AssertionError(url)


def _poster(url, body, headers=None, timeout=25):
    return _load("hyperliquid_ctx.json")


def test_fetch_writes_state(tmp_path):
    out = tmp_path / "state.json"
    rc = main(["fetch", "--asset", "BTC", "--out", str(out), "--now", "1721043200"],
              getter=_getter, poster=_poster)
    assert rc == 0
    state = json.loads(out.read_text())
    assert state["ts"].startswith("20")
    assert "structure" in state and "levels" in state
```

- [ ] **Step 5: Run the full default suite → PASS**

Run: `PYTHONPATH=src python3 -m pytest tests/ -q`
Expected: PASS, zero network calls (the opt-in live test in Task 8 skips without `OI_LIVE`). Conformance reports `missing` empty.

- [ ] **Step 6: Commit**

```bash
git add tests/data/test_conformance.py src/openinterests/__main__.py tests/data/test_fetch_cli.py
git commit -m "feat(data): repoint conformance + fetch CLI to free sources (getter+poster)"
```

---

### Task 8: Network-gated live smoke + REAL fetch

**Files:**
- Port then EDIT: `tests/data/test_fetch_live.py`

**Interfaces:**
- Consumes: the real `assemble_state(now_ts=int(time.time()))` (no injected getter/poster → real `get_json`/`post_json`).
- Produces: an opt-in network test gated on `OI_LIVE=1` (replaces the `MMT_API_KEY` gate).

- [ ] **Step 1: Port the live test**

```bash
git checkout data-adapters -- tests/data/test_fetch_live.py
```

- [ ] **Step 2: EDIT `tests/data/test_fetch_live.py` — re-gate on `OI_LIVE` and assert free-source sanity**

Overwrite the file with:

```python
from __future__ import annotations
import os
import time

import pytest

pytestmark = pytest.mark.skipif(
    not os.environ.get("OI_LIVE"),
    reason="live network fetch, opt-in (set OI_LIVE=1)",
)


def test_live_fetch_produces_microstructure():
    from openinterests.data.assemble import assemble_state
    state = assemble_state(now_ts=int(time.time()))
    assert "structure" in state, state.get("_gaps")
    assert state["structure"]["spot_usd"] and state["structure"]["spot_usd"] > 0
    assert "perps" in state and state["perps"]["funding_8h_pct"] is not None
    # Hyperliquid is non-critical: either the cross-venue total is present, or a gap explains it
    assert ("oi_btc_total" in state["perps"]) or any("hyperliquid" in g for g in state.get("_gaps", []))
    assert "levels" in state and state["levels"]["bull_trigger_usd"]
```

- [ ] **Step 3: Confirm it SKIPS in the default suite**

Run: `PYTHONPATH=src python3 -m pytest tests/ -q`
Expected: PASS with the live test skipped (no network).

- [ ] **Step 4: Run the live smoke (NETWORK) → PASS**

Run: `PYTHONPATH=src OI_LIVE=1 python3 -m pytest tests/data/test_fetch_live.py -q`
Expected: PASS against real Binance + Coinbase + Hyperliquid. If Binance is geo-blocked, apply the Task 2 host fallback in `binance.py`/`coinbase.py` and re-run.

- [ ] **Step 5: Run a REAL end-to-end fetch and eyeball units/scale**

Run: `PYTHONPATH=src python3 -m openinterests fetch --asset BTC --out /tmp/BTC-state.json`
Then open `/tmp/BTC-state.json` and sanity-check against the exemplar:
- `perps.funding_8h_pct` ~ ±0.01 (percent, small)
- `perps.oi_btc` plausible (~100k–800k BTC-equivalent) — if it is off by a factor of ~`spot`, the OI adapter emitted the BTC figure instead of `sumOpenInterestValue`; fix `binance.fetch_oi`.
- `perps.funding_divergence_pts` small; `perps.oi_btc_total` ≈ `oi_btc + oi_btc_hl`
- `spot.coinbase_premium_pct` a small percentage; `spot.cvd_24h_btc` sign matches recent flow
If any unit is off, fix the adapter and re-run steps 4–5.

- [ ] **Step 6: Commit**

```bash
git add tests/data/test_fetch_live.py
git commit -m "test(data): re-gate live smoke on OI_LIVE (opt-in network, no key)"
```

---

## Self-Review

**1. Spec coverage (design section → task):**

| Design section | Task(s) |
|---|---|
| §2 Reused-as-is (http/structure/levels/adapters `__init__`, tests) | Task 1 (ported unchanged) |
| §2 `post_json` sibling on `http.py` | Task 1 |
| §2/§3.4 `flow.py` edits (drop `liq_24h`; optional `hl`) | Task 1 (new flow.py + test_flow.py) |
| §2 Dropped MMT (`adapters/mmt.py`, its fixtures, `test_mmt.py`, `MMT_API_KEY` conftest) | Not ported; Task 1 writes the simplified `conftest.py` |
| §3 / §6 recorded fixtures (small dev script) | Task 2 (`record_fixtures.py` + capture) |
| §3.1 Binance kline/OI-USD/funding normalization (ms→s, USD notional) | Task 3 |
| §3 source table: **spot** candles from `api.binance.com/api/v3/klines`, **perp** candles from `fapi.binance.com` | Task 3 (`market` param) + Task 6 (spot-block uses `market="spot"`; structure/perps stay futures) |
| §3.1 Coinbase candles → `[{c}]` oldest-last | Task 4 |
| §3.3 Hyperliquid BTC-by-index `{funding, open_interest_btc, mark_px}` | Task 5 |
| §2/§3.4/§4 Assembler repoint + `safe()` HL + honest gaps | Task 6 |
| §3.4 additive cross-venue fields (×8 funding, divergence, `oi_btc_hl`, `oi_btc_total`) | Task 1 (compute) + Task 6 (wiring/tests) |
| §4 Honest-gaps contract (non-critical HL) | Task 6 (funding-drop + HL-drop tests) |
| §6 Conformance unchanged + CLI | Task 7 |
| §6 Live smoke network-gated (not key-gated) | Task 8 |
| §5 Scope: spine only (`options`/macro/stablecoins deferred) | Respected — no adapter beyond the three |

**2. Type consistency:**
- `assemble_state(*, now_ts, getter=get_json, poster=post_json) -> dict` — defined Task 6; consumed identically in Task 7 (conformance + `_cmd_fetch`) and Task 8 (live, defaults). No `symbol=` anywhere (dropped from the ported CLI in Task 7). ✔
- `build_perps(candles_4h, oi_1d, funding, spot, *, hl=None) -> dict` — defined Task 1; called in Task 6 as `build_perps(c4h, oi, funding, spot, hl=hl)`; exercised in Task 1 test with/without `hl`. ✔
- `build_spot(candles_1h_24h, spot, coinbase_candles_24h=None) -> dict` — defined Task 1; called in Task 6 with `coinbase_candles_24h=cb`. ✔
- Adapter fetch signatures — `binance.fetch_candles(..., market="fapi", getter=…)` / `fetch_oi` / `fetch_funding(..., getter=…)` (Task 3), `coinbase.fetch_candles(*, getter=…)` (Task 4), `hyperliquid.fetch_perp_ctx(*, poster=…)` (Task 5) — all called with matching kwargs in Task 6's `assemble.py`; `market="spot"` is passed only for the spot-block 1h fetch, default `"fapi"` everywhere else. ✔
- `hl` dict keys produced by Task 5 (`funding`, `open_interest_btc`, `mark_px`) match the keys Task 1's `build_perps` reads (`hl["funding"]`, `hl["open_interest_btc"]`). ✔
- Host-aware URL-substring dispatch (`/openInterestHist`, `/fundingRate`, `api.binance.com/api/v3/klines`→spot 1h, `fapi.binance.com`+`interval=`→futures kline, `/candles`→coinbase) is identical across Task 6 (assemble), Task 7 (conformance + CLI). The spot-vs-futures split disambiguates on the full path `api.binance.com/api/v3/klines` (the futures URL `fapi.binance.com/fapi/v1/klines` never contains `/api/v3/klines`). ✔

**3. Placeholder scan:** No TBD/TODO/"handle edge cases"/"similar to Task N"/uncoded steps. Every code step carries complete code; every ported-unchanged file is a checkout (DRY — code already in git); every run step states an exact command and expected PASS/FAIL.

**Futures-vs-spot candle split (reconciled to the design):** Design §3's source table (line 68) requires **spot** candles from `api.binance.com/api/v3/klines` and **perp** candles from `fapi.binance.com/fapi/v1/klines`. The plan honours that split: `binance.fetch_candles` takes a `market` param (Task 3) whose default `"fapi"` keeps `structure` and `perps` on the futures host (byte-identical to before), while the assembler fetches a dedicated `market="spot"` 1h set (`candles_spot_1h`, Task 6) and feeds the `spot` block's `cvd_24h_btc` from it — falling back to futures 1h only if the spot fetch fails (honest-gap recorded by `safe()`). The `spot` **price** used for every `/spot` ratio still comes from the last futures close (unchanged). `record_fixtures.py` captures `binance_klines_1h_spot.json` (Task 2), and the fake getters dispatch spot-vs-futures by host (Tasks 6/7). The earlier spot-source contradiction between the design table and the supplied code is therefore resolved in favour of the design.

---

*End of plan — Free-Source Data Adapter.*
