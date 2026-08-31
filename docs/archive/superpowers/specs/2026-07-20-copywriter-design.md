# OpenInterests — Trader Copywriter — Design

**Date:** 2026-07-20
**Status:** Approved design — ready for implementation planning
**Requirements:** [PRD v0.3](../../../PRD.md) (§6 quality-first metric — accurate, unbiased, worth reading).
**Builds on:** [read-schema design](2026-07-17-openinterests-read-schema-design.md) and the shipped modules `read.py`, `validate.py`, `pointers.py`, `renderers/long_form.py`, and the vendored `scripts/brief_lint.py` + `docs/LEXICON.md`. The copywriter was explicitly quarantined out of the read-schema spike; this designs it.

---

## 1. Purpose & Scope

The **trader copywriter** is the AI step that turns a facts file (`state.json`) into a
**validated `Read`** (the hybrid schema of prose blocks + provenance-bound number atoms).
It is the primary-metric risk: whether an LLM can produce a read that is accurate, unbiased,
lint-passing, *and* worth reading.

**In scope (MVP):**
- `generate_read(state) -> CopywriterResult` — Claude produces the read; a code-controlled
  self-repair loop drives it to pass `validate_read` + the vendored lint before returning.
- The **prompt system**: lexicon + tight recipe + voice rubric + craft anchors + schema +
  few-shot exemplars, with a provenance-aid pointer index.
- A **voice pipeline** (design-time) that distills a rubric from professional research-desk
  writing and produces elevated gold-standard exemplars.
- An **LLM-judge** eval harness for fast prompt iteration against the gold standard.
- Developed and quality-gated against the existing **real fixture states** (no live data).

**Out of scope (later, each its own spec):** data adapters (`sources → state.json`), the X
renderer, lens/cadence as live settings, and any model fine-tuning. Only BTC + the
auction-market lens + one fixture state → one read.

**Success:** a generated read passes `validate_read` + the lint AND Vincent rates it
accurate + worth-reading (Worth-reading/Trust vs the gold standard).

---

## 2. Architecture

The copywriter sits **before** the renderer and emits a validated `Read`:

```
state.json ──► COPYWRITER (Claude, self-repairing) ──► Read ──► [renderer / lint / CLI, shipped]
```

Internally:

```
                         ┌──────────────── self-repair loop (≤ max_attempts) ───────────────┐
state + pointer index ──►│ messages.parse(ReadModel) ─► Read ─► validate_read + lint(render) │
(cached system prompt)   │      ▲                                        │                   │
                         │      └──── append violations verbatim ◄───────┘ (if any)          │
                         └──────────────────────────────────────────────────────────────────┘
                                   ok → CopywriterResult(read, ok=True)
                                   exhausted → CopywriterResult(best, ok=False, violations)  → human gate
```

**Key idea:** Claude guarantees the *shape* (structured output); our deterministic
`validate_read` + the vendored lint guarantee *correctness*; the loop closes the gap.

---

## 3. Structured output

Claude emits the read via `client.messages.parse(output_format=ReadModel, ...)` — a
**Pydantic mirror** of the `Read` dataclasses (`model_config = ConfigDict(extra="forbid")`
→ `additionalProperties: false`). The schema is nested objects + arrays of
`{value, display, pointer}` atoms — fully within structured-output limits (no recursion, no
numeric/length constraints). Convert back with `read_from_dict(model.model_dump())` so the
rest of the pipeline sees the same `Read` dataclass. Shape is guaranteed by the API; the
schema mirror must stay in sync with `read.py` (a round-trip test enforces this).

---

## 4. The prompt (two parts, cache-split)

**System prompt (fixed, one `cache_control` breakpoint at its end):**
- Role + goal: produce a structured read of the market from the facts file, auction-market lens.
- **The full lexicon** (`docs/LEXICON.md`) — the only permitted domain vocabulary; a concept
  not in it → flag, never improvise.
