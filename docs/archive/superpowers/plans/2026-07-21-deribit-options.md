# Deribit Options Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add an `options` block to the assembled `state.json` from a single keyless Deribit fetch, with the full options read-out (max_pain, gamma flip, GEX, 25Δ skew 7d/30d, ATM IV term, breakeven, front OI), computed with a stdlib-only Black-Scholes port.

**Architecture:** A new Deribit adapter fetches the public option chain and returns clock-free normalized rows; a new `compute/options.py` ports the BTCEdge Black-Scholes math verbatim in structure and computes the read-out from those rows plus an injected `now_ts`; the assembler wires it in behind the existing `safe()` gap-guard so a Deribit failure omits only the `options` block. This drops into the existing free-source seam with no infra change.

**Tech Stack:** Python 3, standard library only (`math`, `json`, `re`, `urllib`, `datetime`), pytest. Black-Scholes normal CDF via `math.erf`. No scipy/numpy/new dependencies.

## Global Constraints

- STDLIB ONLY (`math`/`json`/`re`/`urllib`/`datetime`). No scipy/numpy/new deps. Black-Scholes via `math.erf` normal CDF.
- No API keys — Deribit `/public/` endpoint is keyless.
- Determinism: library code never reads the clock; `now_ts` is injected. Time-to-expiry `T` is computed from the parsed expiry + `now_ts` in compute (the ADAPTER is clock-free — it returns raw parsed rows without `T`).
- Honest gaps: options is NON-CRITICAL — the fetch is `safe()`-guarded; a Deribit failure records a `_gaps` entry and omits ONLY the `options` block. Every value in `build_options` is None-safe (empty/short chain → None, never crash).
- Clean expiry-agnostic field names (`max_pain`, `oi_front_btc`, …), NOT the legacy date-stamped names.
- No network in the default suite (mock the `http` boundary with a recorded Deribit fixture). TDD, frequent commits.
- Ported-math constants (from `BTCEdge/scripts/options_gex.py`): `T = (parse_expiry(exp) - now).total_seconds() / (365.25 * 86400)`; breakeven uses `atm_iv(front) * sqrt(1/365)` (note: 365.25 for `T`, 365 for breakeven — faithful to the source, not a typo).
- The adapter unwraps the Deribit `{"result": [...]}` envelope (`getter(url)["result"]`); the recorded fixture therefore KEEPS the `{"result": [...]}` envelope.

---

### Task 1: Record + trim the Deribit fixture (NETWORK)

**Files:**
- Modify: `scripts/record_fixtures.py`
- Create: `tests/data/test_record_fixtures.py`
- Create (live capture, committed): `tests/data/fixtures/deribit_options.json`

**Interfaces:**
- Consumes: nothing (dev-only capture script).
- Produces: `deribit_options.json` fixture with a `{"result": [...]}` envelope where the list is TRIMMED to instruments whose expiry is the front / nearest-7d / nearest-30d AND whose strike is within ±20% of `underlying_price`. Also produces two module-level helpers reused by the test: `record_fixtures.parse_expiry(code) -> datetime` and `record_fixtures._trim_deribit(payload: dict, now: datetime) -> dict`.

- [ ] **Step 1: Write the failing test for the trim helper**

Create `tests/data/test_record_fixtures.py`:

```python
from __future__ import annotations
import importlib.util
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent.parent


def _load_record_fixtures():
    path = REPO / "scripts" / "record_fixtures.py"
    spec = importlib.util.spec_from_file_location("record_fixtures", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)      # importing does no network (main() is __main__-guarded)
    return mod


def _row(name, strike, underlying):
    return {"instrument_name": name, "underlying_price": underlying,
            "mark_iv": 55.0, "open_interest": 10.0}


def test_trim_keeps_front_7d_30d_and_strikes_within_20pct():
    rf = _load_record_fixtures()
    now = datetime(2026, 7, 15, 8, tzinfo=timezone.utc)
    spot = 100000.0
    payload = {"result": [
        _row("BTC-17JUL26-100000-C", 100000, spot),   # front (2d), in-band
        _row("BTC-17JUL26-130000-C", 130000, spot),   # front but +30% -> dropped
        _row("BTC-22JUL26-100000-P", 100000, spot),   # 7d, in-band
        _row("BTC-14AUG26-95000-C", 95000, spot),     # 30d, in-band
        _row("BTC-26DEC26-100000-C", 100000, spot),   # far expiry -> dropped
        {"instrument_name": "BTC-PERPETUAL", "underlying_price": spot,
         "mark_iv": None, "open_interest": 1.0},      # non-option -> dropped
    ]}
    out = rf._trim_deribit(payload, now)
    names = {o["instrument_name"] for o in out["result"]}
    assert names == {
        "BTC-17JUL26-100000-C",
        "BTC-22JUL26-100000-P",
        "BTC-14AUG26-95000-C",
    }
```

