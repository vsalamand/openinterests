# OpenInterests — `read` Schema & Reproduction Spike — Design

**Date:** 2026-07-17
**Status:** Approved design — ready for implementation planning
**Spec (requirements):** [PRD v0.3](../../../PRD.md) — requirements, users, metrics, and scope are settled there; this document is the **architecture** for the first build only.

---

## 1. Purpose & Scope

This design covers the **first build**: a deterministic spike that proves the core
architectural bet before any LLM or multi-channel work.

**In scope (PRD Stories 1 + 3, plus the orthogonal Story 7):**
- Define the format-free **`read`** schema.
- A **long-form renderer** that turns a `read` into a full brief.
- Prove a **hand-authored `read` reproduces a real, lint-passing brief** (Jul-16 12:28Z).
- The **read rating** capture (Story 7) — an independent unit, no interaction with the read.

**Explicitly OUT of scope (later builds, each its own spec → plan):**
- The **copywriter** (LLM: `state → read`). The spike hand-authors the read instead.
- The **X / thread renderer** and any channel beyond long-form.
- The **data adapters** (`sources → state.json`). The spike consumes an existing state.
- **Lens** and **cadence** as live settings (auction-market + daily are hardcoded here).

**The central bet being tested:** a single format-free `read` can carry a hand-quality
brief with full number provenance, and a *deterministic* renderer can reproduce that brief
so the output passes the existing blocking lint unchanged.

---

## 2. Architecture

```
state.json  ──►  copywriter (LLM)  ──►  read.json  ──►  long-form renderer  ──►  brief.md  ──►  output lint ✓
(facts)          [OUT of the spike]      (hybrid)          (deterministic)                       (reused, unchanged)
```

Three isolated units, each understandable and testable on its own:

| Unit | Responsibility | Depends on | Deterministic? |
|---|---|---|---|
| `read` schema + validator | Define the read; check it against the state (provenance) | the state | yes |
| long-form renderer | `read → markdown brief`; pure layout, no language generation | the read only | yes |
| output lint (vendored) | Block a brief that violates discipline | brief + state + lexicon | yes |

The **copywriter (`state → read`) is an LLM and is not in this spike.** For the spike the
`read` is a **hand-authored "golden read"** transcribed from the real Jul-16 12:28Z brief.
This keeps the spike deterministic: we prove the *schema is expressive enough* and the
*renderer + lint work* — the LLM is proven separately, later, against this same schema.

---

## 3. The hybrid `read`

Every content block carries **finished prose** *and* the **atoms** (numbers) behind it.
This is what makes long-form rendering a deterministic template while keeping every number
machine-traceable.

### 3.1 Atom — one number bound to its exact origin

```json
{ "value": 64100, "display": "64,100", "pointer": "structure.vp_week.poc" }
```

- `value` — the numeric value.
- `display` — how it is written in prose (drives the half-unit rounding precision).
- `pointer` — a dotted path into the state (`structure.vp_week.poc`), array indices allowed
  (`structure.last_4h_closes.0`).

### 3.2 Prose block — a sentence/paragraph plus its atoms

```json
{ "prose": "The auction balanced on the weekly point of control at 64,100.",
  "atoms": [ { "value": 64100, "display": "64,100", "pointer": "structure.vp_week.poc" } ] }
```

### 3.3 Full read shape

```
meta      { asset, timestamp, lens, cadence, state_path,
            lexicon_version, datetime_display, frame_note }
validity  { snapshot, horizon, spot_display }        # factual display lines for the sub-header
bias      "Balance into the print, map unchanged"     # the hero line (string)
verdict   { prose, atoms[] }                          # the bold intro paragraph
story     [ { prose, atoms[] }, … ]                   # narrative paragraphs (≥2)
levels    [ { direction,                              # "up" | "down"
              trigger:Atom, distance_pct:Atom, spot_ref:Atom,
              prose_chain,                             # the causal-chain sentence(s)
              guardrail,                               # the italic inline note
              atoms[] },                               # any additional numbers in prose_chain
            … ]                                        # ≥1 "up" and ≥1 "down"
visuals   [ { kind, source:[pointers], caption } ]    # specs only; not rendered as data (Story 4 seed)
```

