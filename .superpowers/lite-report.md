# Lite Profile — cost-cut daily brief

Adds a `profile: "full" | "lite"` parameter, defaulting to `"full"` everywhere. Full
profile is byte-identical to before; lite trims low-ROI sections for a ~50-65% cheaper brief.

## Profile threading (default `"full"` at every seam)
- `prompt.build_system_prompt(..., profile="full")` — when `lite`, appends the new
  `LITE_OVERRIDE` constant right after `WORD_RULES` (before the lexicon), so it's prominent.
  Full omits it entirely → identical assembled text.
- `copywriter.build_prompts_for(..., profile="full")` → passes profile to build_system_prompt.
- `copywriter.generate_read(..., profile="full")` → passes profile to `gate`.
- `copywriter.gate(read, state, state_path, profile="full")` → threads profile to `validate_read`.
  Lint (`brief_lint.py`) is unchanged — it scans the rendered narrative; omitted sections
  simply aren't there.
- `validate.validate_read(read, state, profile="full")` / `validate_structure(..., profile="full")`.
- `__main__._cmd_generate` — new `--profile {full,lite}` (default full); threads into
  `build_prompts_for` + `generate_read`.
- `scripts/daily_brief.py` — the operate run is `GEN_PROFILE="lite"`, `GEN_EFFORT="low"`,
  threaded into `build_prompts_for` + `generate_read`.

## What lite omits (vs full)
- `bias_check` — omitted entirely (empty list). Prompt instructs OMIT; validation no longer
  requires `len(bias_check) >= 2`.
- Frame reasoning — `meta.dominant_block` + `meta.promotion_check` left as empty strings;
  the renderer's `**Frame.**` line is now guarded and skipped when `dominant_block` is empty.
- Conditional enrichment (greeks/macro/positioning/stablecoins/etf) — ONE clause each, only
  the single most salient, not a paragraph.
- Story — 3-4 short blocks (vs 5-8).
- Thinking effort — `low` (vs `medium`).

## Validation: lite relaxes ONLY the bias_check count
`validate_structure` skips the `len(bias_check) >= 2` check when `profile == "lite"`.
Every other check stays hard-enforced in BOTH profiles: provenance/atom resolution,
reconciliation, `change_note` non-empty, ≥1 up + ≥1 down level, level prose_chain/guardrail,
story ≥ 2. If bias_check is present in lite, its atoms are still validated (count not required).

## How full stays unchanged
- `build_system_prompt` appends `LITE_OVERRIDE` only under `profile == "lite"`.
- `validate_structure` guards the bias_check-count check with `profile == "full"` (default).
- The renderer's Frame guard triggers only on empty `dominant_block`; the full fixture sets it.
- Effort resolution: `effort = args.effort or ("low" if lite else "medium")` — full + no
  `--effort` still resolves to `medium`; an explicit `--effort` always wins.
- All other call sites (`_cmd_render`, `scripts/eval_copywriter.py`) use the `"full"` default.

## Verification
- Full suite: **366 passed, 3 skipped** (was 356 + 3; +10 new lite tests). No fixture drift;
  exemplar/full-profile snapshots untouched.
- New tests cover: prompt override presence/absence, validate bias_check relaxation +
  provenance still enforced in lite + present-atom validation, renderer Frame-line guard,
  generate CLI (lite override + effort low; full no-override + effort medium; explicit effort
  wins), and daily_brief operate run (lite override + effort low via recorded client kwargs).