- [ ] **Step 2: Run test to verify it fails**

Run: `PYTHONPATH=src python3 -m pytest tests/data/test_record_fixtures.py -v`
Expected: FAIL — `AttributeError: module 'record_fixtures' has no attribute '_trim_deribit'`.

- [ ] **Step 3: Add the trim helper + Deribit capture to `scripts/record_fixtures.py`**

Add the imports/constants near the top (after the existing imports):

```python
import re
from datetime import datetime, timezone

MONTHS = {m: i + 1 for i, m in enumerate(
    ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"])}
DERIBIT = "https://www.deribit.com/api/v2/public/get_book_summary_by_currency"
_OPT_RE = re.compile(r"BTC-(\d+[A-Z]{3}\d+)-(\d+)-([CP])$")


def parse_expiry(s):
    d, mon, y = int(s[:-5]), s[-5:-2], 2000 + int(s[-2:])
    return datetime(y, MONTHS[mon], d, 8, tzinfo=timezone.utc)


def _trim_deribit(payload, now):
    rows = payload["result"]
    parsed, spot = [], None
    for o in rows:
        m = _OPT_RE.match(o.get("instrument_name", ""))
        if not m or not o.get("mark_iv"):
            continue
        spot = o.get("underlying_price") or spot
        parsed.append((m.group(1), int(m.group(2)), o))
    exps = sorted({e for e, _, _ in parsed}, key=parse_expiry)
    front = exps[0]
    e7 = min(exps, key=lambda e: abs((parse_expiry(e) - now).days - 7))
    e30 = min(exps, key=lambda e: abs((parse_expiry(e) - now).days - 30))
    keep = {front, e7, e30}
    kept = [o for e, k, o in parsed
            if e in keep and spot and abs(k / spot - 1) <= 0.20]
    return {"result": kept}
```

Then add the live capture inside `main()` (after the `hyperliquid_ctx.json` write):

```python
    deribit_full = _get(f"{DERIBIT}?currency=BTC&kind=option")
    trimmed = _trim_deribit(deribit_full, datetime.now(timezone.utc))
    _write("deribit_options.json", trimmed)
    print(f"  deribit: kept {len(trimmed['result'])} instruments "
          f"(underlying ~ {next((o.get('underlying_price') for o in trimmed['result']), None)})")
```

- [ ] **Step 4: Run the trim test to verify it passes**

Run: `PYTHONPATH=src python3 -m pytest tests/data/test_record_fixtures.py -v`
Expected: PASS.

- [ ] **Step 5: Capture the real fixture live (NETWORK)**

Run: `python3 scripts/record_fixtures.py`
Expected: prints `wrote deribit_options.json (len=1)` and a `deribit: kept N instruments (underlying ~ ...)` line with a realistic BTC underlying price (e.g. ~100000–130000). If Deribit is unreachable, STOP and report BLOCKED with the HTTP status; do not fabricate a fixture.

- [ ] **Step 6: Verify the captured fixture offline**

Run: `PYTHONPATH=src python3 -c "import json,pathlib; d=json.loads(pathlib.Path('tests/data/fixtures/deribit_options.json').read_text()); r=d['result']; print('rows',len(r)); print('sample',[o['instrument_name'] for o in r[:3]]); print('underlying', next((o.get('underlying_price') for o in r), None)); exps=sorted({o['instrument_name'].split('-')[1] for o in r}); print('expiries',exps)"`
Expected: a small row count (tens, not thousands), 2–3 distinct expiries, sample `BTC-<expiry>-<strike>-<C|P>` names, a sane underlying. Note the real `underlying_price` and a couple sample `instrument_name`s for the Task 5 reality check.

- [ ] **Step 7: Commit**

```bash
git add scripts/record_fixtures.py tests/data/test_record_fixtures.py tests/data/fixtures/deribit_options.json
git commit -m "feat(data): record trimmed Deribit option-chain fixture + trim helper"
```

---

### Task 2: Deribit adapter

**Files:**
- Create: `src/openinterests/data/adapters/deribit.py`
- Create: `tests/data/test_deribit.py`

**Interfaces:**
- Consumes: `openinterests.data.http.get_json` (injectable `getter`); the `deribit_options.json` fixture from Task 1.
- Produces: `fetch_option_chain(*, currency="BTC", getter=get_json) -> dict` returning `{"spot": <underlying_price|None>, "options": [{"K": int, "exp": str, "iv": float, "oi": float, "call": bool}, ...]}`. CLOCK-FREE (no `T`, no `now`). Rows whose `instrument_name` doesn't match `BTC-(\d+[A-Z]{3}\d+)-(\d+)-([CP])$` or that lack a truthy `mark_iv` are skipped. `iv = mark_iv / 100`.

