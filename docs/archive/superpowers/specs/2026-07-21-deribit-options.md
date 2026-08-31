# OpenInterests — Deribit Options Block — Design

**Date:** 2026-07-21
**Status:** Approved design — ready for implementation planning
**Builds on:** the free-source data layer ([design](2026-07-21-free-sources-data-adapter.md), PR #3) — this is the "Deribit options" follow-up that design explicitly deferred as "the next plan". **Base branch: `free-sources`** (stacked; merges after PR #3).
**Ports math from:** `BTCEdge/scripts/options_gex.py` (stdlib-only Black-Scholes — verified no scipy/numpy).

---

## 1. Purpose & scope

Add an **`options`** block to the assembled `state.json`, sourced from Deribit. This is the last deferred spine gap: the gold read narrates `options.max_pain` and `options.flip_display` (the gamma flip). The block is computed from a **single keyless public Deribit fetch**.

**Scope (Vincent's decision: FULL block).** Compute the full options read-out from the one chain fetch (all cheap once the chain is in hand):
`max_pain`, `flip_usd`, `flip_display`, `gex_musd_1pct`, `oi_front_btc`, `iv_front_pct`, `iv_30d_pct`, `breakeven_1d_pct`, `skew_7d_pts`, `skew_30d_pts`. Same "compute-now, narrate-later" pattern as the Hyperliquid cross-venue fields.

**Dropped:** `skew_d16h_pts` — the Δ-vs-16h-ago field needs a prior-state archive; our data layer is stateless (single snapshot) and no read uses it.

**Out of scope:** Yahoo macro, DefiLlama stablecoins (later plans); any options narration change in the copywriter (a possible fast-follow, like the Hyperliquid one — but the read already narrates max_pain + flip, so nothing is required here).

---

## 2. Source — Deribit (public, keyless)

One GET, no auth:
```
https://www.deribit.com/api/v2/public/get_book_summary_by_currency?currency=BTC&kind=option
```
Returns `result`: a list of per-instrument summaries. Fields used (matching the BTCEdge port): `instrument_name` (parsed for expiry/strike/type via `BTC-(\d+[A-Z]{3}\d+)-(\d+)-([CP])`), `mark_iv` (implied vol %), `underlying_price` (spot), `open_interest`. Greeks are **computed locally** (stdlib Black-Scholes), not pulled from Deribit's `greeks` object.

---

## 3. Architecture (drops into the existing seam — no infra change)

```
deribit.fetch_option_chain ──► compute.build_options ──► assemble_state (safe() gap-guarded) ──► state["options"]
```

### 3.1 Adapter — `src/openinterests/data/adapters/deribit.py`
`fetch_option_chain(*, currency="BTC", getter=get_json) -> dict` — mirrors the binance/coinbase/hyperliquid adapter shape (module URL const, injectable `getter`). Fetches the chain, parses each instrument, returns a normalized payload:
```
{ "spot": <underlying_price>, "options": [ {"K": strike, "exp": "<expiry-code>", "iv": mark_iv/100, "oi": open_interest, "call": bool}, … ] }
```
(`T` — year-fraction to expiry — is derived in compute from `exp` + `now_ts`, keeping the adapter clock-free.)

### 3.2 Compute — `src/openinterests/data/compute/options.py`
`build_options(chain: dict, spot: float, now_ts: int) -> dict` — pure function, stdlib only, porting the BTCEdge math verbatim in structure:
- **Black-Scholes** via `math.erf` normal CDF: `bs_gamma(S,K,T,iv)`, `bs_delta(S,K,T,iv,is_call)`.
- **GEX** (`gex_musd_1pct`): Σ gamma·oi·S²·0.01, dealer-long-calls/short-puts sign, in $M — aggregated across ALL expiries.
- **Gamma flip** (`flip_usd`, `flip_display`): scan ±15% around spot in 0.5% steps, linear-interpolate the net-GEX sign change; `flip_display` = `flip_usd` rounded to the nearest 100 (matching the fixture: 61420 → 61400).
- **Max pain** (`max_pain`): brute-force min-payout strike over the **front (nearest) expiry** — "the magnet into tomorrow's expiry", as the read narrates.
- **Front OI** (`oi_front_btc`): total open interest on the front expiry.
- **25Δ skew** (`skew_7d_pts`, `skew_30d_pts`): `100·(put_iv − call_iv)` where call ≈ +0.25Δ and put ≈ −0.25Δ, each on the expiry nearest 7d / 30d. Positive = put-rich.
- **ATM IV term** (`iv_front_pct`, `iv_30d_pct`): ATM mark_iv on the front expiry and the ~30d expiry.
- **Straddle breakeven** (`breakeven_1d_pct`): front ATM-IV 1-day move approximation.
- Every value is `None`-safe (empty/short chain → `None`, never a crash), consistent with the honest-gaps contract.

**Time-to-expiry** `T` is computed from the parsed expiry date and injected `now_ts` (year fraction), never a live clock — determinism preserved.

### 3.3 Assembler wiring — `src/openinterests/data/assemble.py`
Add one gap-guarded fetch + gated block, exactly like the other sources:
```python
chain = safe("options", lambda: deribit.fetch_option_chain(getter=getter))
...
if chain and chain.get("options") and spot is not None:
    state["options"] = build_options(chain, spot, now_ts)
```
Options is **non-critical**: a Deribit failure records a `_gaps` entry and omits the block; every other block is unaffected. (Deribit gives its own `underlying_price` spot, but the block reuses the assembler's futures-derived `spot` for consistency with the rest of the state.)

---

## 4. Naming — clean, expiry-agnostic (no legacy date suffixes)

The BTCEdge fixture used date-stamped names (`max_pain_jul17`, `oi_jul17_btc`) — a per-day artifact. The generic layer emits **clean** names: `max_pain`, `oi_front_btc`, etc. The copywriter's exemplar points at `options.max_pain_jul17`; the conformance `_norm` normalizer already strips the `_<month><day>` suffix (`max_pain_jul17` → `max_pain`), so the clean `max_pain` resolves. `flip_display` is already clean in the exemplar. (`oi_jul17_btc` is NOT a read-consumed pointer and its mid-string date wouldn't normalize — hence the deliberate `oi_front_btc` rename, not suffix-reliance.)

---

## 5. Conformance

Add `"options"` to `SPINE_BLOCKS` in `tests/data/test_conformance.py` (currently `{structure, perps, spot, levels, derived}` — options was excluded as "Plan 2"). The exemplar's two options pointers then get checked against the real assembled state: `options.max_pain_jul17` →(`_norm`)→ `options.max_pain` and `options.flip_display` — both must resolve against a Deribit-fed assembled state.

A **recorded Deribit chain fixture** (`tests/data/fixtures/deribit_options.json`, captured by extending `scripts/record_fixtures.py`) feeds the offline adapter/assemble/conformance tests — no network in the default suite.

---

## 6. Testing (same discipline as the free-source layer)

| Test | Approach |
|---|---|
| `deribit` adapter | mock `get_json` with the recorded chain fixture; assert instrument parsing (strike/expiry/call-put), `mark_iv/100`, `oi`, and the `{spot, options[]}` shape |
| `compute/options` | `build_options` over a small **hand-built** chain with known strikes/OI/IV → assert exact `max_pain` (min-payout strike), `flip` sign-change, `gex` sign, 25Δ `skew` = `100·(put_iv−call_iv)`, `None`-safety on an empty chain |
| assemble | options block present with a Deribit fixture; **honest gap** — a Deribit failure omits only `options` and records a gap, other blocks intact |
| conformance | `options.max_pain`(via `_norm`) + `options.flip_display` resolve against the assembled state |
| live smoke | the existing `OI_LIVE` network test now also exercises Deribit (real chain → sane `max_pain` near spot, `flip` within ±15%, `skew` finite) |

**Live reality check (Deribit-specific):** after the build, a real fetch + eyeball — `max_pain` should sit near spot, `flip_usd` within the ±15% scan window, `iv_front_pct`/`iv_30d_pct` in a plausible 20–80% range, `skew` a small ±pts figure. Expiry selection (front for max_pain) is the main correctness risk — verify `max_pain` tracks the nearest expiry, not a far one.

---

## 7. Design decisions log

| Decision | Choice | Rationale |
|---|---|---|
| Scope | **Full options block** | All metrics are cheap from the one chain fetch; matches the fixture schema; room for the copywriter to grow |
| `skew_d16h_pts` | **Dropped** | Needs historical state; layer is stateless; no read uses it |
| Source | **Deribit `get_book_summary_by_currency`, keyless** | The one public endpoint BTCEdge proved; greeks computed locally |
| Black-Scholes | **Ported stdlib (`math.erf` CDF)** | No scipy/numpy; matches the STDLIB-ONLY constraint |
| Expiry selection | **Front for max_pain/oi/iv_front; nearest-7d/30d for skew/iv_30d; all-expiries for GEX/flip** | Faithful port; matches the read's "tomorrow's expiry" max-pain framing |
| Naming | **Clean, expiry-agnostic** | No per-day date stamps in a generic engine; `_norm` maps the exemplar's legacy pointer |
| Determinism | **`T` from parsed expiry + injected `now_ts`** | No live clock in library code |
| Honest gaps | **Options non-critical: failure omits only the block** | Consistent with the free-source contract |
| Base branch | **Stacked on `free-sources`** | Needs the data infra (PR #3); `main` untouched until ready |

---

*End of design — OpenInterests Deribit options block.*
