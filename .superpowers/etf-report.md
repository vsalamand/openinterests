# ETF-flows feature — build report

Branch: `etf` (off `main`). TDD, stdlib-only, additive.

## Block shape
`state["etf"]` is **ALWAYS set**. Shape: `{ net_musd?, date?, source, status, note? }`.
- `status` ∈ {`confirmed`, `manual`, `conflicting`, `unpublished`, `stale`, `unavailable`}.
- `net_musd` — daily net flow in US$ millions (+in / −out), present only when scored (`confirmed`/`manual`).
- `date` YYYY-MM-DD, `source` (e.g. "Farside" / "manual"), optional `note`.

## Manual / auto / status logic (`data/compute/etf.py: build_etf(manual, auto, now_ts)`, clock-free)
1. **manual dict present** → apply freshness guard (below); else pass through as-is, defaulting
   `status` to "manual" when it carries a `net_musd` and no status (safety net; keeps at least a status).
2. **else auto dict present** → return auto (best-effort Farside parse; usually None).
3. **else** → `{"status": "unavailable", "source": None, "net_musd": None, "note": "no verified free source"}`.

Manual is the primary path; auto is best-effort and expected to degrade to None (Farside 403s stdlib).

## Freshness guard
If `manual["date"]` parses and is **more than 2 days** before `now_ts` (`now_ts - ts > 2*86400`):
downgrade to `status: "stale"`, **drop `net_musd`**, append `" (stale)"` to note. Never report a
week-old flow as today's. Boundary: exactly 2 days old is still scored (tested).

## Auto adapter (`data/adapters/etf.py: fetch_etf_flow(getter=get_json)`)
Fetches `https://farside.co.uk/btc/` via the getter; on ANY exception, non-string/empty payload, or
unparseable table → returns None. Includes a defensive stdlib `html.parser`-based table parser
(finds the Date/Total header, picks the latest-date row, handles `(259.0)` → −259.0) that is exercised
by tests against a Farside-like payload even though live Farside can't be recorded.

## Wiring
- `assemble.py`: `_read_etf_manual()` reads `<REPO>/data/etf_manual.json` (parents[3]) if present;
  `manual`/`auto` both `safe()`-guarded; `state["etf"] = build_etf(manual, auto, now_ts)` always set.
- `.gitignore`: `data/etf_manual.json` (operator data). Committed `data/etf_manual.example.json`.
- `renderers/audit.py`: new `ETF` block — `net_musd` "ETF net flow" (v>0 "net inflow — institutional
  demand" / v<0 "net outflow — institutional supply"); `status` "ETF status" ("scored" when
  confirmed/manual, else "not scored — <status>"). Not-scored renders status only (net_musd None is
  skipped) → no fake number.
- `prompt.py`: conditional instruction mirroring macro/greeks — describe scored flow (confirmed/manual),
  say "not scored" + why for conflicting/unpublished/stale/unavailable, never invent a number, omit if absent.
- Lexicon: no change — "ETF" is already a recognized acronym in docs/LEXICON.md (§0/§4).

## Verification
- Full suite: **324 passed, 3 skipped** (was 305 passed, 3 skipped — +19 additive tests).
- No fixture drift: no `tests/**/fixtures/*` recorded fixture modified (ETF auto is mocked, not recorded).
- `etf` block ALWAYS present; assembly never crashes on ETF (auto/manual both safe()-guarded, adapter
  swallows all exceptions).
- Four fake getters (assemble/conformance/fetch_cli/generate_cli) given a `farside.co.uk` → None branch.
- `data/etf_manual.json` confirmed git-ignored; only `data/etf_manual.example.json` is committed.
