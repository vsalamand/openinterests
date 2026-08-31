# Bias Discipline (Bias Check + Frame Reasoning) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a provenance-traced `bias_check: list[Block]` (≥2 counter-arguments) to the read plus `Meta.dominant_block`/`Meta.promotion_check` frame-reasoning strings, and thread them through schema, validation, prompt, renderer, and the exemplar/snapshot fixtures.

**Architecture:** `bias_check` blocks are `Block` (prose + atoms) exactly like `story`, so the existing provenance/reconciliation machinery covers them by adding them to `_iter_atoms`/`_iter_blocks`. `dominant_block`/`promotion_check` are two plain `str` fields on `Meta` (mirrors the dataclass ↔ Pydantic pair in `read.py`/`read_model.py`). The renderer emits a `### Bias check` section in the linted body (numbers trace) and a `**Frame.**` line placed *after* the `### Under the hood` marker so acronyms in the frame reasoning are never linted.

**Tech Stack:** Python ≥3.9, dataclasses, Pydantic v2, pytest. No new dependencies.

**Branch:** `bias-discipline` off `main`.

## Global Constraints

Copied verbatim from the approved design (`docs/superpowers/specs/2026-07-22-bias-discipline.md`) — every task's requirements implicitly include these:

- `bias_check` blocks are provenance-traced EXACTLY like `story` blocks: atoms must resolve and value-match against the state; every number in the prose must be a declared atom of that same block (reconciliation).
- Descriptive only — no predictions, no first person. Counter-arguments state what COULD flip the edge, factually, never "will".
- **No lexicon change, no version bump.** "bias check", "counter-argument", "dominant", "promotion" are plain English; verify none trips the acronym/BAN lint in `scripts/brief_lint.py`.
- The read-schema snapshot fixture (`tests/fixtures/2026-07-16-1228Z-read.json`) must remain a VALID read — it carries the new fields.
- Author real, traceable counter-arguments for the exemplar (2–3), each referencing state facts already present in `tests/fixtures/2026-07-16-1228Z-state.json` so atoms resolve.
- Day-over-day verdict tracking (`verdict_yesterday`) is OUT of scope (deferred — needs a persisted read-history store).
- TDD, frequent commits.
- **Placement constraint (hard):** The `**Frame.**` line (dominant_block + promotion_check) MUST render AFTER the `### Under the hood` heading. `brief_lint.py` lints only the body (`content.split("Under the hood")[0]`); frame reasoning may legitimately contain acronyms (IV, GEX, POC), which would fail the body acronym check if placed before the marker.

**Reference — state facts available as pointers** (from `tests/fixtures/2026-07-16-1228Z-state.json`, used by the authored counter-arguments):

| pointer | state value | display used |
|---|---|---|
| `perps.funding_8h_pct` | 0.0044 | `0.0044` |
| `perps.funding_8h_pct_hl` | 0.0012 | `0.0012` |
| `options.skew_7d_pts` | 2.9 | `2.9` |
| `structure.vp_week.poc` | 64100 | `64,100` |
| `levels.bear_trigger_usd` | 63700 | `63,700` |
| `structure.day_low` | 63843 | `63,843` |
| `perps.oi_d24h_pct` | -3.1 | `3.1` |
| `levels.bull_trigger_usd` | 65450 | `65,450` |
| `options.iv_front_pct` | 37.4 | `37.4` |
| `options.iv_30d_pct` | 34.3 | `34.3` |
| `derived.breakeven_display_pct` | 2.0 | `2.0` |

Tokens `25d`, `7-day`, `8h`, `24h`, `30-day` are masked by both `pointers.prose_number_tokens` (reconciliation) and `brief_lint.body_numbers` (lint), so they need no atoms.

---

## Task 1: Schema parity — `read.py` + `read_model.py` gain the fields

`read.py` and `read_model.py` are mirrors and must move together (round-trip parity is asserted by `test_read_model`). Making `Meta.dominant_block`/`promotion_check` required forces every meta-carrying dict/fixture updated in lockstep, so this task also patches the two JSON fixtures' `meta` and the two inline test dicts. `bias_check` gets its dataclass/Pydantic plumbing here (default `[]`); its *content* is authored in Task 2 (where the `>= 2` rule bites).

**Files:**
- Modify: `src/openinterests/read.py` (Meta dataclass, Read dataclass, `read_from_dict`)
- Modify: `src/openinterests/read_model.py` (`MetaModel`, `ReadModel`)
- Modify: `tests/fixtures/2026-07-16-1228Z-read.json` (`meta` block only, this task)
- Modify: `exemplars/BTC-auction-2026-07-16-1228Z.read.json` (`meta` block only, this task)
- Test: `tests/test_read_schema.py` (update `MINIMAL`, add assertions)
- Test: `tests/test_read_model.py` (unchanged assertions, must stay green)

