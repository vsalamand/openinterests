# OpenInterests — Macro + Stablecoins Context Blocks — Design

**Date:** 2026-07-21
**Status:** Approved design — ready for implementation planning
**Builds on:** the free-source data layer (on `main`). This is the last deferred data slice from the sourcing decision: Yahoo macro + DefiLlama stablecoins.
**Ports math from:** `BTCEdge/scripts/macro_and_premium.py` (Pearson correlation) and `BTCEdge/scripts/stablecoins.py`.

---

## 1. Purpose & scope

Add two shared-context blocks to `state.json`, from free keyless sources:
- **`macro`** — BTC's correlation to equities (NQ) and the dollar (DXY), plus the upcoming US high-impact economic calendar (`events`).
- **`stablecoins`** — total stablecoin supply and its 7d/30d change (incoming/outgoing dollar liquidity).

**Read-consumption:** like the greeks were before wiring, the gold read narrates **no** `macro.*`/`stablecoins.*` pointers today — these are context blocks. This feature builds the *data*; a future copywriter fast-follow would narrate them (risk-on/off regime, stablecoin liquidity) and add conformance then. Same "compute-now" choice as Hyperliquid and the greeks.

**Out of scope:** any copywriter/exemplar/lexicon change, conformance coverage for these blocks (arrives with the narration fast-follow), multi-asset.

**Branch:** `context-blocks` off `main`.

---

## 2. Sources (all keyless, stdlib urllib)

| Block input | Source | Endpoint |
|---|---|---|
| NQ / DXY daily closes | Yahoo Finance | `query1.finance.yahoo.com/v8/finance/chart/{NQ=F,DX-Y.NYB}?range=3mo&interval=1d` (UA header) |
| US econ calendar | ForexFactory (FairEconomy feed) | `nfs.faireconomy.media/ff_calendar_thisweek.json` (UA header) |
| stablecoin supply history | DefiLlama | `stablecoins.llama.fi/stablecoincharts/all` |

BTC daily closes for the correlation **reuse the assembler's `c1d`** (the 210-day Binance daily candle set already fetched for structure/EMAs) — Yahoo only supplies the two macro series.

---

## 3. Architecture (drops into the existing seam)

### 3.1 Adapters (`src/openinterests/data/adapters/`)
- **`yahoo.py`** — `fetch_closes(symbol, *, getter=get_json) -> list[float]`: GET the chart endpoint (UA header), return `[close, …]` (drop nulls). Called for `NQ=F` and `DX-Y.NYB`.
- **`forexfactory.py`** — `fetch_calendar(*, getter=get_json) -> list[dict]`: GET the weekly JSON (UA header), return the raw event list `[{title, country, date, impact, forecast, previous}, …]` (adapter stays clock-free; filtering happens in compute).
- **`defillama.py`** — `fetch_stablecoin_history(*, getter=get_json) -> list[dict]`: GET `stablecoincharts/all`, return the raw history rows (each has `totalCirculating.peggedUSD`).