- [ ] **Step 1: Write the failing test**

Create `tests/data/test_deribit.py`:

```python
from __future__ import annotations
import json
import re
from pathlib import Path

from openinterests.data.adapters import deribit

FIX = Path(__file__).resolve().parent / "fixtures"
_RE = re.compile(r"BTC-(\d+[A-Z]{3}\d+)-(\d+)-([CP])$")


def _fixture():
    return json.loads((FIX / "deribit_options.json").read_text())


def test_url_and_currency():
    seen = {}

    def g(url, headers=None, timeout=25):
        seen["url"] = url
        return {"result": []}

    out = deribit.fetch_option_chain(getter=g)
    assert "get_book_summary_by_currency" in seen["url"]
    assert "currency=BTC" in seen["url"]
    assert "kind=option" in seen["url"]
    assert out == {"spot": None, "options": []}


def test_parses_recorded_fixture_row():
    raw = _fixture()

    def g(url, headers=None, timeout=25):
        return raw

    out = deribit.fetch_option_chain(getter=g)
    assert out["spot"] and out["spot"] > 0
    assert out["options"], "expected at least one parsed option row"
    # pick the first raw row that IS a parseable option with mark_iv, and match it
    src = next(o for o in raw["result"]
              if _RE.match(o["instrument_name"]) and o.get("mark_iv"))
    m = _RE.match(src["instrument_name"])
    parsed = next(o for o in out["options"]
                 if o["K"] == int(m.group(2)) and o["exp"] == m.group(1)
                 and o["call"] == (m.group(3) == "C"))
    assert parsed["iv"] == src["mark_iv"] / 100
    assert parsed["oi"] == (src.get("open_interest") or 0)
    assert isinstance(parsed["K"], int)


def test_skips_malformed_and_non_option_names():
    raw = {"result": [
        {"instrument_name": "BTC-17JUL26-100000-C", "underlying_price": 100000.0,
         "mark_iv": 55.0, "open_interest": 12.0},
        {"instrument_name": "BTC-PERPETUAL", "underlying_price": 100000.0,
         "mark_iv": 40.0, "open_interest": 9.0},              # not an option name
        {"instrument_name": "BTC-17JUL26-100000-C", "underlying_price": 100000.0,
         "mark_iv": None, "open_interest": 3.0},              # falsy mark_iv -> skip
        {"instrument_name": "ETH-17JUL26-3000-C", "underlying_price": 100000.0,
         "mark_iv": 60.0, "open_interest": 5.0},              # non-BTC -> skip
    ]}

    def g(url, headers=None, timeout=25):
        return raw

    out = deribit.fetch_option_chain(getter=g)
    assert out["options"] == [
        {"K": 100000, "exp": "17JUL26", "iv": 0.55, "oi": 12.0, "call": True},
    ]
    assert out["spot"] == 100000.0
```

- [ ] **Step 2: Run test to verify it fails**

Run: `PYTHONPATH=src python3 -m pytest tests/data/test_deribit.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'openinterests.data.adapters.deribit'`.

- [ ] **Step 3: Write the adapter**

Create `src/openinterests/data/adapters/deribit.py`:

```python
from __future__ import annotations

import re

from openinterests.data.http import get_json

DERIBIT = "https://www.deribit.com/api/v2/public/get_book_summary_by_currency"
_OPT_RE = re.compile(r"BTC-(\d+[A-Z]{3}\d+)-(\d+)-([CP])$")


def fetch_option_chain(*, currency="BTC", getter=get_json) -> dict:
    url = f"{DERIBIT}?currency={currency}&kind=option"
    data = getter(url)["result"]
    spot = None
    options = []
    for o in data:
        m = _OPT_RE.match(o.get("instrument_name", ""))
        if not m or not o.get("mark_iv"):
            continue
        spot = o.get("underlying_price") or spot
        options.append({
            "K": int(m.group(2)),
            "exp": m.group(1),
            "iv": o["mark_iv"] / 100,
            "oi": o.get("open_interest") or 0,
            "call": m.group(3) == "C",
        })
    return {"spot": spot, "options": options}
```

- [ ] **Step 4: Run test to verify it passes**

Run: `PYTHONPATH=src python3 -m pytest tests/data/test_deribit.py -v`
Expected: PASS (3 tests).

- [ ] **Step 5: Commit**

```bash
git add src/openinterests/data/adapters/deribit.py tests/data/test_deribit.py
git commit -m "feat(data): Deribit option-chain adapter (clock-free normalized rows)"
```

---

### Task 3: Options compute (ported Black-Scholes)

**Files:**
- Create: `src/openinterests/data/compute/options.py`
- Create: `tests/data/test_options.py`