**Interfaces:**
- Consumes: nothing (first task).
- Produces:
  - `Meta` dataclass now has, after `frame_note`: `dominant_block: str`, `promotion_check: str`.
  - `Read` dataclass now has `bias_check: list = field(default_factory=list)  # list[Block]`.
  - `read_from_dict(d)` populates `bias_check=[_block(b) for b in d.get("bias_check", [])]`.
  - `MetaModel` has `dominant_block: str`, `promotion_check: str`; `ReadModel` has `bias_check: list[BlockModel] = []`.

- [ ] **Step 1: Write/adjust the failing round-trip test**

In `tests/test_read_schema.py`, update `MINIMAL` so `meta` carries the two new fields and add `bias_check`, then assert the new attributes round-trip. Replace the `meta` dict and add `"bias_check": []`, and extend `test_round_trip_dict`:

```python
MINIMAL = {
    "meta": {
        "asset": "BTC", "timestamp": "2026-07-16T12:28Z", "lens": "auction-market",
        "cadence": "daily-pre-asia", "state_path": "data/x-state.json",
        "lexicon_version": "0.5", "datetime_display": "Jul 16, 2026, 12:28 UTC",
        "frame_note": "AMT frame",
        "dominant_block": "Auction-market holds today.",
        "promotion_check": "Options promotes on an IV inversion.",
    },
    "bias": "Balance into the print",
    "validity": {"snapshot": "S.", "horizon": "H.", "spot_display": "Spot $64,146."},
    "verdict": {"prose": "V at 64,100.",
                "atoms": [{"value": 64100, "display": "64,100", "pointer": "structure.vp_week.poc"}]},
    "bias_check": [],
    "story": [{"prose": "P1.", "atoms": []}, {"prose": "P2.", "atoms": []}],
    "levels": [{
        "direction": "up",
        "trigger": {"value": 65450, "display": "65,450", "pointer": "levels.bull_trigger_usd"},
        "distance_pct": {"value": 2.0, "display": "2.0", "pointer": "derived.dist_up_pct"},
        "spot_ref": {"value": 64146, "display": "64,146", "pointer": "structure.spot_usd"},
        "prose_chain": "chain", "guardrail": "guard", "atoms": [],
    }],
    "visuals": [{"kind": "structure-levels", "source": ["structure.spot_usd"], "caption": "c"}],
}


def test_round_trip_dict():
    read = read_from_dict(MINIMAL)
    assert isinstance(read, Read)
    assert read.verdict.atoms[0] == Atom(64100, "64,100", "structure.vp_week.poc")
    assert read.levels[0].trigger.value == 65450
    assert read.meta.dominant_block == "Auction-market holds today."
    assert read.meta.promotion_check == "Options promotes on an IV inversion."
    assert read.bias_check == []
    assert read_to_dict(read) == MINIMAL
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `python -m pytest tests/test_read_schema.py::test_round_trip_dict -v`
Expected: FAIL — `TypeError: __init__() got an unexpected keyword argument 'dominant_block'` (Meta has no such field yet), or `AssertionError` on the `read_to_dict == MINIMAL` compare (asdict lacks `bias_check`).

- [ ] **Step 3: Add the fields to the `Meta` and `Read` dataclasses**

In `src/openinterests/read.py`, extend `Meta` (add the two fields after `frame_note`):

```python
@dataclass
class Meta:
    asset: str
    timestamp: str
    lens: str
    cadence: str
    state_path: str
    lexicon_version: str
    datetime_display: str
    frame_note: str
    dominant_block: str
    promotion_check: str
```

Extend `Read` (add `bias_check` after `verdict`):

```python
@dataclass
class Read:
    meta: Meta
    bias: str
    validity: Validity
    verdict: Block
    bias_check: list = field(default_factory=list)  # list[Block]
    story: list = field(default_factory=list)   # list[Block]
    levels: list = field(default_factory=list)  # list[Level]
    visuals: list = field(default_factory=list)  # list[VisualSpec]
```

In `read_from_dict`, add `bias_check` parsing (insert after the `verdict=` line):

```python
def read_from_dict(d: dict) -> Read:
    return Read(
        meta=Meta(**d["meta"]),
        bias=d["bias"],
        validity=Validity(**d["validity"]),
        verdict=_block(d["verdict"]),
        bias_check=[_block(b) for b in d.get("bias_check", [])],
        story=[_block(b) for b in d.get("story", [])],
        levels=[_level(l) for l in d.get("levels", [])],
        visuals=[VisualSpec(kind=v["kind"], source=list(v.get("source", [])),
                            caption=v.get("caption", "")) for v in d.get("visuals", [])],
    )
