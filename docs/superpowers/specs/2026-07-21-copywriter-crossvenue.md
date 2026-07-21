# OpenInterests — Teach the Copywriter Cross-Venue Funding + Aggregate OI — Design

**Date:** 2026-07-21
**Status:** Approved design — ready for implementation planning
**Builds on:** the merged copywriter ([design](2026-07-20-copywriter-design.md)) and the free-source data layer ([design](2026-07-21-free-sources-data-adapter.md)), which now produces `perps.funding_8h_pct_hl`, `perps.funding_divergence_pts`, `perps.oi_btc_hl`, `perps.oi_btc_total` from Hyperliquid. This is the fast-follow that layer flagged: teach the copywriter to *narrate* those fields.

---

## 1. Purpose & the core constraint

The data layer captures a Hyperliquid cross-venue signal, but the copywriter can only write what the **lexicon permits** and the **gold exemplar demonstrates** — so today it says nothing about it. This spec teaches the copywriter to narrate two things, **strictly descriptively** (the lint bans prediction):

1. **Cross-venue funding divergence** — Binance (CeFi) vs Hyperliquid (DeFi) funding: *where leveraged demand sits*.
2. **Aggregate open interest** — total BTC OI across both venues: *total cross-venue leverage*.

**Frame (Vincent's decision): "positioning — where leverage sits."** Describe the split and the total; never a convergence/mean-reversion call.

**The load-bearing constraint — conditional narration.** Hyperliquid is a *non-critical* source: a state may or may not carry the `*_hl`/`oi_btc_total` fields (they're absent when HL is unreachable). The copywriter must narrate the cross-venue signal **only when those fields are present**, and produce a clean read without it when absent. The provenance validator already enforces this from below (an atom pointing at an absent field fails to resolve → self-repair drops it), but the prompt must state the conditional explicitly so the model doesn't fabricate.

---

## 2. Scope

**In scope:** lexicon v0.5 (new descriptive terms), a fixture state carrying the 4 new `perps` fields, an updated gold exemplar that narrates the signal, a conditional prompt nudge, and version-pin reconciliation. BTC + auction lens only, as before.

**Out of scope:** the data layer (done), any new numeric methodology (the fields already exist and are unit-verified live), Deribit options (the *next* feature), multi-asset.

**Branch:** fresh `copywriter-crossvenue` off `main`. Touches `docs/LEXICON.md`, `tests/fixtures/`, `exemplars/`, `src/openinterests/prompt.py`, copywriter tests — **zero overlap** with the `free-sources` branch (PR #3), so both merge independently.

---

## 3. Lexicon v0.5 (`docs/LEXICON.md`)

Add descriptive vocabulary, modeled on the existing two-venue precedent ("Coinbase premium / US discount", §4). New Section-2 (perps) rows:

| Term | Usage (example register) | Register |
|---|---|---|
| funding divergence (CeFi vs DeFi) | "Binance funding richer than Hyperliquid: leverage concentrated on the centralized venue" | core |
| aggregate / cross-venue open interest | "OI 139k BTC across Binance and Hyperliquid" | core |
| Hyperliquid | the on-chain (DeFi) perp venue, named like Binance/Coinbase | amt/name |
| CeFi / DeFi | centralized vs on-chain venue descriptors (mixed-case, so not caught by the acronym lint, but admitted here for discipline) | bridge |

Rules to honor (the lexicon governs itself):
- **Version bump** `# EDGE BRIEF LEXICON v0.4` → **v0.5** + a changelog line (§ header rule).
- **≥2 corpus citations per new term** (§11 rule) — sourced from the professional desk corpus (Deribit Insights / Kaiko / Glassnode / Amberdata discussion of CeFi-vs-DeFi funding and cross-venue OI). Sourcing these real citations is a build step, not a placeholder.
- The lint scrapes acronyms from this file (`brief_lint.py:50`), so admitting the terms here is what *un-blocks* any brief that uses them; spelling out "Hyperliquid" (not "HL") avoids the `[A-Z]{2,5}` acronym flag entirely.

---

## 4. Fixture state (`tests/fixtures/2026-07-16-1228Z-state.json`)

Add to `perps` (values plausible for that date; `oi_btc=102094`, `funding_8h_pct=0.0044` already present), matching the data layer's exact keys + formulas:

```
"funding_8h_pct_hl": 0.0012,          # HL funding that day (lower than Binance)
"funding_divergence_pts": -0.0032,    # = funding_8h_pct_hl - funding_8h_pct  (HL - Binance; negative = CeFi richer)
"oi_btc_hl": 36800,                    # HL BTC OI (~0.36x Binance, matching the live ratio)
"oi_btc_total": 138894                 # = oi_btc + oi_btc_hl
```

These must be internally consistent (the divergence = HL − Binance; the total = Binance + HL) so the atoms value-match. Required before the exemplar can point atoms at them (`test_elevated_exemplar` validates provenance).

---

## 5. Gold exemplar (`exemplars/BTC-auction-2026-07-16-1228Z.read.json`)

Extend the story ¶2 positioning sentence (currently: *"Funding cooled … to 0.0044% per 8h, taker … 0.96, and open interest is down 3.1% in 24h: trimming, not adding."*) to add the cross-venue read in the chosen positioning frame, e.g.:

> "Funding cooled from this morning's spike to 0.0044% per 8h on Binance against 0.0012% on Hyperliquid — the centralized venue carries the richer funding — with taker buy/sell near even at 0.96 and Binance open interest down 3.1% in 24h against 139k aggregate across both venues: trimming, not adding."

New atoms: `perps.funding_8h_pct_hl` (0.0012) and `perps.oi_btc_total` (139k display). Keep the existing `perps.funding_8h_pct`/`oi_d24h_pct`/`taker_4h` atoms with correct venue attribution (the −3.1% is **Binance** OI change; 139k is the **aggregate** — attributed distinctly, not conflated).

**Atom/display discipline:** the funding-gap direction is carried in *words* ("Binance richer than Hyperliquid — leverage on the centralized venue"), not as a signed `funding_divergence_pts` number in prose, avoiding a "−0.0032pt" display awkwardness. `funding_divergence_pts`/`oi_btc_hl` remain in the state (data-layer parity) but need not be surfaced numerically. Bump the exemplar's `meta.lexicon_version` → `0.5`.

---

## 6. Prompt (`src/openinterests/prompt.py`) — conditional nudge

Add one RECIPE/SCHEMA_GUIDE line making the conditional explicit:

> "If — and only if — the facts file carries cross-venue funding/OI (`perps.funding_8h_pct_hl`, `perps.oi_btc_total`), note the CeFi/DeFi funding split and the aggregate OI in the positioning paragraph, descriptively (where leverage sits — never a convergence call). If those fields are absent, omit the cross-venue read entirely."

The exemplar teaches the *present* case by example; this line teaches the *absent* case (omit). No schema change — the pointer index auto-surfaces the new fields when present.

---

## 7. Version-pin reconciliation

Bumping the lexicon file + the exemplar to v0.5 must not break the read-schema-spike snapshot, which is a **separate historical v0.4 artifact** that does not use the new terms. The plan will:
- Bump: `docs/LEXICON.md` header, the exemplar `meta.lexicon_version`, and `test_elevated_exemplar` if it pins the version.
- **Leave at v0.4** (historical snapshot, still valid against the current lexicon since it uses no new terms): `tests/fixtures/2026-07-16-1228Z-read.json`, `tests/fixtures/2026-07-16-1228Z-original-brief.md`, and the pins in `test_validate.py` / `test_read_schema.py` / `test_cli.py` / `test_long_form_renderer.py` — **unless** a test genuinely re-derives the footer from the lexicon file (the build verifies which, and bumps only what actually breaks). The footer version comes from each read's `meta.lexicon_version`, so the v0.4 snapshot's footer stays v0.4 and its tests pass untouched.

---

## 8. Testing

- **`test_elevated_exemplar`**: the updated exemplar still round-trips, `validate_read` passes against the updated fixture state (new atoms resolve + value-match), and `brief_lint.py` PASSes (new terms admitted in the lexicon). This is the primary gate.
- **Conditional-omission guard (deterministic)**: `validate_read` on a hand-authored read that mentions a cross-venue atom against a state *lacking* the field must FAIL (pointer unresolved) — proving the "absent → omit" contract is enforced from below. A small unit test.
- Full existing suite stays green (the v0.4 snapshot tests untouched).
- **Live-ish check (optional, no API):** run the copywriter offline path is out of scope here (needs ANTHROPIC_API_KEY); the exemplar + lint gates are the deterministic proof. A real generation run is deferred to whenever the API is funded, same as the copywriter's own live test.

---

## 9. Design decisions log

| Decision | Choice | Rationale |
|---|---|---|
| What to narrate | **Funding divergence (positioning) + aggregate OI** | Vincent's frame; the two trader-meaningful cross-venue signals |
| Framing | **Descriptive "where leverage sits"** | Lint bans prediction; no convergence call |
| Divergence in prose | **Direction in words, not a signed number** | Avoids "−0.0032pt" display; `funding_divergence_pts` stays as data |
| Conditionality | **Narrate only when `*_hl`/total present; else omit** | HL is non-critical; validator enforces from below, prompt states it |
| Lexicon | **v0.5, new descriptive terms + ≥2 citations** | The copywriter can only use admitted vocabulary; the lexicon governs its own versioning |
| Version pins | **Bump lexicon + exemplar; leave the v0.4 schema snapshot** | The snapshot is a historical artifact using no new terms; footer is per-read meta |
| Branch | **Fresh off `main`, independent of PR #3** | No file overlap; both merge independently |

---

*End of design — teach the copywriter cross-venue funding + aggregate OI.*
