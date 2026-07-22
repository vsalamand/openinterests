# `generate` CLI + `--model`/`--effort` A/B — report

Branch: `generate-cli`. Two commits:

1. `143b4fa` — refactor: extract `build_prompts_for` + cost tracking into shared modules
2. `94550bd` — feat: add `generate` CLI subcommand with `--model`/`--effort` A/B switch

## What was built

### 1. Shared prompt builder (no duplication)

`build_prompts_for(state, state_path, *, asset="BTC", cadence="daily-pre-asia", lens="auction-market")`
now lives in `src/openinterests/copywriter.py` (reads `docs/LEXICON.md`, `docs/voice-rubric.md`,
and the gold exemplar state+read off disk, then calls `build_system_prompt`/`build_user_prompt`/
`format_pointer_index` from `prompt.py`). `scripts/eval_copywriter.py` was rewritten to import it
instead of carrying its own copy — the old local `LEXICON`/`RUBRIC`/`EXEMPLAR_*` constants and
`build_prompts_for` definition were deleted from the script. `tests/test_eval_script.py` (which
loads `eval_copywriter.py` via `importlib` and asserts on `mod.build_prompts_for`) passes unchanged
because the import puts the name in the script's module namespace.

### 2. Shared cost tracking

`src/openinterests/cost.py` (new) holds `CostTracker` (wraps an Anthropic client, records
`response.usage` per call) and `cost(usages, model=...)` (per-model $/1M-token rates — added a
Sonnet 5 row alongside the existing Opus 4.8 row, since the whole point of `--model` is an
accurate cost trade-off). `scripts/eval_copywriter.py` now imports `cost`/`CostTracker` from there
instead of defining `_cost`/`_CostTracker` locally.

### 3. `generate` CLI subcommand

```
python -m openinterests generate --asset BTC [--state PATH] --out briefs/today.md
  [--model opus|sonnet] [--effort high|medium|low] [--no-judge]
```

Added to `src/openinterests/__main__.py` as `_cmd_generate`, wired in `main()` alongside
`render`/`fetch` (both left byte-for-byte untouched — the diff is purely additive).

- `--state PATH` given → load that facts file. Otherwise fetch live via
  `assemble_state(now_ts=int(time.time()), getter=, poster=)` (the clock call lives only here,
  at the entry point) and stash the assembled state in a `tempfile.NamedTemporaryFile`, since the
  gate/lint step shells out to `scripts/brief_lint.py --state <path>` and needs a real file. The
  temp file is removed in a `finally` block regardless of outcome (verified manually — no leaked
  files in `$TMPDIR` after a run).
- `--model opus|sonnet` maps to `claude-opus-4-8` (default) / `claude-sonnet-5`, passed to
  `generate_read(model=...)`.
- **Judge stays on Opus.** `judge_read(..., model="claude-opus-4-8")` is called unconditionally,
  regardless of `--model` — verified by a test that runs `--model sonnet` and asserts the second
  (judge) call still carries `model="claude-opus-4-8"`.
- `anthropic.Anthropic()` is constructed lazily only when no client is injected; if
  `ANTHROPIC_API_KEY` is unset in that case, prints a clear message and returns 1 without
  attempting any network call.
- On `generate_read` failure (`ok=False`): prints `GENERATE FAILED:` + each violation, exits 1.
- On success: `render_long_form(read)` → `--out` (parent dir created). Prints the per-read $ cost
  (via `CostTracker`/`cost`, moved to the shared `cost.py` module). Unless `--no-judge`, judges
  against the gold exemplar (`exemplars/BTC-auction-2026-07-16-1228Z.read.json`) and prints
  `accuracy=… recipe=… voice=…  PASS` (or `FAIL`) + judge cost. Always prints `WROTE <out>` at
  the end on success.
- `main()` gained an optional `client=None` kwarg (alongside the existing `getter`/`poster`
  injection points) purely for testability — production code paths still build a real
  `anthropic.Anthropic()` when no client is passed.

## `--effort`: shipped, not deferred