```

`read_to_dict` (`asdict(read)`) needs no change — it picks up the new fields automatically.

- [ ] **Step 4: Add the fields to the Pydantic mirror**

In `src/openinterests/read_model.py`, extend `MetaModel` (after `frame_note`):

```python
class MetaModel(_Base):
    asset: str
    timestamp: str
    lens: str
    cadence: str
    state_path: str
    lexicon_version: str
    datetime_display: str
    frame_note: str
    dominant_block: str
    promotion_check: str
```

Extend `ReadModel` (add `bias_check` after `verdict`):

```python
class ReadModel(_Base):
    meta: MetaModel
    bias: str
    validity: ValidityModel
    verdict: BlockModel
    bias_check: list[BlockModel] = []
    story: list[BlockModel] = []
    levels: list[LevelModel] = []
    visuals: list[VisualSpecModel] = []
```

`read_from_model`/`read_to_model` are generic (`model_dump()` / `**read_to_dict(read)`) — no change.

- [ ] **Step 5: Add the two meta fields to both JSON fixtures**

In `tests/fixtures/2026-07-16-1228Z-read.json`, change the `meta` block's trailing `frame_note` line so the block ends:

```json
    "datetime_display": "Jul 16, 2026, 12:28 UTC (8:28am ET)",
    "frame_note": "AMT frame",
    "dominant_block": "Auction-market holds: balance at the weekly POC into the print.",
    "promotion_check": "Options promotes on an IV inversion or a negative gamma flip."
```

In `exemplars/BTC-auction-2026-07-16-1228Z.read.json`, make the identical `meta` edit:

```json
    "datetime_display": "Jul 16, 2026, 12:28 UTC (8:28am ET)",
    "frame_note": "AMT frame",
    "dominant_block": "Auction-market holds the read: price is balancing at the weekly point of control at 64,100 and structure dominates flow into the print.",
    "promotion_check": "Options promotes a different frame if front implied vol inverts through the 30-day or dealer gamma flips negative; macro promotes if the tape re-correlates to the NQ session."
```

(These strings render only after `### Under the hood`, so the acronyms/numbers they contain are never linted.)

- [ ] **Step 6: Run the schema + model tests to verify they pass**