All follow the existing thin-adapter shape (constant URL, injectable `getter`, typed return, no error handling — `HttpError` bubbles to `assemble.py`'s `safe()`).

### 3.2 Compute (`src/openinterests/data/compute/context.py`, stdlib only)
- **`pearson(a, b)`** and **`rets(closes, n)`** — ported verbatim from `macro_and_premium.py` (`cov/(σa·σb)` on simple pct-change returns; `math.sqrt`).
- **`build_macro(btc_closes, nq_closes, dxy_closes, ff_events, now_ts) -> dict`**:
  - `corr_nq` = `round(pearson(rets(btc,30), rets(nq,30)), 2)`; `corr_dxy` likewise vs DXY. (`None` if a series is too short / NaN.)
  - `events` = a formatted string of **upcoming US high-impact** events: filter `ff_events` to `country == "USD"` and `impact in {"High","Medium"}` and event-time `>= now` and within the next ~72h; parse each ISO `date` (carries a tz offset) to UTC using `now = datetime.fromtimestamp(now_ts, tz=utc)` (clock-free); format `"<Mon DD HH:MM UTC> <title> (cons <forecast>, prior <previous>)"`, join with `"; "`. Empty → `None`.
  - Returns `{"corr_nq", "corr_dxy", "events"}` (each independently `None`-safe).
- **`build_stablecoins(history) -> dict`** (port `stablecoins.py`):
  - `cur/d7/d30 = peggedUSD` at `history[-1]/[-8]/[-31]`.
  - `{"total_usd": round(cur), "change_7d_pct": round(100*(cur/d7-1), 2), "change_30d_pct": round(100*(cur/d30-1), 2)}` — guard short history (`None` if `<31` rows).

### 3.3 Assembler wiring (`src/openinterests/data/assemble.py`)
Add gap-guarded fetches + gated blocks (same pattern as `options`):
```python
nq  = safe("macro_nq",  lambda: yahoo.fetch_closes("NQ=F", getter=getter))
dxy = safe("macro_dxy", lambda: yahoo.fetch_closes("DX-Y.NYB", getter=getter))
ff  = safe("macro_events", lambda: forexfactory.fetch_calendar(getter=getter))
stbl = safe("stablecoins", lambda: defillama.fetch_stablecoin_history(getter=getter))
...
if c1d and (nq or dxy):
    btc_closes = [float(c["c"]) for c in c1d]
    state["macro"] = safe("macro_compute", lambda: build_macro(btc_closes, nq or [], dxy or [], ff or [], now_ts))
if stbl:
    state["stablecoins"] = safe("stablecoins_compute", lambda: build_stablecoins(stbl))
```
Both blocks are **non-critical**: any source failure records a `_gaps` entry and omits only that block. Within `macro`, a ForexFactory failure (ff=None) leaves `events=None` while the correlations still compute — a sub-block honest gap. Compute is itself `safe()`-wrapped (as with `options`) so a malformed payload can't crash the assembly.

---

## 4. Determinism, naming, honest gaps

- **Determinism:** the only time input is the injected `now_ts` (for the events filter/format) — no live clock in library code.
- **Naming:** clean, no legacy suffixes. `macro: {corr_nq, corr_dxy, events}`; `stablecoins: {total_usd, change_7d_pct, change_30d_pct}`. (The fixture's `macro.active` flag is dropped — it wasn't computed by any source; a read can infer "macro active" from a non-null correlation.)
- **Honest gaps:** consistent with the contract — `_gaps` records each failed source; absent when empty; no non-HttpError escapes (fetch and compute both `safe()`-wrapped).

---

## 5. Testing

| Test | Approach |
|---|---|
| `yahoo` adapter | mock `get_json` with a recorded chart fixture → `[float]` closes, nulls dropped |
| `forexfactory` adapter | recorded weekly-calendar fixture → raw event list |
| `defillama` adapter | recorded history fixture → raw rows |
| `compute/context` | `build_macro` over hand-built BTC/NQ/DXY series → exact `pearson` value; the events filter/format over a hand-built calendar with a fixed `now_ts` → asserts only upcoming USD High/Medium events, UTC formatting, `None` when none; `build_stablecoins` exact `total_usd`/`change_7d/30d_pct` + short-history `None`-safety |
| assemble | happy path adds `macro` + `stablecoins`; **honest gaps** — a Yahoo failure omits only `macro`; a ForexFactory failure leaves `macro` with correlations but `events=None`; a DefiLlama failure omits only `stablecoins`; all other blocks intact |
| live smoke | the `OI_LIVE` test also exercises Yahoo + ForexFactory + DefiLlama (real corr in [-1,1], stablecoin supply plausibly ~$2xx B, events a string-or-None) |

**Recorded fixtures** (captured once by extending `scripts/record_fixtures.py`) keep the default suite offline. **Live reality check** after the build: real `corr_nq`/`corr_dxy` in [-1,1], `total_usd` plausible (~$2xx billion), `events` a sane upcoming-US-calendar string.

---

## 6. Design decisions log

| Decision | Choice | Rationale |
|---|---|---|
| Scope | **macro (corr + events) + stablecoins** | The two deferred context blocks; both free/keyless/stdlib |
| `events` source | **ForexFactory FairEconomy JSON (keyless)** | Verified live (HTTP 200, title/country/date/impact/forecast/previous) — buildable after all |
| `events` filter | **Upcoming USD High/Medium within ~72h, formatted to UTC** | Matches the desk-relevant catalyst window; clock-free via `now_ts` |
| BTC series for corr | **Reuse the assembler's `c1d`** | Already fetched; avoids a redundant BTC pull |
| Coinbase premium | **NOT ported here** | Already sourced natively (`spot.coinbase_premium_pct`) |
| `macro.active` | **Dropped** | Not computed by any source; inferable from a non-null correlation |
| Read consumption | **Context-only for now; conformance unchanged** | The read narrates neither yet; narration + conformance are a future copywriter fast-follow |
| Honest gaps | **Both blocks non-critical; events a sub-gap of macro** | Consistent with the free-source contract |
| Base | **`main`** | Has the data infra; no stacking |

---

*End of design — macro + stablecoins context blocks.*