**Interfaces:**
- Consumes: the adapter payload shape `{"spot": float, "options": [{"K","exp","iv","oi","call"}, ...]}`.
- Produces:
  - `parse_expiry(s: str) -> datetime`
  - `bs_gamma(S, K, T, iv) -> float`
  - `bs_delta(S, K, T, iv, is_call) -> float`
  - `build_options(chain: dict, spot: float, now_ts: int) -> dict` emitting EXACTLY these 10 keys: `max_pain`, `flip_usd`, `flip_display`, `gex_musd_1pct`, `oi_front_btc`, `iv_front_pct`, `iv_30d_pct`, `breakeven_1d_pct`, `skew_7d_pts`, `skew_30d_pts`. Empty/all-past chain → every field `None`.

- [ ] **Step 1: Write the failing tests**

Create `tests/data/test_options.py`:

```python
from __future__ import annotations
import math
from datetime import datetime, timezone

from openinterests.data.compute import options as O

# now = 2026-07-15 08:00 UTC; front expiry 17JUL26 is 2 days out.
NOW = int(datetime(2026, 7, 15, 8, tzinfo=timezone.utc).timestamp())
SPOT = 100000.0


def _opt(K, exp, iv, oi, call):
    return {"K": K, "exp": exp, "iv": iv, "oi": oi, "call": call}


def _chain(options):
    return {"spot": SPOT, "options": options}


# --- max pain: symmetric OI mirror -> min-payout strike is the center (100000) ---
def test_max_pain_is_min_payout_front_strike():
    opts = [
        _opt(97000, "17JUL26", 0.55, 2, True),
        _opt(100000, "17JUL26", 0.55, 5, True),
        _opt(103000, "17JUL26", 0.55, 8, True),
        _opt(97000, "17JUL26", 0.55, 8, False),
        _opt(100000, "17JUL26", 0.55, 5, False),
        _opt(103000, "17JUL26", 0.55, 2, False),
    ]
    out = O.build_options(_chain(opts), SPOT, NOW)
    assert out["max_pain"] == 100000
    assert out["oi_front_btc"] == 30      # 2+5+8+8+5+2


# --- GEX sign + gamma flip: call OI low, put OI high -> positive at spot, flips up ---
def test_gex_sign_and_flip_sign_change():
    opts = [
        _opt(90000, "14AUG26", 0.5, 150, True),    # calls concentrated below spot
        _opt(110000, "14AUG26", 0.5, 100, False),  # puts concentrated above spot
    ]
    out = O.build_options(_chain(opts), SPOT, NOW)
    assert out["gex_musd_1pct"] > 0                # calls dominate gamma at spot
    assert out["flip_usd"] is not None             # net GEX changes sign in +-15%
    assert 85000 <= out["flip_usd"] <= 115000
    assert out["flip_display"] == round(out["flip_usd"] / 100) * 100


# --- no sign change -> flip None but block still computed ---
def test_flip_none_when_no_sign_change():
    opts = [
        _opt(100000, "17JUL26", 0.5, 200, True),   # all-call gamma -> GEX positive everywhere
    ]
    out = O.build_options(_chain(opts), SPOT, NOW)
    assert out["flip_usd"] is None
    assert out["flip_display"] is None
    assert out["gex_musd_1pct"] > 0


# --- 25-delta skew: selected pair is call@103000 (~+0.25) / put@97000 (~-0.25) ---
def test_skew_25delta_pair():
    opts = [
        _opt(97000, "17JUL26", 0.62, 1, True),
        _opt(100000, "17JUL26", 0.58, 1, True),
        _opt(103000, "17JUL26", 0.55, 1, True),
        _opt(97000, "17JUL26", 0.66, 1, False),
        _opt(100000, "17JUL26", 0.61, 1, False),
        _opt(103000, "17JUL26", 0.57, 1, False),
    ]
    out = O.build_options(_chain(opts), SPOT, NOW)
    # T for the 2-day front expiry
    T = (O.parse_expiry("17JUL26")
         - datetime.fromtimestamp(NOW, tz=timezone.utc)).total_seconds() / (365.25 * 86400)
    call = min((o for o in opts if o["call"]),
               key=lambda o: abs(O.bs_delta(SPOT, o["K"], T, o["iv"], True) - 0.25))
    put = min((o for o in opts if not o["call"]),
              key=lambda o: abs(O.bs_delta(SPOT, o["K"], T, o["iv"], False) + 0.25))
    assert call["K"] == 103000 and put["K"] == 97000     # pins the hand-designed pair
    assert out["skew_7d_pts"] == round(100 * (put["iv"] - call["iv"]), 1)
    assert out["skew_7d_pts"] == 11.0                    # 100*(0.66-0.55)


# --- ATM IV term + breakeven ---
def test_atm_iv_and_breakeven():
    opts = [
        _opt(100000, "17JUL26", 0.50, 1, True),
        _opt(100000, "17JUL26", 0.60, 1, False),   # front ATM mean iv = 0.55 -> 55.0%
        _opt(100000, "14AUG26", 0.45, 1, True),    # 30d ATM iv = 45.0%
    ]
    out = O.build_options(_chain(opts), SPOT, NOW)
    assert out["iv_front_pct"] == 55.0
    assert out["iv_30d_pct"] == 45.0
    assert out["breakeven_1d_pct"] == round(55.0 * math.sqrt(1 / 365), 2)   # 2.88


# --- None-safety ---
def test_empty_chain_all_none():
    out = O.build_options(_chain([]), SPOT, NOW)
    assert set(out) == {
        "max_pain", "flip_usd", "flip_display", "gex_musd_1pct", "oi_front_btc",
        "iv_front_pct", "iv_30d_pct", "breakeven_1d_pct", "skew_7d_pts", "skew_30d_pts",
    }
    assert all(v is None for v in out.values())


def test_all_expired_chain_all_none():
    # now (2026-07-15) is AFTER this expiry -> T<=0 -> opts empty -> all None
    opts = [_opt(100000, "10JUL26", 0.5, 5, True)]
    out = O.build_options(_chain(opts), SPOT, NOW)
    assert all(v is None for v in out.values())
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `PYTHONPATH=src python3 -m pytest tests/data/test_options.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'openinterests.data.compute.options'`.

- [ ] **Step 3: Write the compute module**

Create `src/openinterests/data/compute/options.py`:

```python
from __future__ import annotations