- **The tight recipe** (Vincent's decision): each block's job + order — verdict = who holds
  the edge + evidence + invalidation level; story ¶1 = the new event first, ¶2 = the map;
  each level = trigger + causal chain + inline guardrail.
- **The voice rubric** (`docs/voice-rubric.md`) — distilled sentence-craft from professional
  research desks — plus **1–2 short craft-anchor excerpts**, labeled *"emulate the
  sentence-craft and economy; vocabulary and rules still come from the lexicon."*
- **The read schema + provenance rules**: every number is an atom `{value, display,
  pointer}`; the pointer must resolve in the facts file and value-match; every prose number
  must be a declared atom; descriptive — no bias, no prediction.
- **1–2 few-shot `state → read` exemplars** (the elevated gold standard — see §5).

**User prompt (per-run, after the cache breakpoint):**
- The `state.json`.
- **A flattened pointer index** — every valid dotted path in the state → its value
  (provenance aid: the model selects pointers from a known list instead of guessing paths).
- The run directive: asset = BTC, cadence = daily-pre-asia, lens = auction-market.

**Repair turns** append the validator + lint violations verbatim: *"Revise the read to fix
these; keep everything else."* The cached system prefix is reused on every attempt; only the
violations accumulate.

---

## 5. Voice pipeline & the gold standard

**Decision (Vincent):** BTCEdge briefs are **not** the voice bar (lint-clean but oddly
worded), and retail crypto-Twitter is the anti-pattern (biased, predictive, off-lexicon).
The voice bar is **professional research-desk writing** — Deribit Insights, Kaiko, Glassnode,
Amberdata (public; fetched directly; already the `LEXICON.md §10` corpus).

**How professional writing enters — never as literal few-shot** (raw notes use off-lexicon
vocabulary and forward-looking calls; imitating them fights the lint). Two roles instead:
1. **Craft anchor** — 1–2 short excerpts in the system prompt, emulate-the-craft-only.
2. **Calibration** — read a handful of pieces to distill `docs/voice-rubric.md` and set the
   prose bar. (Note from source review: desks mix registers — curate the *disciplined
   analytics* pieces at the sentence level, not sensational headlines.)

**The literal few-shot exemplars are in-house and in-format**, authored to that professional
bar: **elevated gold-standard `state → read` pairs** — same facts/atoms/structure as a real
state, prose upgraded to research-desk quality, lint-clean, correct vocabulary.

**Golden-read handling (avoids breaking the read-schema spike):** the existing
`tests/fixtures/2026-07-16-1228Z-read.json` stays untouched (it is the *schema/lint* fixture,
and the spike's snapshot/coverage tests pin its exact prose). The elevated exemplar is a
**new artifact** under `exemplars/` — same atoms, elevated prose — used as the few-shot and
as the judge's target. Schema fixture and voice exemplar are deliberately separate files.

---

## 6. LLM-judge eval harness

`judge_read(candidate: Read, golden: Read, *, client, model) -> JudgeVerdict` — Opus scores
a candidate against the elevated gold standard on three axes via structured output:
**accuracy**, **recipe-adherence**, **voice/craft** (1–5 each + notes). A dev script runs the
copywriter over the fixture states, judges each, and prints a scorecard — the fast loop for
prompt iteration. Vincent's Worth-reading/Trust ratings (via the shipped `rating.py`) are the
ground-truth gate at checkpoints; the judge accelerates iteration between gates. This is the
"measurable quality" lever from PRD §4.

---

## 7. Model, caching, cost

- **Model:** `claude-opus-4-8`, adaptive thinking (`{type: "adaptive"}`), `effort: "high"`.
  Quality-first; Fable 5 is overkill here (adds refusal handling for no gain at this task).
- **Caching:** the large fixed system prompt (lexicon + recipe + rubric + anchors + schema +
  few-shot — well over the 4096-token Opus minimum) gets one `cache_control` breakpoint; the
  per-run state, pointer index, and accumulating repair turns sit after it. Every retry within
  a run reads the cached prefix. Verify with `usage.cache_read_input_tokens`.
- **Cost:** daily volume ⇒ negligible even with retries. No batching needed.

---

## 8. Module structure

New runtime dependencies (copywriter only — the core read/validate/render/lint stay
stdlib): **`anthropic`** and **`pydantic`**, added to `pyproject.toml`.

```
src/openinterests/
  read_model.py        # Pydantic mirror of the Read dataclasses + to/from Read conversion
  pointer_index.py     # flatten_state(state) -> dict[dotted_path, value]  (provenance aid)
  prompt.py            # build_system_prompt(...) + build_user_prompt(state) + repair message
  copywriter.py        # generate_read(state, *, client, ...) -> CopywriterResult; self-repair loop
  judge.py             # judge_read(candidate, golden, *, client) -> JudgeVerdict
docs/
  voice-rubric.md      # distilled craft + sourced craft-anchor excerpts
exemplars/
  BTC-auction-2026-07-16-1228Z.read.json   # elevated gold standard (few-shot + judge target)
scripts/
  eval_copywriter.py   # dev harness: run over fixtures → judge → scorecard (not a test)
tests/
  test_read_model.py test_pointer_index.py test_prompt.py
  test_copywriter.py   # mock client: repair-then-succeed, exhaustion-fallback
  test_judge.py        # mock client: verdict parsing/thresholds
  test_copywriter_live.py  # opt-in, marked, needs ANTHROPIC_API_KEY — excluded by default
```

---

## 9. Testing a non-deterministic component

Mock the API boundary — deterministic parts get real tests, the stochastic part gets a stub:

| Test | Approach |
|---|---|
| `read_model` round-trip | `Read → ReadModel → Read` equals original; schema mirrors `read.py` |
| `pointer_index` | flattener handles nested dicts + list indices; every path resolves |
| `prompt` assembly | system/user/repair messages built correctly; cache breakpoint placed once |
| **copywriter loop** | **mock client**: scripted *invalid → valid* asserts repair + `ok=True`; *always-invalid* asserts fallback (`ok=False` + violations, no crash) |
| judge | mock client returns a verdict payload; parsing + thresholds asserted |
| live smoke | opt-in (`ANTHROPIC_API_KEY`), generates from a fixture state, asserts validate+lint pass — **excluded from the default suite** (non-deterministic, costs money) |

The self-repair loop is thus fully tested without ever calling the real API; the live test
exists to catch real-world drift on demand.

---

## 10. Design decisions log

| Decision | Choice | Rationale |
|---|---|---|
| Structured output | **`messages.parse` + Pydantic mirror** | Guarantees shape; validate+lint guarantee correctness |
| Self-repair | **Code-controlled loop, not tool-runner** | We own validate+lint; the model only revises |
| Max attempts / fallback | **3, then surface to human** | Never ship unvalidated; the approval gate shows violations |
| Recipe latitude | **Tight recipe** | Reproducible, golden-close, least AI-drift |
| Voice source | **Professional desks (Deribit/Kaiko/Glassnode/Amberdata)** | Bar for craft; retail CT and BTCEdge prose rejected |
| Pro writing usage | **Craft anchor + calibration, NOT few-shot** | Raw notes carry off-lexicon vocab + predictions |
| Few-shot exemplars | **In-house elevated `state→read` pairs** | In-format, lint-clean, pro-prose; a new `exemplars/` artifact |
| Golden read | **Elevate as a separate file; leave the schema fixture** | Don't break the read-schema spike's snapshot/coverage tests |
| Provenance aid | **Flattened pointer index in the user prompt** | Model picks pointers from a known list |
| Quality eval | **LLM-judge vs gold + Vincent's rating gate** | Fast iteration + ground-truth; the measurable-quality lever |
| Model | **Opus 4.8, adaptive thinking, effort high** | Quality-first, low volume |
| Testing | **Mock the API boundary; opt-in live smoke** | Deterministic tests for a stochastic component |
| Meta fields provenance | **Outside atom-provenance system** | Meta (`datetime_display`, `frame_note`, `lexicon_version`, `state_path`) carry display/version strings, governed by lint skip-list; lint invoked with real `state_path` arg, never `meta.state_path`, so wrong meta cannot corrupt gating |

---

*End of design — OpenInterests trader copywriter.*
