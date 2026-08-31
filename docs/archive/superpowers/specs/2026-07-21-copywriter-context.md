# OpenInterests — Teach the Copywriter Macro + Stablecoins — Design

**Date:** 2026-07-21
**Status:** Approved design — ready for implementation planning
**Builds on:** the merged macro + stablecoins data blocks and the copywriter. The narration fast-follow for the last two context blocks, same pattern as the options-greeks teach.

---

## 1. Purpose & the key simplification

The data layer now produces `macro` (BTC↔NQ/DXY correlation + econ-calendar `events`) and `stablecoins` (supply + 7d/30d change), but the read narrates neither. Teach it to, **strictly descriptively** (the lint bans prediction).

**The lexicon already permits it.** Section 5 (Macro/Events) defines `catalyst`, `decorrelated / correlation regime` ("BTC trades decorrelated from NQ"), `risk-on / risk-off`; Section 4 defines `stablecoin supply` ("dry powder shrinking"). So — like the greeks — **no lexicon change, no version bump.** Only a fixture addition (a `stablecoins` block), an exemplar demonstration, a prompt nudge, and a guard test.

**Conditionality:** both blocks are non-critical (a state may lack them if a source is down). Narrate them **only when present**; omit cleanly when absent — enforced from below by the provenance validator, stated in the prompt.

---

## 2. Scope

**In scope:** add a `stablecoins` block to the fixture state; narrate macro + stablecoins in the gold exemplar (new atoms on the clean fields); a conditional prompt nudge; a conditional-omission guard test. BTC + auction lens.

**Out of scope:** the data layer (done); any lexicon/version change (vocabulary already present); conformance change (these remain context blocks — `SPINE_BLOCKS` unchanged); multi-asset.

**Branch:** `copywriter-context` off `main`.

---

## 3. What the exemplar narrates (descriptive, existing vocabulary)

- **Macro** — the tape is **decorrelated**: NQ correlation `−0.02`, DXY `−0.08` → a crypto-specific session, insulated from the macro tape; into the scheduled **catalyst** (the retail-sales print). Atoms: `macro.corr_nq`, `macro.corr_dxy`. The `events` text is referenced *qualitatively* (the catalyst) — no atom, since the only tokens are a time (`12:30`, temporal-skipped) and words. Placement: a session-context sentence in `story[0]` (¶1), which already leads with the session.
- **Stablecoins** — liquidity direction via the **change %**: supply up `+0.4%` on the week (`+2.1%` over 30 days) → **dry powder building**. Atoms: `stablecoins.change_7d_pct`, `stablecoins.change_30d_pct`. **Deliberately not** the absolute `$250B` total — the lint's number regex doesn't multiply a `B` suffix, so a `"250B"` token wouldn't reconcile with the raw `total_usd`; the change % conveys the signal cleanly and reconciles exactly.

**Four new atoms** (value-match the fixture exactly): `macro.corr_nq`(−0.02), `macro.corr_dxy`(−0.08), `stablecoins.change_7d_pct`(0.4), `stablecoins.change_30d_pct`(2.1). No existing atom altered/dropped (the `test_elevated_exemplar` subset invariant permits additions).

---

## 4. Fixture state (`tests/fixtures/2026-07-16-1228Z-state.json`)

The `macro` block already exists (`corr_nq=-0.02`, `corr_dxy=-0.08`, `events`, `active`). **Add** a `stablecoins` block with the clean data-layer keys, plausible for the period (modest liquidity growth):

```json
"stablecoins": {
  "total_usd": 250000000000,
  "change_7d_pct": 0.4,
  "change_30d_pct": 2.1
}
```

(`total_usd` is present for data parity but not surfaced as an atom — see §3.)

---

## 5. Prompt — conditional nudge (`src/openinterests/prompt.py`)

One RECIPE line, mirroring the greeks/cross-venue conditionals:
> "If — and only if — the facts file carries macro/stablecoin context (`macro.corr_nq`/`macro.corr_dxy`, `stablecoins.change_7d_pct`), note the correlation regime (decorrelated vs risk-on/off) and any scheduled catalyst, and the stablecoin-supply liquidity direction (dry powder building/shrinking via the change %, not the absolute total), descriptively — never a directional call. If those fields are absent, omit them."

No schema change — the pointer index auto-surfaces the fields when present.

---

## 6. Testing

- **`test_elevated_exemplar`** (primary gate): the updated exemplar round-trips, `validate_read` passes against the updated fixture (the 4 new atoms resolve + value-match), and `brief_lint.py` PASSes (numbers trace; `decorrelated`/`catalyst`/`stablecoin supply`/`correlation` are lexicon terms; no predictive/first-person). Subset atom-invariant holds (4 additions).
- **Conditional-omission guard** (new deterministic test): a read carrying a `macro.corr_nq` (or `stablecoins.change_7d_pct`) atom must FAIL `validate_read` against a state whose `macro`/`stablecoins` lacks that field (or the block) — the "absent → omit" contract.
- Full existing suite stays green (no version pins move — the lexicon is untouched).

---

## 7. Design decisions log

| Decision | Choice | Rationale |
|---|---|---|
| What to narrate | **Macro correlation regime + catalyst; stablecoin liquidity direction** | The two remaining context blocks; standard desk framing |
| Lexicon | **No change, no version bump** | Section 5 + 4 already define the vocabulary |
| Fixture | **Add a `stablecoins` block; `macro` already present** | Data parity; the exemplar needs fields to point at |
| Stablecoin narration | **Change % ("dry powder building"), not the absolute total** | Lint doesn't multiply a `B` suffix; the change % is the signal and reconciles exactly |
| macro `events` | **Referenced qualitatively (catalyst), no atom** | It's text; the only token is a temporal-skipped time |
| Framing | **Descriptive** | Lint bans prediction; correlation regime + liquidity stated, never a call |
| Conditionality | **Narrate only when present; else omit** | Non-critical blocks; validator enforces, prompt states it |
| Branch | **Off `main`** | Has the data + v0.5 lexicon; no stacking |

---

*End of design — teach the copywriter macro + stablecoins.*