import math
from datetime import datetime, timezone

MONTHS = {m: i + 1 for i, m in enumerate(
    ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"])}

_FIELDS = (
    "max_pain", "flip_usd", "flip_display", "gex_musd_1pct", "oi_front_btc",
    "iv_front_pct", "iv_30d_pct", "breakeven_1d_pct", "skew_7d_pts", "skew_30d_pts",
)


def parse_expiry(s):
    d, mon, y = int(s[:-5]), s[-5:-2], 2000 + int(s[-2:])
    return datetime(y, MONTHS[mon], d, 8, tzinfo=timezone.utc)


def bs_gamma(S, K, T, iv):
    if T <= 0 or iv <= 0:
        return 0.0
    d1 = (math.log(S / K) + 0.5 * iv * iv * T) / (iv * math.sqrt(T))
    return math.exp(-0.5 * d1 * d1) / math.sqrt(2 * math.pi) / (S * iv * math.sqrt(T))


def bs_delta(S, K, T, iv, is_call):
    if T <= 0 or iv <= 0:
        return 0.0
    d1 = (math.log(S / K) + 0.5 * iv * iv * T) / (iv * math.sqrt(T))
    n = 0.5 * (1 + math.erf(d1 / math.sqrt(2)))
    return n if is_call else n - 1


def _r1(x):
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return None
    return round(x, 1)


def _r2(x):
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return None
    return round(x, 2)


def build_options(chain: dict, spot: float, now_ts: int) -> dict:
    now = datetime.fromtimestamp(now_ts, tz=timezone.utc)

    opts = []
    for o in chain.get("options") or []:
        T = (parse_expiry(o["exp"]) - now).total_seconds() / (365.25 * 86400)
        if T <= 0:
            continue
        opts.append({"K": o["K"], "T": T, "iv": o["iv"],
                     "oi": o["oi"] or 0, "call": o["call"], "exp": o["exp"]})

    if not opts:
        return {f: None for f in _FIELDS}

    def net_gex(S):
        tot = 0.0
        for o in opts:
            g = bs_gamma(S, o["K"], o["T"], o["iv"]) * o["oi"] * S * S * 0.01
            tot += g if o["call"] else -g
        return tot

    # gamma flip: scan +-15% around spot in 0.5% steps, interpolate the sign change
    flip, prev_s, prev_v = None, None, None
    for i in range(-30, 31):
        s = spot * (1 + i / 200)
        v = net_gex(s)
        if prev_v is not None and (v > 0) != (prev_v > 0):
            flip = prev_s + (s - prev_s) * abs(prev_v) / (abs(prev_v) + abs(v))
            break
        prev_s, prev_v = s, v

    expiries = sorted({o["exp"] for o in opts}, key=parse_expiry)
    front = expiries[0]

    # max pain + front OI on the nearest expiry
    nxt = [o for o in opts if o["exp"] == front]
    strikes = sorted({o["K"] for o in nxt})

    def payout(S):
        return (sum(o["oi"] * max(S - o["K"], 0) for o in nxt if o["call"])
                + sum(o["oi"] * max(o["K"] - S, 0) for o in nxt if not o["call"]))

    max_pain = min(strikes, key=payout) if strikes else None
    oi_front = sum(o["oi"] for o in nxt)

    def skew25(exp):
        sub = [o for o in opts if o["exp"] == exp and o["oi"] > 0]
        try:
            c = min((o for o in sub if o["call"]),
                    key=lambda o: abs(bs_delta(spot, o["K"], o["T"], o["iv"], True) - 0.25))
            p = min((o for o in sub if not o["call"]),
                    key=lambda o: abs(bs_delta(spot, o["K"], o["T"], o["iv"], False) + 0.25))
            return 100 * (p["iv"] - c["iv"])
        except ValueError:
            return float("nan")

    def atm_iv(exp):
        sub = [o for o in opts if o["exp"] == exp]
        if not sub:
            return float("nan")
        k = min({o["K"] for o in sub}, key=lambda k: abs(k - spot))
        ivs = [o["iv"] for o in sub if o["K"] == k]
        return 100 * sum(ivs) / len(ivs)

    def nearest_expiry(days):
        return min(expiries, key=lambda e: abs((parse_expiry(e) - now).days - days))

    e7, e30 = nearest_expiry(7), nearest_expiry(30)

    iv_front = atm_iv(front)
    breakeven = iv_front * math.sqrt(1 / 365) if not math.isnan(iv_front) else float("nan")

    return {
        "max_pain": int(max_pain) if max_pain is not None else None,
        "flip_usd": round(flip) if flip is not None else None,
        "flip_display": round(flip / 100) * 100 if flip is not None else None,
        "gex_musd_1pct": round(net_gex(spot) / 1e6, 1),
        "oi_front_btc": round(oi_front),
        "iv_front_pct": _r1(iv_front),
        "iv_30d_pct": _r1(atm_iv(e30)),
        "breakeven_1d_pct": _r2(breakeven),
        "skew_7d_pts": _r1(skew25(e7)),
        "skew_30d_pts": _r1(skew25(e30)),
    }
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `PYTHONPATH=src python3 -m pytest tests/data/test_options.py -v`
Expected: PASS (7 tests). If `test_skew_25delta_pair` fails on the pair-pin assertion, the hand-computed 25Δ strikes were mis-identified — recompute `bs_delta` for the front strikes at `SPOT` and adjust the pinned strikes, NOT the math.

- [ ] **Step 5: Commit**

```bash
git add src/openinterests/data/compute/options.py tests/data/test_options.py
git commit -m "feat(data): options compute (ported stdlib Black-Scholes GEX/flip/skew/max-pain)"
```

---

### Task 4: Assembler wiring

**Files:**
- Modify: `src/openinterests/data/assemble.py`
- Modify: `tests/data/test_assemble.py`

**Interfaces:**
- Consumes: `deribit.fetch_option_chain(getter=...)` (Task 2) and `build_options(chain, spot, now_ts)` (Task 3).
- Produces: a `state["options"]` block when `chain and chain.get("options") and spot is not None`; otherwise a `_gaps` entry `"options: ..."` and no `options` key. All other blocks unaffected by a Deribit failure.

- [ ] **Step 1: Write the failing assembler tests**

Add to `tests/data/test_assemble.py`. First extend the module-level `_getter` (add the Deribit branch BEFORE its final `raise AssertionError(url)`):

```python
    if "get_book_summary_by_currency" in url:
        return _load("deribit_options.json")
```

Then append these tests:

```python
def test_options_block_present_with_deribit_fixture():
    state = assemble_state(now_ts=NOW, getter=_getter, poster=_poster)
    assert "options" in state, state.get("_gaps")
    o = state["options"]
    assert "max_pain" in o and "flip_display" in o
    assert set(o) == {
        "max_pain", "flip_usd", "flip_display", "gex_musd_1pct", "oi_front_btc",
        "iv_front_pct", "iv_30d_pct", "breakeven_1d_pct", "skew_7d_pts", "skew_30d_pts",
    }


def test_deribit_failure_drops_only_options():
    def bad(url, headers=None, timeout=25):
        if "get_book_summary_by_currency" in url:
            raise HttpError("deribit down")
        return _getter(url, headers, timeout)

    state = assemble_state(now_ts=NOW, getter=bad, poster=_poster)
    assert "options" not in state
    assert "structure" in state and "perps" in state and "spot" in state
    assert any("options" in g for g in state["_gaps"])
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `PYTHONPATH=src python3 -m pytest tests/data/test_assemble.py -v`
Expected: FAIL — `test_options_block_present_with_deribit_fixture` fails with `KeyError`/assert on missing `options`; `test_deribit_failure_drops_only_options` may pass vacuously but the happy-path test fails until wiring lands.

- [ ] **Step 3: Wire the assembler**

In `src/openinterests/data/assemble.py`, extend the adapters import:

```python
from openinterests.data.adapters import binance, coinbase, hyperliquid, deribit
```

Add the compute import (after the flow import):

```python
from openinterests.data.compute.options import build_options
```

Add the gap-guarded fetch alongside the other `safe(...)` calls (after the `hl = safe("hyperliquid", ...)` line):

```python
    chain = safe("options", lambda: deribit.fetch_option_chain(getter=getter))
```

Add the gated block just before the `if gaps:` tail:

```python
    if chain and chain.get("options") and spot is not None:
        state["options"] = build_options(chain, spot, now_ts)
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `PYTHONPATH=src python3 -m pytest tests/data/test_assemble.py -v`
Expected: PASS (all assemble tests, including the two new ones).

- [ ] **Step 5: Commit**

```bash
git add src/openinterests/data/assemble.py tests/data/test_assemble.py
git commit -m "feat(data): wire Deribit options block into assemble_state (safe-guarded)"
```

---

### Task 5: Conformance + live smoke + real fetch

**Files:**
- Modify: `tests/data/test_conformance.py`
- Modify: `tests/data/test_fetch_live.py`

**Interfaces:**
- Consumes: the assembled `state["options"]` (Task 4), the exemplar pointer `options.max_pain_jul17` (normalized to `options.max_pain` by `_norm`) and `options.flip_display`.
- Produces: `"options"` in `SPINE_BLOCKS`; both options pointers resolve against the Deribit-fed assembled state with `missing` still empty. A live smoke assertion on plausibility.

- [ ] **Step 1: Write the failing conformance test change**

In `tests/data/test_conformance.py`, extend the module-level `_getter` (add BEFORE its final `raise AssertionError(url)`):

```python
    if "get_book_summary_by_currency" in url:
        return _load("deribit_options.json")
```

Add `"options"` to `SPINE_BLOCKS`:

```python
SPINE_BLOCKS = {"structure", "perps", "spot", "levels", "derived", "options"}
```

The existing `test_assembled_state_resolves_spine_pointers` now includes `options.max_pain_jul17` (→`_norm`→`options.max_pain`) and `options.flip_display` in `spine_ptrs`; both must resolve. (`resolve_pointer` returns a present-but-`None` value without raising, so `flip_display` resolves even if the gamma flip is `None` for this fixture/`now_ts`.) Add an explicit guard test:

```python
def test_options_pointers_resolve():
    state = assemble_state(now_ts=1721043200, getter=_getter, poster=_poster)
    assert "options" in state, state.get("_gaps")
    resolve_pointer(state, _norm("options.max_pain_jul17"))   # -> options.max_pain
    resolve_pointer(state, "options.flip_display")
```

- [ ] **Step 2: Run conformance to verify the guard fails first**

Run: `PYTHONPATH=src python3 -m pytest tests/data/test_conformance.py -v`
Expected: FAIL before the assembler wiring is present (Task 4 already landed it, so if Task 4 is merged this should PASS; run it to confirm `test_options_pointers_resolve` and `test_assembled_state_resolves_spine_pointers` both PASS with `missing == []`). If `missing` is non-empty because the data layer lacks `max_pain`/`flip_display`, fix the data layer — do NOT weaken `_norm` or the exemplar.

- [ ] **Step 3: Extend the live smoke test**

Replace the body of `test_live_fetch_produces_microstructure` in `tests/data/test_fetch_live.py` with:

```python
def test_live_fetch_produces_microstructure():
    from openinterests.data.assemble import assemble_state
    state = assemble_state(now_ts=int(time.time()))
    assert "structure" in state, state.get("_gaps")
    spot = state["structure"]["spot_usd"]
    assert spot and spot > 0
    assert "perps" in state and state["perps"]["funding_8h_pct"] is not None
    # Hyperliquid is non-critical: either the cross-venue total is present, or a gap explains it
    assert ("oi_btc_total" in state["perps"]) or any("hyperliquid" in g for g in state.get("_gaps", []))
    assert "levels" in state and state["levels"]["bull_trigger_usd"]
    # Deribit options is non-critical: sane block, or a gap explains its absence
    if "options" in state:
        o = state["options"]
        assert o["max_pain"] is not None
        assert 0.75 * spot <= o["max_pain"] <= 1.25 * spot     # max_pain near spot
        assert o["iv_front_pct"] is not None
        assert 10 <= o["iv_front_pct"] <= 200                  # plausible IV %
    else:
        assert any("options" in g for g in state.get("_gaps", []))
```

- [ ] **Step 4: Run the offline suite (options-related + full data suite)**

Run: `PYTHONPATH=src python3 -m pytest tests/data -v`
Expected: PASS (live test is skipped without `OI_LIVE`). No network.

- [ ] **Step 5: Live smoke (NETWORK, opt-in)**

Run: `OI_LIVE=1 PYTHONPATH=src python3 -m pytest tests/data/test_fetch_live.py -v`
Expected: PASS. If Deribit is unreachable, the `else` branch asserts the gap — still PASS.

- [ ] **Step 6: Real fetch eyeball (NETWORK)**

Run: `PYTHONPATH=src python3 -m openinterests fetch --asset BTC --out /tmp/BTC-state.json`
Then inspect the block:
`PYTHONPATH=src python3 -c "import json; print(json.dumps(json.load(open('/tmp/BTC-state.json')).get('options'), indent=2))"`
Expected plausibility (the correctness gate — **expiry selection is the main risk**):
- `max_pain` near spot (front/nearest expiry, NOT a far one)
- `flip_usd` within ±15% of spot (or `None` if no sign change in the window)
- `iv_front_pct` / `iv_30d_pct` ~ 20–80%
- `skew_7d_pts` / `skew_30d_pts` a small ± points figure
- `oi_front_btc` a positive integer

If any value is implausible (e.g. `max_pain` far from spot, suggesting a far expiry was chosen), STOP and report rather than adjust thresholds to pass. Report the real values.

- [ ] **Step 7: Commit**

```bash
git add tests/data/test_conformance.py tests/data/test_fetch_live.py
git commit -m "test(data): conformance + live smoke for the Deribit options block"
```

---

## Self-Review

### Spec coverage (design § → task)

| Design § | Requirement | Task |
|---|---|---|
| §2 | Keyless Deribit `get_book_summary_by_currency?currency=BTC&kind=option`; parse `instrument_name`/`mark_iv`/`underlying_price`/`open_interest` | Task 2 |
| §3.1 | Adapter `fetch_option_chain(*, currency="BTC", getter=get_json)` → `{spot, options[{K,exp,iv,oi,call}]}`; clock-free (no `T`) | Task 2 |
| §3.2 | `build_options(chain, spot, now_ts)`; BS via `math.erf`; GEX all-expiries; gamma flip ±15%/0.5%; max_pain front; front OI; 25Δ skew 7d/30d; ATM IV term; breakeven; None-safe | Task 3 |
| §3.3 | Assembler `chain = safe("options", ...)` + gated block; reuses assembler `spot`; non-critical gap | Task 4 |
| §4 | Clean expiry-agnostic names (`max_pain`, `oi_front_btc`, …); `_norm` maps exemplar's legacy pointer | Task 3 (names) + Task 5 (`_norm` resolution) |
| §5 | `"options"` in `SPINE_BLOCKS`; both options pointers resolve; recorded fixture feeds offline tests | Task 1 (fixture) + Task 5 (conformance) |
| §6 | Adapter test / compute hand-built test / assemble present+gap / conformance / live smoke | Tasks 2, 3, 4, 5 |
| §6 | `skew_d16h_pts` dropped (stateless) | Not emitted — absent from `_FIELDS` (by omission, per design §1) |

All spine requirements map to a task. `skew_d16h_pts` is intentionally absent (design §1/§7: needs historical state; no read uses it).

### Type consistency

- Adapter output `{"spot": float|None, "options": [{"K": int, "exp": str, "iv": float, "oi": float, "call": bool}]}` (Task 2) ↔ `build_options` reads `chain.get("options")` and each row's `["exp"]`, `["K"]`, `["iv"]`, `["oi"]`, `["call"]` (Task 3). Match.
- The 10 emitted field names (`_FIELDS` in Task 3) are asserted identically in `test_options.py` (Task 3), `test_assemble.py` (Task 4 `set(o) == {...}`), and are the design §1 field list. Match.
- `now_ts` threading: `assemble_state(now_ts=...)` → `build_options(chain, spot, now_ts)` → `now = datetime.fromtimestamp(now_ts, tz=timezone.utc)` → `T` and `nearest_expiry` use `now`. No clock read in library code. Match.
- `T` divisor `365.25*86400` (Task 3) matches the trim helper's expiry logic day-basis (Task 1 uses `.days`, consistent with `nearest_expiry`). Breakeven uses `sqrt(1/365)` per the source. Both pinned in Global Constraints.
- `parse_expiry` is defined identically (verbatim) in both `scripts/record_fixtures.py` (Task 1) and `compute/options.py` (Task 3); acceptable duplication (one is a dev script, one is library) — not shared to keep the dev script importable without the package.

### Placeholder scan

No `TBD`/`TODO`/`implement later`/"add error handling"/"similar to Task N" placeholders. Every code step contains complete, runnable code. Every run step names an exact command and expected result.

---

## Execution Handoff

**Plan complete and saved to `docs/superpowers/plans/2026-07-21-deribit-options.md`. Two execution options:**

**1. Subagent-Driven (recommended)** — a fresh subagent per task, review between tasks, fast iteration. Note: Tasks 1, 5 need network (Deribit reachability); run those where the live endpoint is reachable.

**2. Inline Execution** — execute tasks in this session using executing-plans, batch execution with checkpoints.

**Which approach?**