**Claims are represented implicitly:** a prose block's `atoms` *are* its supporting facts, so
PRD Story 1's "each claim tied to its fact" is satisfied without a separate `claims` list
(YAGNI).

**Format-free:** the read contains no markdown, no layout, no channel assumptions — only
labeled content blocks. Each renderer arranges them its own way.

---

## 4. Provenance & reconciliation rules

The read validator enforces three rules and returns a list of violation strings (empty = ok):

1. **Pointer resolves** — every atom's `pointer` must resolve to a value in the state.
2. **Value matches** — the resolved state value must equal the atom's `value` under the
   **same half-unit rounding rule the lint uses** (reused from the vendored lint, not
   reimplemented): a value matches if the state number is within half a unit of the atom's
   `display` precision (decimals if present, else trailing zeros).
3. **Reconciliation** — every number appearing in a block's `prose`/`prose_chain` must be
   declared as one of that block's `atoms`. No untraced number may hide in prose.

Together these give **exact provenance for every number in the read** — stronger than the
regex output lint, which only checks presence somewhere in the state.

Times, dates, durations, and version/multiplier tokens are not atoms and are skipped by the
same skip-patterns the lint already uses (e.g. `12:30`, `08:00 UTC`, `24h`, `7d`, `2026`).

---

## 5. Three validation layers (defense in depth)

1. **Read validator** (`validate.py`) — §4 rules on `read` + `state`. Structural checks too:
   required fields; ≥2 story blocks; ≥1 `up` and ≥1 `down` level; each level has
   `prose_chain` + `guardrail`.
2. **Output lint** (`scripts/brief_lint.py`, vendored **unchanged**) — run on the rendered
   brief vs state → must `PASS`. Backstops bans, predictive/first-person, out-of-lexicon
   acronyms, temporal referents, bare "close", footer, and number-in-state.
3. **Coverage test** — Story 3's reproduction proof *and* its gap mechanism: assert every
   salient element of the original brief (each level trigger `display`, every state-number
   that appears in the original body, each section header) is present in the rendered
   output. **Anything in the original with no home in the schema is recorded in the
   `Schema gaps` list (§9).** That is how "info the read can't express → logged as a schema
   requirement" is operationalized.

**Blocking behavior:** the pipeline runs validator → render → output lint. If any layer
reports violations, it prints them and does **not** mark the brief ready — mirroring the
lint's existing blocking discipline.

---

## 6. Determinism

The spike is fully reproducible because nothing in it is stochastic:
- the **golden read is a committed fixture** (no LLM at build/test time),
- the **renderer is a pure function** of the read (no clock, no randomness, no I/O beyond
  its input),
- validator, pointer resolution, and lint are deterministic.

`pytest` therefore yields byte-identical output on every run, and a golden-output snapshot
test is meaningful. The LLM copywriter's non-determinism is quarantined outside the spike.

---

## 7. Module structure

New project at `/Users/vsalamand/Claude/openinterests`, Python (matching the prototype),
standard-library only at runtime, `pytest` for tests.

```
openinterests/
  pyproject.toml                 # project + pytest config; no runtime deps
  scripts/brief_lint.py          # VENDORED from BTCEdge, unchanged
  docs/LEXICON.md                # VENDORED from BTCEdge (lint needs it at ../docs/)
  src/openinterests/
    __init__.py
    read.py                      # dataclasses (Read, Meta, Validity, Level, Atom, VisualSpec) + load/dump
    pointers.py                  # resolve_pointer(state, "a.b.0"); matches(display, state_value) [reuses lint rounding]
    validate.py                  # structural + provenance + reconciliation → list[str]
    renderers/
      __init__.py
      long_form.py               # render_long_form(read) -> str   (pure)
    rating.py                    # Story 7 — CLI prompt → data/ratings.jsonl (independent)
    __main__.py                  # `python -m openinterests render <read.json> --state <state.json> --out <brief.md>`: validate→render→lint→rate
  tests/
    fixtures/
      2026-07-16-1228Z-state.json        # copied from BTCEdge
      2026-07-16-1228Z-original-brief.md # copied from BTCEdge (coverage reference)
      2026-07-16-1228Z-read.json         # the hand-authored golden read
    test_read_schema.py · test_pointers.py · test_validate.py
    test_long_form_renderer.py · test_lint_integration.py · test_coverage.py
    test_rating.py · test_cli.py
  data/
    ratings.jsonl                # created at runtime
```

