# OpenInterests — Multi-Timeframe Structure — Design

**Date:** 2026-07-22
**Status:** Approved (autonomous build — roadmap item B1). Ports the richer structure BTCEdge computed.

---

## 1. Purpose

The current `structure` block has prior-**day** H/L, one weekly volume profile, and 1D EMAs. BTCEdge's structure carried more reference structure the levels-map leans on: **prior-week and prior-month H/L**, **4h EMAs** (not just 1D), and **session + 30-day-composite volume profiles** (not just weekly). Add them — additive `structure.*` fields, surfaced in the audit table and available to the copywriter's level chains via the pointer index (no copywriter change required; narration is picked up automatically when relevant).

---

## 2. New `structure` fields

- `pwh` / `pwl` — prior-week high / low.
- `pmh` / `pml` — prior-month high / low.
- `ema_4h` — `{20, 50, 200}` on the 4h close series (same `_ema_last` math as `ema_1d`).
- `vp_session` — `{poc, val, vah}` volume profile over the current UTC session (day so far).
- `vp_comp30` — `{poc, val, vah}` composite volume profile over ~30 days.

Existing fields (`spot_usd`, `day_low/high`, `pdh/pdl`, `last_4h_closes`, `vp_week`, `ema_1d`) unchanged.

---

## 3. Data — fetch-window extension (this is not purely compute-only)

`ema_4h.200` needs ≥200 4h candles (~34 days) and `vp_comp30` needs ~30 days of 1h candles — the current windows (c4h 3d, c1h 7d) are too short. Extend in `assemble.py`:
- **`c4h`**: `now_ts - 3*_DAY` → **`now_ts - 47*_DAY`** (~282 4h candles).
- **`c1h`**: `now_ts - 7*_DAY` → **`now_ts - 31*_DAY`** (~744 1h candles).
- **New fetches** (native periods, `binance.fetch_candles` already accepts any interval): `c1w = fetch_candles("1w", now_ts - 3*7*_DAY, now_ts)` and `c1M = fetch_candles("1M", now_ts - 3*31*_DAY, now_ts)`.

Extending c4h/c1h is safe: perps uses only `c4h[-1]`, spot uses the last-24h subset of `c1h`, `vp_week` uses the last 168 of `c1h` — all unaffected by a longer window. Weekly/monthly are two more `safe()`-guarded fetches (honest-gap: if they fail, `pwh/pwl`/`pmh/pml` are omitted, the rest of structure survives).

---

## 4. Compute (`compute/structure.py`)

`build_structure(spot, candles_1d, candles_4h, candles_1h, candles_1w, candles_1M) -> dict` (two new params, defaulted to `None`/`[]` so a missing weekly/monthly fetch degrades gracefully):
- `pwh/pwl` = `candles_1w[-2]` high/low (the completed prior week; `[-1]` is the in-progress week) — `None` if `< 2` weekly candles.
- `pmh/pml` = `candles_1M[-2]` high/low — `None` if `< 2` monthly.
- `ema_4h` = `{n: _ema_last(closes_4h, n)}` for n in (20, 50, 200) — reuse the existing `_ema_last`; `None` per-n when history is short.
- `vp_session` = `vprofile([c for c in candles_1h if c["t"] >= start_of_utc_day(now_ts)])` — needs `now_ts` (pass it in, clock-free) to bound the session; empty session → `None`.
- `vp_comp30` = `vprofile(candles_1h)` over the full (~30d) window.
- The structure block is gated on the candle inputs it needs; weekly/monthly/4h-EMA/comp30 each degrade independently (present only when their inputs suffice).

`build_structure` gains a `now_ts` parameter (for the session boundary) — the assembler already has it; no clock read in the library.

---

## 5. Audit table (`renderers/audit.py`)

Add the new fields to the Structure block of `READINGS`: `pwh` "Prior-week high", `pwl` "Prior-week low", `pmh` "Prior-month high", `pml` "Prior-month low", `ema_4h.20/50/200` "EMA20/50/200 4h", `vp_session.poc/val/vah` "Session POC/VAL/VAH", `vp_comp30.poc/val/vah` "30d-composite POC/VAL/VAH" — so they appear in the "Full data" table.

---

## 6. Testing

- **`compute/structure`**: from hand-built candle sets (1d/4h/1h + 2+ weekly + 2+ monthly), assert `pwh/pwl` = the prior-week candle's H/L, `pmh/pml` likewise, `ema_4h` values, `vp_session`/`vp_comp30` POC on a known distribution; None-safety when weekly/monthly/4h history is short/absent.
- **assemble**: extend the fake getter to serve the new `1w`/`1M` (and extended 4h/1h) fixtures; assert the structure block gains the new fields; honest gap — a weekly-fetch failure omits only `pwh/pwl` and leaves the rest of structure intact.
- **audit**: the new structure rows render.
- **conformance**: unchanged (the exemplar references none of these new fields yet — they're context/level-chain material, surfaced in the audit table; a future copywriter change could narrate them).
- **Recorded fixtures**: extend `scripts/record_fixtures.py` to capture the longer 4h/1h windows + `binance_klines_1w.json` + `binance_klines_1M.json` (trimmed).
- **live smoke**: exercises the extended fetches; the real structure block carries the new fields.

---

## 7. Design decisions log

| Decision | Choice | Rationale |
|---|---|---|
| PWH/PWL/PMH/PML source | **Native `1w`/`1M` klines, `[-2]` = prior completed period** | Matches BTCEdge; simplest correct source |
| 4h EMAs / comp30 VP | **Extend c4h to ~47d, c1h to ~31d** | Need ≥200 4h candles and ~30d of 1h; other blocks unaffected by longer windows |
| Weekly/monthly fetch failure | **Honest sub-gap: omit pwh/pwl or pmh/pml only** | Consistent with the honest-gaps contract |
| Copywriter | **No change** | New `structure.*` auto-surface via the pointer index + audit table; narration is a future fast-follow |
| Session boundary | **`now_ts` passed into build_structure** | Clock-free determinism |

---

*End of design — multi-timeframe structure.*
