# OpenInterests — Teach the Copywriter the Options Greeks — Design

**Date:** 2026-07-21
**Status:** Approved design — ready for implementation planning
**Builds on:** the merged Deribit options block (`state["options"]`: `gex_musd_1pct`, `skew_7d_pts`/`skew_30d_pts`, `iv_front_pct`/`iv_30d_pct`, `max_pain`, `flip_*`, …) and the copywriter. This is the greeks analogue of the Hyperliquid cross-venue fast-follow.

---

## 1. Purpose & the key simplification

The data layer computes the options greeks (dealer gamma exposure, 25Δ skew, IV term structure), but the read narrates only `max_pain` and the gamma flip. Teach it to narrate the greeks too, **strictly descriptively** (the lint bans prediction).

**The simplification: the lexicon already permits all of it.** Section 3 (Options) already defines `GEX` ("dealer gamma exposure"), `gamma / long gamma / short gamma`, `gamma flip`, `skew (25d)` ("puts bid"/"calls bid"), `IV / implied move / straddle breakeven`, and `event is priced` (front IV above 30d before a known event). Section 0 admits the `GEX`/`IV` abbreviations. So — unlike the Hyperliquid teach — there is **no lexicon change, no version bump, and no fixture change** (the fixture already carries the greek fields). The copywriter simply lacks a *demonstration*; the exemplar provides it.

**Conditionality (the load-bearing contract).** Options is a non-critical source — a state may lack the `options` block (Deribit unreachable). The copywriter narrates the greeks **only when the fields are present**, and produces a clean read without them when absent. The provenance validator enforces this from below; the prompt states it explicitly.

---

## 2. Scope

**In scope:** narrate all three greek signals in the gold exemplar (with new atoms on the clean fields), a conditional prompt nudge, and a conditional-omission guard test. BTC + auction lens.

**Out of scope:** the data layer (done), any lexicon/vocabulary change (already present), Yahoo macro / DefiLlama stablecoins (later), multi-asset.

**Branch:** `copywriter-greeks` off `main` (which has the options data + v0.5 lexicon). Touches `exemplars/…read.json`, `src/openinterests/prompt.py`, and a new guard test — no data-layer overlap.

---

## 3. What the exemplar narrates (all descriptive, existing vocabulary)

The greeks live in the story's map/positioning paragraph (`story[1]`), which already names the `61,400 gamma flip` and the `63,000 max pain`. Weave in:

- **GEX regime** — `dealer gamma exposure (GEX)` at `+148.6M`/1% (dealers long gamma, dampening moves; below the 61,400 flip it turns negative and hedging amplifies). Ties directly to the flip the read already narrates. `GEX` defined once at first use per the lexicon abbreviation rule. Atom: `options.gex_musd_1pct`.
- **25Δ skew** — put-bid, `+2.9` points at 7 days steepening to `+4.1` at 30 days. Atoms: `options.skew_7d_pts`, `options.skew_30d_pts`.
- **IV term structure** — front implied vol `37.4%` above the `34.3%` 30-day → **the print is priced as an event** (the lexicon's `event is priced`). Atoms: `options.iv_front_pct`, `options.iv_30d_pct`.

**Placement/readability:** the GEX regime attaches to the existing gamma-flip clause; skew + IV go in one compact options-vol sentence — so `story[1]` gains ~2 clauses, not a wall of text. The voice rubric governs prose quality; the exemplar must stay professional and readable, not a metric dump.

**Five new atoms** (all point at existing clean fields, value-match the fixture exactly):
`options.gex_musd_1pct`(148.6), `options.skew_7d_pts`(2.9), `options.skew_30d_pts`(4.1), `options.iv_front_pct`(37.4), `options.iv_30d_pct`(34.3). No existing atom altered/dropped (the `test_elevated_exemplar` subset check — relaxed in the cross-venue work — permits additions).

---

## 4. Prompt — conditional nudge (`src/openinterests/prompt.py`)

One RECIPE line, mirroring the cross-venue nudge:
> "If — and only if — the facts file carries options greeks (`options.gex_musd_1pct`, `options.skew_7d_pts`, `options.iv_front_pct`/`options.iv_30d_pct`), note the dealer-gamma (GEX) regime around the flip, the 25Δ skew, and the IV term structure, descriptively (define GEX once; 'event is priced' only when front IV is above 30d — never a directional call). If those fields are absent, omit the greeks."

No schema change — the pointer index auto-surfaces the fields when present.

---

## 5. Testing

- **`test_elevated_exemplar`** (primary gate): the updated exemplar round-trips, `validate_read` passes against the fixture state (the 5 new atoms resolve + value-match), and `brief_lint.py` PASSes — including the "define GEX once" and acronym checks (GEX/IV already in the lexicon). The subset atom-invariant holds (5 additions, nothing dropped).
- **Conditional-omission guard** (deterministic, new test): a read carrying an `options.gex_musd_1pct` atom must FAIL `validate_read` against a state whose `options` lacks that field (or has no `options` block) — the "absent → omit" contract enforced from below.
- Full existing suite stays green (no version pins move — the lexicon is untouched).
- Live generation (a real copywriter run) is deferred to whenever `ANTHROPIC_API_KEY` is funded, same as the copywriter's own live test; the exemplar + lint gates are the deterministic proof here.

---

## 6. Design decisions log

| Decision | Choice | Rationale |
|---|---|---|
| What to narrate | **All three greeks: GEX regime + 25Δ skew + IV term** | Standard options-desk read; vocabulary already present |
| Lexicon | **No change, no version bump** | Section 3 already defines GEX/gamma/skew/IV/event-priced; Section 0 admits GEX/IV |
| Fixture | **No change** | The options block already carries the greek fields |
| Framing | **Descriptive** | Lint bans prediction; GEX regime + skew + IV stated, never a directional call |
| Conditionality | **Narrate only when the options greek fields are present; else omit** | Options is non-critical; validator enforces, prompt states it |
| Placement | **GEX with the flip clause; a compact skew+IV sentence** | Keeps `story[1]` readable, not a metric dump |
| Branch | **Off `main`** | Main now has the options data + v0.5 lexicon; no stacking needed |

---

*End of design — teach the copywriter the options greeks.*