Vendoring note: `brief_lint.py` computes its lexicon path as `../docs/LEXICON.md` relative
to `scripts/`. Placing it at `openinterests/scripts/brief_lint.py` with
`openinterests/docs/LEXICON.md` preserves that assumption, so the lint runs **unchanged**
as `python3 scripts/brief_lint.py <brief> --state <state>` from the project root.

---

## 8. Testing strategy

| Test | Proves |
|---|---|
| `test_read_schema` | `read.json` round-trips (dict ↔ dataclasses) |
| `test_pointers` | `resolve_pointer` handles nested keys + array indices; `matches` applies the half-unit rule (match, mismatch, wrong-field) |
| `test_validate` | good read passes; a **mislabeled** atom (real value, wrong pointer) fails; an **undeclared** prose number fails; missing up/down level fails |
| `test_long_form_renderer` | rendered brief has all required sections; golden-output snapshot is stable |
| `test_lint_integration` | the rendered golden brief **PASSes** `brief_lint.py` vs the state (subprocess, exit 0) — discipline preserved end-to-end |
| `test_coverage` | every salient element of the original brief appears in the rendered output; gaps recorded (§9) |
| `test_rating` | prompts capture Worth-reading/Trust/Held-up; append to `ratings.jsonl`; rolling summary computes % at target |
| `test_cli` | `render` validates → renders → lints → prompts (skippable) → writes brief + appends rating |

TDD throughout: failing test first, minimal code, green, commit.

---

## 9. Schema gaps (living list)

Populated during the build when the original brief contains something the schema can't yet
express. Each entry: *what the brief had* → *proposed schema change*.

- **Schema expressiveness:** none found. The coverage test (Task 8) confirmed the rendered
  brief reproduces every number and section of the reference brief — zero gaps.

**Validation-coverage follow-up (from the final whole-branch review — next plan, not a
schema-expressiveness gap):** `validate_read` is not yet a true superset of the vendored
lint. The renderer emits `bias`, `validity.*` (e.g. `spot_display` carries a price), and
each level's `guardrail` into the *linted body*, but `validate_reconciliation` only covers
`verdict`/`story`/`prose_chain`. A number typed into those fields today passes
`validate_read` and is caught only by the vendored lint (which the CLI does re-run, so
nothing unsafe ships). Fix when the schema is next extended: give those fields atoms (or
reconcile them) so `validate_read` alone implies a lint pass. *(Provenance's display-vs-
state gap — the sibling half of this finding — was already fixed on the spike branch in
commit `2eac8b4`.)*

---

## 10. Design decisions log

| Decision | Choice | Rationale |
|---|---|---|
| Read granularity | **Hybrid: atoms + canonical prose** | Deterministic long-form render + machine-traceable numbers; short-form can recompose later |
| Number tracing | **Pointer resolves AND value-matches** | Exact provenance; catches real-but-mislabeled numbers |
| Copywriter (LLM) | **Out of the spike** | Quarantine non-determinism; prove schema/renderer/lint first |
| Long-form renderer | **Pure template** | Determinism + snapshot-testability |
| Claims list | **Dropped; atoms are the evidence** | YAGNI — per-block atoms already encode claim→fact |
| Lint | **Vendored unchanged** | Proven; reuse over rewrite; zero drift from the prototype |
| Rating (Story 7) | **Independent module** | Orthogonal to the read; no coupling |

---

*End of design — OpenInterests read-schema spike.*