Run: `python -m pytest tests/test_read_schema.py tests/test_read_model.py -v`
Expected: PASS (round-trip carries the new fields; `ReadModel(**DICT)` accepts the fixture's new `meta` fields under `extra="forbid"`).

- [ ] **Step 7: Run the full suite to confirm nothing else broke**

Run: `python -m pytest -q`
Expected: PASS. (All fixture-loading tests now find the required `meta` fields; `bias_check` defaults to `[]` and no validation rule enforces it yet.)

- [ ] **Step 8: Commit**

```bash
git add src/openinterests/read.py src/openinterests/read_model.py \
        tests/test_read_schema.py tests/fixtures/2026-07-16-1228Z-read.json \
        exemplars/BTC-auction-2026-07-16-1228Z.read.json
git commit -m "feat: add bias_check + Meta.dominant_block/promotion_check to read schema"
```

---

## Task 2: Validation — require ≥2 bias_check; provenance + reconciliation cover them

Adds the `>= 2` structure rule and folds `bias_check` blocks into `_iter_atoms`/`_iter_blocks`. Because the new rule and the atom coverage would otherwise fail every already-valid read, this task also authors the real counter-argument blocks into the golden fixture, the exemplar, and the `GOOD` inline dict — keeping `test_good_read_passes`, `test_golden_read_is_valid`, and `test_elevated_*` green.

**Files:**
- Modify: `src/openinterests/validate.py` (`_iter_atoms`, `_iter_blocks`, `validate_structure`)
- Modify: `tests/test_validate.py` (`GOOD` dict + 3 new tests)
- Modify: `tests/fixtures/2026-07-16-1228Z-read.json` (add `bias_check`)
- Modify: `exemplars/BTC-auction-2026-07-16-1228Z.read.json` (add `bias_check`)
- Test: `tests/test_validate.py`, `tests/test_elevated_exemplar.py` (must stay green)

**Interfaces:**
- Consumes: `Read.bias_check` (list of `Block`), `read_from_dict` from Task 1.
- Produces:
  - `_iter_atoms(read)` yields `bias_check` block atoms (after verdict, before story or anywhere among them — order is irrelevant to callers).
  - `_iter_blocks(read)` yields `("bias_check[i]", block.prose, block.atoms)` entries.
  - `validate_structure` appends `f"[structure] bias_check has {n} block(s), need >= 2"` when `len(read.bias_check) < 2`.

- [ ] **Step 1: Write the failing validation tests**

In `tests/test_validate.py`, first give the `GOOD` dict two valid `bias_check` blocks (so it stays valid once the rule lands). Add this key to `GOOD` (e.g. right after `"verdict": {...},`):

```python
    "bias_check": [
        {"prose": "Bear case: funding still reads rich at 0.0044% per 8h.",
         "atoms": [{"value": 0.0044, "display": "0.0044", "pointer": "perps.funding_8h_pct"}]},
        {"prose": "Bull case: the dip to 63,843 held above the trigger.",
         "atoms": [{"value": 63843, "display": "63,843", "pointer": "structure.day_low"}]},
    ],
```

Then add three new tests:

```python
def test_too_few_bias_check_fails_structure():
    d = copy.deepcopy(GOOD)
    d["bias_check"] = [d["bias_check"][0]]  # only one
    errs = validate_structure(read_from_dict(d))
    assert any("bias_check" in e and ">= 2" in e for e in errs)


def test_bias_check_atom_unresolvable_fails_provenance():
    d = copy.deepcopy(GOOD)
    d["bias_check"][0]["atoms"][0]["pointer"] = "perps.does_not_exist"
    errs = validate_provenance(read_from_dict(d), STATE)
    assert any("does not resolve" in e for e in errs)


def test_untraced_number_in_counter_argument_fails_reconciliation():
    d = copy.deepcopy(GOOD)
    # 0.0012 appears in prose but is not a declared atom of this block
    d["bias_check"][0]["prose"] = "Bear case: funding 0.0044% vs 0.0012% on the venue."
    errs = validate_reconciliation(read_from_dict(d))
    assert any("0.0012" in e and "bias_check[0]" in e for e in errs)
```

- [ ] **Step 2: Run the new tests to verify they fail**

Run: `python -m pytest tests/test_validate.py::test_too_few_bias_check_fails_structure tests/test_validate.py::test_bias_check_atom_unresolvable_fails_provenance tests/test_validate.py::test_untraced_number_in_counter_argument_fails_reconciliation -v`
Expected: FAIL — no `>= 2` rule yet; `bias_check` atoms/prose are not iterated so provenance/reconciliation find nothing.

- [ ] **Step 3: Thread `bias_check` into the validator**

In `src/openinterests/validate.py`, add `bias_check` to both iterators and add the structure rule:

```python
def _iter_atoms(read: Read):
    for a in read.verdict.atoms:
        yield a
    for b in read.bias_check:
        for a in b.atoms:
            yield a
    for b in read.story:
        for a in b.atoms:
            yield a
    for l in read.levels:
        for a in _level_atoms(l):
            yield a


def _iter_blocks(read: Read):
    yield "verdict", read.verdict.prose, read.verdict.atoms
    for i, b in enumerate(read.bias_check):
        yield f"bias_check[{i}]", b.prose, b.atoms
    for i, b in enumerate(read.story):
        yield f"story[{i}]", b.prose, b.atoms
    for i, l in enumerate(read.levels):
        yield f"level[{i}]", l.prose_chain, _level_atoms(l)
```

In `validate_structure`, add the rule (after the `story` check):

```python
    if len(read.bias_check) < 2:
        v.append(f"[structure] bias_check has {len(read.bias_check)} block(s), need >= 2")
```

- [ ] **Step 4: Run the new tests to verify they pass**

Run: `python -m pytest tests/test_validate.py -v`
Expected: PASS for the three new tests AND `test_good_read_passes` (GOOD now has 2 valid bias_check blocks). `test_golden_read_is_valid` will FAIL until Step 5 (fixture has no bias_check yet).

- [ ] **Step 5: Author `bias_check` into the golden fixture and the exemplar**

In `tests/fixtures/2026-07-16-1228Z-read.json`, add a `bias_check` array immediately after the `"verdict": { ... },` block (before `"story"`). Two blocks (bear, bull):

```json
  "bias_check": [
    {
      "prose": "The bear case: centralized funding still reads rich at 0.0044% per 8h against 0.0012% on Hyperliquid, and the 25d skew is put-bid at +2.9 points on the 7-day — a rejection at the 64,100 point of control turns the 63,700 stops into the first domino.",
      "atoms": [
        {"value": 0.0044, "display": "0.0044", "pointer": "perps.funding_8h_pct"},
        {"value": 0.0012, "display": "0.0012", "pointer": "perps.funding_8h_pct_hl"},
        {"value": 2.9, "display": "2.9", "pointer": "options.skew_7d_pts"},
        {"value": 64100, "display": "64,100", "pointer": "structure.vp_week.poc"},
        {"value": 63700, "display": "63,700", "pointer": "levels.bear_trigger_usd"}
      ]
    },
    {
      "prose": "The bull case: the morning dip to 63,843 held above the 63,700 trigger and rotated straight back to value, and open interest trimmed 3.1% in 24h — leverage flushed, not built, leaving the 65,450 breakout the lighter path if the print surprises.",
      "atoms": [
        {"value": 63843, "display": "63,843", "pointer": "structure.day_low"},
        {"value": 63700, "display": "63,700", "pointer": "levels.bear_trigger_usd"},
        {"value": 3.1, "display": "3.1", "pointer": "perps.oi_d24h_pct"},
        {"value": 65450, "display": "65,450", "pointer": "levels.bull_trigger_usd"}
      ]
    }
  ],
```

In `exemplars/BTC-auction-2026-07-16-1228Z.read.json`, add a `bias_check` array in the same position — the same two blocks PLUS a third (vol):

```json
  "bias_check": [
    {
      "prose": "The bear case: centralized funding still reads rich at 0.0044% per 8h against 0.0012% on Hyperliquid, and the 25d skew is put-bid at +2.9 points on the 7-day — a rejection at the 64,100 point of control turns the 63,700 stops into the first domino.",
      "atoms": [
        {"value": 0.0044, "display": "0.0044", "pointer": "perps.funding_8h_pct"},
        {"value": 0.0012, "display": "0.0012", "pointer": "perps.funding_8h_pct_hl"},
        {"value": 2.9, "display": "2.9", "pointer": "options.skew_7d_pts"},
        {"value": 64100, "display": "64,100", "pointer": "structure.vp_week.poc"},
        {"value": 63700, "display": "63,700", "pointer": "levels.bear_trigger_usd"}
      ]
    },
    {
      "prose": "The bull case: the morning dip to 63,843 held above the 63,700 trigger and rotated straight back to value, and open interest trimmed 3.1% in 24h — leverage flushed, not built, leaving the 65,450 breakout the lighter path if the print surprises.",
      "atoms": [
        {"value": 63843, "display": "63,843", "pointer": "structure.day_low"},
        {"value": 63700, "display": "63,700", "pointer": "levels.bear_trigger_usd"},
        {"value": 3.1, "display": "3.1", "pointer": "perps.oi_d24h_pct"},
        {"value": 65450, "display": "65,450", "pointer": "levels.bull_trigger_usd"}
      ]
    },
    {
      "prose": "The vol case: front implied vol at 37.4% sits above the 34.3% 30-day, so the print is priced as an event — a resolution larger than the ±2.0% the surface already carries is squarely inside what options are paid for.",
      "atoms": [
        {"value": 37.4, "display": "37.4", "pointer": "options.iv_front_pct"},
        {"value": 34.3, "display": "34.3", "pointer": "options.iv_30d_pct"},
        {"value": 2.0, "display": "2.0", "pointer": "derived.breakeven_display_pct"}
      ]
    }
  ],
```

(Every atom resolves against `tests/fixtures/2026-07-16-1228Z-state.json`; every prose number is a declared atom; `25d`/`7-day`/`8h`/`24h`/`30-day` are masked and need no atom. `perps.oi_d24h_pct` holds `-3.1`; the `matches` helper compares absolute values, so display `3.1` traces.)

- [ ] **Step 6: Run validation + exemplar tests to verify they pass**

Run: `python -m pytest tests/test_validate.py tests/test_elevated_exemplar.py -v`
Expected: PASS. `test_golden_read_is_valid` and `test_elevated_preserves_atoms_and_passes_gates` now find ≥2 provenance-clean `bias_check` blocks. (`_atom_multiset` in `test_elevated_exemplar.py` ignores `bias_check`, so the subset-preservation check is unaffected.)

- [ ] **Step 7: Run the full suite**

Run: `python -m pytest -q`
Expected: PASS. (The renderer still ignores `bias_check`; `test_long_form_renderer`/`test_coverage` unchanged for now.)

- [ ] **Step 8: Commit**

```bash
git add src/openinterests/validate.py tests/test_validate.py \
        tests/fixtures/2026-07-16-1228Z-read.json \
        exemplars/BTC-auction-2026-07-16-1228Z.read.json
git commit -m "feat: validate bias_check (>=2, provenance + reconciliation)"
```

---

## Task 3: Prompt — RECIPE + SCHEMA_GUIDE teach the copywriter the new fields

**Files:**
- Modify: `src/openinterests/prompt.py` (`RECIPE`, `SCHEMA_GUIDE`)
- Test: `tests/test_prompt.py` (add assertions)

**Interfaces:**
- Consumes: nothing structural.
- Produces: `RECIPE` contains a `- bias_check:` line and a `- meta.dominant_block:` line; `SCHEMA_GUIDE`'s `Read{...}` line lists `bias_check:[Block]`.

- [ ] **Step 1: Write the failing prompt assertions**

Add to `tests/test_prompt.py`:

```python
def test_recipe_teaches_bias_check_and_frame_reasoning():
    assert "bias_check" in RECIPE
    assert "at least 2 counter-arguments" in RECIPE
    assert "meta.dominant_block" in RECIPE
    assert "meta.promotion_check" in RECIPE


def test_schema_guide_lists_bias_check_block():
    assert "bias_check:[Block]" in SCHEMA_GUIDE
```

- [ ] **Step 2: Run to verify they fail**

Run: `python -m pytest tests/test_prompt.py::test_recipe_teaches_bias_check_and_frame_reasoning tests/test_prompt.py::test_schema_guide_lists_bias_check_block -v`
Expected: FAIL — strings absent.

- [ ] **Step 3: Add the RECIPE lines**

In `src/openinterests/prompt.py`, inside the `RECIPE` string, add two lines after the `story:` line (before the `levels:` line):

```python
    "- bias_check: at least 2 counter-arguments to your own verdict — the strongest cases the "
    "other way, stated descriptively (what in the facts could flip the edge). Each is a Block "
    "(prose + atoms); every number traces, exactly like the story. Never a prediction; a genuine "
    "self-challenge.\n"
    "- meta.dominant_block: one line — which lens/block holds the read today and why. "
    "meta.promotion_check: one line — what data would promote a different block tomorrow.\n"
```

- [ ] **Step 4: Update the SCHEMA_GUIDE `Read{...}` line**

In `SCHEMA_GUIDE`, change the `Read{...}` line to include `bias_check:[Block]` after `verdict:Block`:

```python
    "Read{ meta, bias, validity, verdict:Block, bias_check:[Block], story:[Block], levels:[Level], visuals:[VisualSpec] }\n"
```

- [ ] **Step 5: Run the prompt tests to verify they pass**

Run: `python -m pytest tests/test_prompt.py -v`
Expected: PASS (including the existing `test_system_prompt_has_single_trailing_cache_breakpoint`, which only checks `RECIPE`/`SCHEMA_GUIDE` are present in the joined prompt).

- [ ] **Step 6: Commit**

```bash
git add src/openinterests/prompt.py tests/test_prompt.py
git commit -m "feat: teach copywriter bias_check + frame reasoning in prompt"
```

---

## Task 4: Renderer — emit `### Bias check` body section + `**Frame.**` line

**Files:**
- Modify: `src/openinterests/renderers/long_form.py` (`render_long_form`)
- Modify: `tests/fixtures/2026-07-16-1228Z-original-brief.md` (add rendered sections — faithful snapshot)
- Test: `tests/test_long_form_renderer.py` (add assertions)
- Test: `tests/test_coverage.py`, `tests/test_lint_integration.py`, `tests/test_elevated_exemplar.py`, `tests/test_cli.py` (must stay green)

**Interfaces:**
- Consumes: `read.bias_check` (list of `Block`), `read.meta.dominant_block`, `read.meta.promotion_check`.
- Produces:
  - A `### Bias check` heading followed by each counter-argument's `prose` (blank-line separated), rendered AFTER the story and BEFORE `### The levels that matter` (in the linted body).
  - A `**Frame.** {dominant_block} Promotes otherwise: {promotion_check}` line rendered AFTER `### Under the hood`, immediately before the existing lexicon/footer line.

- [ ] **Step 1: Write the failing renderer test**

Add to `tests/test_long_form_renderer.py`:

```python
def test_renders_bias_check_and_frame_line():
    read = load_read(FIX / "2026-07-16-1228Z-read.json")
    md = render_long_form(read)
    # bias check section is in the body, before the levels
    assert "### Bias check" in md
    assert "The bear case: centralized funding still reads rich" in md
    assert "The bull case: the morning dip to 63,843 held" in md
    assert md.index("### Bias check") < md.index("### The levels that matter")
    # frame reasoning renders after Under the hood (not in the linted body)
    assert "**Frame.**" in md
    assert "Auction-market holds: balance at the weekly POC" in md
    assert md.index("### Under the hood") < md.index("**Frame.**")
```

- [ ] **Step 2: Run to verify it fails**

Run: `python -m pytest tests/test_long_form_renderer.py::test_renders_bias_check_and_frame_line -v`
Expected: FAIL — `### Bias check`/`**Frame.**` not emitted.

- [ ] **Step 3: Emit the bias-check section and the frame line**

In `src/openinterests/renderers/long_form.py`, in `render_long_form`, after the story loop and before the levels heading, insert the bias-check section:

```python
    for block in read.story:
        out.append(block.prose)
        out.append("")
    if read.bias_check:
        out.append("### Bias check")
        for block in read.bias_check:
            out.append(block.prose)
            out.append("")
    out.append("### The levels that matter")
```

Then add the frame line after the `### Under the hood` content, immediately before the final footer `out.append("")` + lexicon line:

```python
    if state is not None:
        out.append("")
        out.append(render_full_data(state))
    out.append("")
    out.append(
        f"**Frame.** {m.dominant_block} Promotes otherwise: {m.promotion_check}"
    )
    out.append("")
    out.append(
        f"Lexicon v{m.lexicon_version} · state: `{m.state_path}` · {m.frame_note}. "
        f"*Descriptive, not investment advice.*"
    )
    return "\n".join(out).rstrip() + "\n"
```

- [ ] **Step 4: Run the renderer test to verify it passes**

Run: `python -m pytest tests/test_long_form_renderer.py -v`
Expected: PASS (both the new test and the existing section/footer tests).

- [ ] **Step 5: Update the original-brief.md snapshot**

In `tests/fixtures/2026-07-16-1228Z-original-brief.md`, add the `### Bias check` section between the story's second paragraph and `### The levels that matter`:

```markdown
### Bias check
The bear case: centralized funding still reads rich at 0.0044% per 8h against 0.0012% on Hyperliquid, and the 25d skew is put-bid at +2.9 points on the 7-day — a rejection at the 64,100 point of control turns the 63,700 stops into the first domino.

The bull case: the morning dip to 63,843 held above the 63,700 trigger and rotated straight back to value, and open interest trimmed 3.1% in 24h — leverage flushed, not built, leaving the 65,450 breakout the lighter path if the print surprises.

```

And add a `**Frame.**` line under `### Under the hood`, immediately before the existing `Lexicon v0.5 …` footer line:

```markdown
**Frame.** Auction-market holds: balance at the weekly POC into the print. Promotes otherwise: options promotes on an IV inversion or a negative gamma flip.

Lexicon v0.5 · state: `data/2026-07-16-1228Z-state.json` · AMT frame (2nd consecutive, within the 3-day rule). *Descriptive, not investment advice.*
```

(The bias-check numbers all live in state — lint check 8 passes. The `**Frame.**` line sits after `Under the hood`, so its acronyms are outside the linted body.)

- [ ] **Step 6: Verify lint, coverage, exemplar, and CLI tests stay green**

Run: `python -m pytest tests/test_coverage.py tests/test_lint_integration.py tests/test_elevated_exemplar.py tests/test_cli.py -v`
Expected: PASS.
- `test_coverage`: rendered body now includes the bias-check numbers; original-brief body numbers remain a subset.
- `test_lint_integration`: original-brief.md still passes lint; the rendered golden brief (fixture has bias_check) still passes lint.
- `test_elevated_exemplar`: the rendered exemplar (now with a `### Bias check` section) still lints clean.
- `test_cli`: `render` still writes a brief starting `# Edge Brief ·` with `Lexicon v0.5`; the BAN-word test still finds `leverage pressure eased` to mutate.

- [ ] **Step 7: Run the full suite**

Run: `python -m pytest -q`
Expected: PASS.

- [ ] **Step 8: Manually lint the rendered exemplar as a belt-and-suspenders check**

Run:
```bash
python -c "from openinterests.read import load_read; from openinterests.renderers.long_form import render_long_form; open('/tmp/ex.md','w').write(render_long_form(load_read('exemplars/BTC-auction-2026-07-16-1228Z.read.json')))" && \
python scripts/brief_lint.py /tmp/ex.md --state tests/fixtures/2026-07-16-1228Z-state.json
```
Expected: `PASS /tmp/ex.md (LEXICON v0.5)`. Confirms "bias check"/"counter-argument"/"dominant"/"promotion" and the counter-argument prose trip no BAN/acronym rule.

- [ ] **Step 9: Commit**

```bash
git add src/openinterests/renderers/long_form.py \
        tests/test_long_form_renderer.py \
        tests/fixtures/2026-07-16-1228Z-original-brief.md
git commit -m "feat: render bias check section + frame reasoning line"
```

---

## Task 5: Full-suite verification + no-version-bump check

**Files:**
- No source changes expected. Read-only verification. (Fix-forward only if something regressed.)

- [ ] **Step 1: Confirm no lexicon change / no version bump**

Run: `git diff main -- docs/LEXICON.md`
Expected: empty diff (no lexicon edits).

Run: `grep -rn "lexicon_version" tests/fixtures exemplars`
Expected: every read still reads `"0.5"` — no bump.

- [ ] **Step 2: Run the complete test suite**

Run: `python -m pytest -q`
Expected: PASS, no skips beyond the pre-existing live-API tests (`test_copywriter_live`, `test_generate_cli_live`).

- [ ] **Step 3: Confirm the branch is clean and push if requested**

Run: `git status`
Expected: clean working tree; branch `bias-discipline` ahead of `main` by 4 commits.

---

## Self-Review

### 1. Spec coverage (design § → task)

| Design § | Requirement | Task |
|---|---|---|
| §2 | `Read.bias_check: list[Block]` (default []) | Task 1 (dataclass + parse), content in Task 2 |
| §2 | `Meta.dominant_block: str`, `Meta.promotion_check: str` | Task 1 |
| §2 | Pydantic mirror parity + round-trip test | Task 1 (Steps 1, 4, 6) |
| §3 | Structure rule `len(bias_check) >= 2` | Task 2 (Step 3) |
| §3 | `bias_check` in `_iter_atoms`/`_iter_blocks` (provenance + reconciliation) | Task 2 (Step 3) |
| §4 | RECIPE `bias_check` + `dominant_block`/`promotion_check` lines | Task 3 |
| §4 | SCHEMA_GUIDE `Read{...}` includes `bias_check:[Block]` | Task 3 |
| §5 | Renderer `### Bias check` after story / before levels | Task 4 (Step 3) |
| §5 | Renderer frame line (dominant_block + promotion_check) near footer | Task 4 (Step 3) |
| §6 | Exemplar gains 2–3 real bias_check + meta fields; passes validate + lint | Task 1 (meta) + Task 2 (bias_check) + Task 4 (lint check) |
| §6 | Schema-spike fixture gains bias_check + meta fields (stays valid) | Task 1 (meta) + Task 2 (bias_check) |
| §6 | `…-original-brief.md` gains rendered Bias check section + frame line | Task 4 (Step 5) |
| §6 | No lexicon change / no version bump; plain-English terms don't trip lint | Task 4 (Step 8), Task 5 (Step 1) |
| §7 | read_model round-trip incl. bias_check + meta fields | Task 1 |
| §7 | validate: <2 fails structure; unresolved bias_check atom fails provenance; untraced number fails reconciliation | Task 2 (Step 1) |
| §7 | long_form renders Bias check + frame line; snapshot updated | Task 4 |
| §7 | test_elevated + test_coverage + test_cli updated for new sections | Task 4 (Step 6) |
| §7 | Full suite green | Task 4 (Step 7), Task 5 (Step 2) |
| §1/§8 | Day-over-day (`verdict_yesterday`) deferred | Out of scope — no task (correct) |

All in-scope requirements map to a task. No gaps.

### 2. Type-consistency check

- `Read.bias_check: list` (of `Block`) — introduced Task 1 read.py; parsed with `_block` (Task 1); iterated in `validate.py` as `read.bias_check` (Task 2); rendered as `read.bias_check` with `block.prose` (Task 4). Consistent.
- `MetaModel.dominant_block/promotion_check: str` ↔ `Meta.dominant_block/promotion_check: str` — same names both sides (Task 1). `ReadModel.bias_check: list[BlockModel] = []` ↔ `Read.bias_check` default_factory list. Round-trip via `read_from_dict(model.model_dump())` / `ReadModel(**read_to_dict(read))` — generic, no field enumeration, stays in sync.
- Renderer reads `m.dominant_block`, `m.promotion_check` where `m = read.meta` — fields exist on `Meta` (Task 1). Consistent.
- Validator label `bias_check[i]` (Task 2 `_iter_blocks`) matches the reconciliation test assertion `"bias_check[0]"` (Task 2 Step 1). Consistent.
- Structure message substring `"bias_check"` + `">= 2"` (Task 2 Step 3) matches the test assertion (Task 2 Step 1). Consistent.
- SCHEMA_GUIDE token `bias_check:[Block]` (Task 3 Step 4) matches the test assertion (Task 3 Step 1). Consistent.
- Renderer strings `### Bias check` and `**Frame.**` (Task 4 Step 3) match the test assertions and the original-brief.md snapshot (Task 4 Steps 1, 5). Consistent.

### 3. Placeholder scan

No `TBD`/`TODO`/"add appropriate…"/"similar to Task N" present. Every code step shows complete code; every test step shows the full test; every run step gives the exact command and expected result. The authored counter-argument JSON is spelled out in full in Task 2 (not referenced). No dangling type/function references.

---

*End of plan — bias discipline.*
