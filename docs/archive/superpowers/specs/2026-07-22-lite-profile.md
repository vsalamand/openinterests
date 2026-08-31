# OpenInterests — Lite Profile (cost-cut, same core read) — Design

**Date:** 2026-07-22
**Status:** Approved. Vincent wants ~50–65% cheaper briefs with the core read intact, by removing low-ROI sections. The daily operate run uses `lite`; the full brief stays available on-demand.

---

## 1. What lite cuts (vs full)

| Section | Full | Lite |
|---|---|---|
| verdict | ✓ | ✓ |
| levels (2) | ✓ | ✓ |
| meta.change_note ("what changed") | ✓ | ✓ |
| story | 5–8 blocks | **3–4 tight blocks** |
| **bias_check** | ≥2 blocks | **omitted** |
| **frame reasoning** (meta.dominant_block / promotion_check) | ✓ | **omitted (empty strings)** |
| conditional enrichment (greeks/macro/positioning/stablecoins/etf) | paragraph each | **one clause each, only the most salient** |
| thinking effort | medium | **low** |
| judge | Sonnet | Sonnet |

The cuts compound: fewer sections/atoms → higher first-attempt gate-pass rate → the self-repair (≈40% of cost) fires less often.

---

## 2. Threading a `profile`

A single `profile: "full" | "lite"` param, defaulting to `"full"` everywhere (no behaviour change unless lite is requested).

- **`prompt.build_system_prompt(..., profile="full")`** — when `lite`, append a `LITE_OVERRIDE` block AFTER the recipe:
  > "LITE MODE — produce a shorter daily read: OMIT bias_check entirely (empty list). Leave meta.dominant_block and meta.promotion_check as empty strings. Keep any conditional enrichment (greeks/macro/positioning/stablecoins/etf) to ONE clause each, only the single most salient — not a paragraph. story = 3–4 short blocks. Everything else (verdict, the two levels, meta.change_note, provenance rules, word rules) is unchanged."
- **`copywriter.build_prompts_for(..., profile="full")`** — passes profile to build_system_prompt. (System prompt now varies by profile — the cache key differs, which is correct.)
- **`copywriter.generate_read(..., profile="full")`** — passes profile to the gate.
- **`validate.validate_read(read, state, profile="full")` / `validate_structure(..., profile)`** — in `lite`, SKIP the `len(bias_check) >= 2` requirement (bias_check may be empty). All other checks (provenance, reconciliation, change_note non-empty, ≥1 up/down level) unchanged. Full mode is byte-identical to today.
- The gate wrapper (`copywriter.gate` or wherever validate_read + lint are invoked) threads `profile` to `validate_read`. The **lint** (`brief_lint.py`) is unchanged — it scans the rendered narrative; an omitted bias-check/frame simply isn't there. Verify a lite render still lints PASS.

---

## 3. Renderer (`renderers/long_form.py`)

- `bias_check` already renders only when non-empty → lite (empty) omits it. ✓
- **Guard the frame line:** only emit the `**Frame.** ...` line when `meta.dominant_block` is non-empty (lite leaves it empty). Today it always renders — add the guard so lite doesn't print "**Frame.**  Promotes otherwise: ".
- Everything else renders the same.

---

## 4. CLI + daily run

- **`__main__.py generate`**: add `--profile {full,lite}` (default `full`). Thread it into `build_prompts_for` + `generate_read`. When `--profile lite` and no explicit `--effort`, default effort to `low` (lite's cheaper thinking); an explicit `--effort` still wins.
- **`scripts/daily_brief.py`**: call the generate path with `profile="lite"`, `effort="low"`. (The operate run is lite.)

---

## 5. Testing

- `prompt`: `build_system_prompt(profile="lite")` contains the LITE_OVERRIDE ("OMIT bias_check"); `profile="full"` does not (unchanged).
- `validate`: a read with 0 bias_check FAILS under `profile="full"` (today's behaviour) but PASSES under `profile="lite"` (all else valid); provenance/reconciliation still enforced in lite.
- `long_form`: with empty dominant_block, the "**Frame.**" line is absent; with it set, present (full unchanged).
- `generate` CLI: `--profile lite` threads through (assert the system prompt carried to the client contains the lite override; assert effort defaults to low for lite, medium for full).
- `daily_brief`: uses profile lite / effort low (assert via the injected client's recorded kwargs).
- Full suite green; the full-profile path is unchanged (all existing tests pass without modification except where they now pass `profile="full"` explicitly if a signature changed — keep defaults so they don't need editing).
- **Live A/B (I run after the build):** full vs lite on the SAME saved state → report both costs + both judge verdicts, to confirm ~55–65% saving with a passing judge.

---

## 6. Decisions

| Decision | Choice | Rationale |
|---|---|---|
| Mechanism | **One `profile` param, default full** | Zero behaviour change unless lite requested |
| Cuts | **bias_check + frame reasoning out; terse conditionals; 3–4 story blocks; effort low** | Highest tokens-saved-per-value-lost; keeps the core read |
| Validation | **Relax only bias_check≥2 in lite** | Provenance/accuracy stay hard-gated in both |
| Daily run | **lite** | The operate cost target |
| Full brief | **Unchanged, on-demand** | Nothing lost for when Vincent is back |

---

*End of design — lite profile.*
