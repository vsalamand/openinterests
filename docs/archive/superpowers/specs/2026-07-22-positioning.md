# OpenInterests — Positioning (Top-Trader L/S + Basis) — Design

**Date:** 2026-07-22
**Status:** Approved (autonomous build — roadmap B2). Ports `BTCEdge/scripts/positioning_extras.py`.

---

## 1. Purpose

We already carry OI + funding in `perps`. The genuinely-missing positioning signal is **who is positioned**: top-trader long/short (accounts vs positions, and their divergence), and the **annualized quarterly basis** (the carry-trader's number). Add a new **`positioning`** block. All free/keyless Binance.

---

## 2. New `positioning` block

`positioning: { ls_account, ls_position, ls_global, ls_divergence, basis_annualized_pct, basis_days, basis_symbol }`
- `ls_account` — top-trader long/short **account** ratio (retail-ish account count).
- `ls_position` — top-trader long/short **position** ratio (size-weighted, big capital).
- `ls_global` — global (all-accounts) long/short ratio.
- `ls_divergence` — bool: `(ls_account > 1) != (ls_position > 1) or abs(ls_account - ls_position) > 0.5` — accounts and big capital on different sides.
- `basis_annualized_pct` — nearest liquid quarterly future's annualized basis vs spot; `basis_days`/`basis_symbol` for context. `None` if no quarterly with >3 days to expiry.

---

## 3. Sources (Binance, keyless)

- `GET https://fapi.binance.com/futures/data/{topLongShortAccountRatio,topLongShortPositionRatio,globalLongShortAccountRatio}?symbol=BTCUSDT&period=4h&limit=2` → each returns `[{longShortRatio, ...}]`; take `[-1].longShortRatio`.
- `GET https://fapi.binance.com/fapi/v1/ticker/price` → all futures prices; parse `BTCUSDT_YYMMDD` quarterly symbols; basis `ann = (f/spot - 1) * 365/days` for the nearest expiry with `days > 3` (spot = the assembler's futures-close spot).

---

## 4. Architecture

- **`adapters/binance.py`**: add `fetch_long_short(period="4h", *, getter=get_json) -> {"account":..,"position":..,"global":..}` (three GETs, floats) and `fetch_futures_prices(*, getter=get_json) -> list[{"symbol","price"}]`.
- **`compute/positioning.py`** (new, stdlib): `build_positioning(ls, futures_prices, spot, now_ts) -> dict` — the divergence logic + the quarterly-basis scan (`re.match(r"BTCUSDT_(\d{6})$")`, expiry via `datetime.strptime(...,"%y%m%d")`, days from `now_ts`; clock-free). None-safe throughout.
- **`assemble.py`**: `ls = safe("ls", lambda: binance.fetch_long_short(getter=getter))`, `fut = safe("futures_prices", lambda: binance.fetch_futures_prices(getter=getter))`; `if ls: state["positioning"] = safe("positioning_compute", lambda: build_positioning(ls, fut or [], spot, now_ts))`. Non-critical honest gap.
- **`renderers/audit.py`**: new `Positioning` block in READINGS — `ls_account` "Top L/S (accounts)" reading(v>1 "net long" / v<1 "net short"); `ls_position` "Top L/S (positions)"; `ls_global` "Global L/S"; `ls_divergence` "L/S divergence" (True → "accounts vs big capital split"); `basis_annualized_pct` "Quarterly basis" reading(v>0 "contango/carry positive" / v<0 "backwardation").

---

## 5. Fixtures — AVOID THE DRIFT TRAP

Do **NOT** run `scripts/record_fixtures.py`'s full `main()` — it re-captures EVERY source and drifts all fixtures. Instead: add the new captures to `record_fixtures.py` for the record, but for THIS feature capture ONLY the new files via a targeted one-off (a small inline fetch): `binance_ls_account.json`, `binance_ls_position.json`, `binance_ls_global.json`, `binance_futures_prices.json` (the futures-prices one is large — TRIM to BTCUSDT + BTCUSDT_* quarterly symbols only). Commit ONLY those new fixtures; leave every existing fixture untouched (`git status` must show no other fixture modified).

---

## 6. Testing

- `binance` adapter: fake getter → the three L/S ratios floats + the futures-prices list.
- `compute/positioning`: divergence logic across boundaries (both long, split sides, |diff|>0.5); basis formula on a known quarterly (`ann = (f/spot-1)*365/days`); nearest-expiry selection; None when no quarterly / short history. Clock-free (fixed now_ts).
- assemble: positioning block present on happy path; honest gap — an L/S fetch failure omits only `positioning`; a futures-prices failure leaves L/S ratios but `basis_*` None.
- audit: positioning rows render.
- conformance UNCHANGED (exemplar references no positioning field). Patch the assemble/conformance/fetch_cli/generate_cli fake getters ADDITIVELY for the new URLs.
- live smoke: real positioning block with sane values (L/S ~0.5–3, basis small %).

---

## 7. Design decisions log

| Decision | Choice | Rationale |
|---|---|---|
| Positioning home | **New `positioning` block** | Distinct from perps' OI/funding; matches BTCEdge |
| Divergence flag | **`(acc>1)!=(pos>1) or \|acc-pos\|>0.5`** | Verbatim from BTCEdge — accounts vs big-capital split |
| Basis | **Nearest quarterly >3d, annualized vs assembler spot** | The carry number; None if no quarterly |
| Fixtures | **Capture ONLY the 4 new files; never full record_fixtures** | Avoid re-drifting every source (the B1 trap) |
| Copywriter | **No change** | Auto-surfaced via pointer index + audit table |

---

*End of design — positioning.*