The skill's Thinking & Effort table for Opus 4.8 / Sonnet 5 says effort is a **separate** top-level
control (`output_config.effort`, values `low|medium|high|xhigh|max`, default `high`), independent
of the `thinking` parameter (`{"type": "adaptive"}` is the only "on" mode for these models, and the
existing code already sets it explicitly). Rather than trust the doc alone, I inspected the
installed SDK's source (`anthropic==0.117.0`, already a project dependency) directly:

- `anthropic.types.output_config_param.OutputConfigParam` is a `TypedDict` with
  `effort: Literal["low","medium","high","xhigh","max"]` and `format: JSONOutputFormatParam` —
  confirms `effort` is real and spelled as expected on this SDK version.
- `Messages.parse()`'s source shows it explicitly **merges** a caller-supplied `output_config`
  with the `output_format`-derived schema: `merged_output_config = {**output_config, "format":
  transformed_output_format}`. So passing both `output_format=ReadModel` (existing structured-output
  mechanism) and `output_config={"effort": effort}` in the same `.parse()` call composes cleanly —
  no conflict, no risk of the effort kwarg silently overriding/breaking the schema.

Given that verification, `generate_read()` now accepts `effort: str | None = None` and only adds
`kwargs["output_config"] = {"effort": effort}` when `effort is not None` — so omitting `--effort`
reproduces the exact prior behavior (no `output_config` at all). The CLI restricts `--effort` to
`high|medium|low` per the task spec (the SDK also supports `xhigh`/`max`, not exposed here).

## Test approach

All CLI tests mock the API boundary — no real network calls in the default suite:

- **Fake Anthropic client**: a `_FakeClient`/`_SeqMessages` pair whose `.messages.parse(**kw)`
  records every call's kwargs and returns a canned `SimpleNamespace(parsed_output=<ReadModel or
  JudgeVerdict>, usage=<fake usage>)`, injected via `main(argv, client=fake_client)`. This lets
  tests assert on the exact `model=`/`output_config=` values passed to `.parse()` without ever
  importing or calling the real `anthropic` package's network path.
- **Fake getter/poster** for the live-fetch (no `--state`) path: reuses the same fixture-backed
  routing pattern as `tests/data/test_assemble.py` (`tests/data/fixtures/*.json`), so
  `assemble_state()` runs its full real logic against static JSON instead of the network.
- **`--state` fixture**: `tests/fixtures/2026-07-16-1228Z-state.json` /
  `...-read.json`, already used by `test_cli.py` and `test_copywriter.py`, so the "happy path"
  gate/lint pass is a known-good combination, not a new assumption.
- One opt-in live test (`tests/test_generate_cli_live.py`), gated on `ANTHROPIC_API_KEY` exactly
  like the existing `tests/test_copywriter_live.py` / `tests/data/test_fetch_live.py` — skipped by
  default, runs the real CLI end-to-end when a key is present.

Coverage: success writes a non-empty brief and defaults to `claude-opus-4-8`; `--model sonnet`
maps to `claude-sonnet-5`; `--effort low` populates `output_config`, omitting `--effort` doesn't;
judge always runs on Opus even under `--model sonnet` and prints
`accuracy=/recipe=/voice=` + `PASS`/`FAIL`; a gate failure exits 1 with violations printed and no
`--out` file written; a missing `ANTHROPIC_API_KEY` with no injected client exits non-zero with a
clear message and touches no file; the live-fetch (no `--state`) path runs `assemble_state`
through the injected getter/poster, embeds the fetched state's JSON in the prompt, and — verified
manually with a `$TMPDIR` before/after diff — leaves no temp file behind even on gate failure.

## Full-suite count

`PYTHONPATH=src python3 -m pytest tests/ -q`:

- Before this work: **118 passed, 2 skipped**
- After this work: **126 passed, 3 skipped** (118 unchanged + 8 new deterministic generate-CLI
  tests + 1 new opt-in live test that skips by default, matching the existing gating convention)

No existing test was modified; `render`/`fetch` command bodies are untouched.
