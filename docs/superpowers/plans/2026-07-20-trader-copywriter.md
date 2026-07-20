# Trader Copywriter — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Turn a facts file (`state.json`) into a validated `Read` via Claude, with a code-controlled self-repair loop that drives the output to pass `validate_read` + the vendored lint before returning.

**Architecture:** `client.messages.parse` emits a Pydantic-mirrored `Read` (shape guaranteed); the shipped `validate_read` + the vendored `brief_lint.py` (run on the rendered brief) guarantee correctness; a loop feeds violations back until clean or `max_attempts` is hit (then a human fallback). The voice is anchored on distilled research-desk craft + an in-house elevated gold-standard exemplar; an LLM-judge scores candidates for prompt iteration.

**Tech Stack:** Python 3.9+, `anthropic` + `pydantic` (new runtime deps for the copywriter only), `pytest`, `git`. Reuses the shipped stdlib modules unchanged.

## Global Constraints

- **Reuse unchanged:** `src/openinterests/read.py`, `validate.py`, `pointers.py`, `renderers/long_form.py`, and the vendored `scripts/brief_lint.py` + `docs/LEXICON.md`. Do not edit them.
- **Do NOT modify `tests/fixtures/2026-07-16-1228Z-read.json`** — the read-schema spike's snapshot/coverage tests pin its exact prose. The elevated exemplar is a **new** file under `exemplars/`.
- **The gate is exactly:** `validate_read(read, state) + run_lint(read, state_path)` (lint = render then `python3 scripts/brief_lint.py <file> --state <state>`, exit 0 = pass).
- **Model:** `claude-opus-4-8`, `thinking={"type": "adaptive"}` (effort defaults to `high`). Prompt caching: one `cache_control` breakpoint at the end of the system prompt; per-run content after it. `max_attempts = 3`; on exhaustion return `ok=False` with violations (never ship unvalidated).
- **Voice:** professional research-desk craft (Deribit/Kaiko/Glassnode/Amberdata) — never retail crypto-Twitter, never the odd-worded BTCEdge briefs. Pro writing is a craft anchor + calibration, never a literal few-shot example.
- **Provenance rule (unchanged):** every number is an atom `{value, display, pointer}`; the pointer must resolve in the state and value-match; every prose number must be a declared atom; descriptive — no bias, no prediction.
- Python floor `>=3.9`; every new module starts with `from __future__ import annotations` **except `read_model.py`** (Pydantic v2 resolves `list[X]` at runtime cleanly without it).
- `pytest` config already sets `pythonpath = ["src"]`. Commit after every task with a green suite (excluding the opt-in live test).

---

## Reused interfaces (from shipped code — do not redefine)

```python
# openinterests.read
@dataclass Atom(value: float, display: str, pointer: str)
@dataclass Meta(asset, timestamp, lens, cadence, state_path, lexicon_version, datetime_display, frame_note)  # all str
@dataclass Validity(snapshot: str, horizon: str, spot_display: str)
@dataclass Block(prose: str, atoms: list)                 # atoms: list[Atom]
@dataclass Level(direction, trigger: Atom, distance_pct: Atom, spot_ref: Atom, prose_chain: str, guardrail: str, atoms: list)
@dataclass VisualSpec(kind: str, source: list, caption: str = "")
@dataclass Read(meta, bias: str, validity, verdict: Block, story: list, levels: list, visuals: list)
read_from_dict(d: dict) -> Read ; read_to_dict(read: Read) -> dict ; load_read(path) -> Read ; dump_read(read, path)
# openinterests.validate
validate_read(read: Read, state: dict) -> list[str]        # [] == valid
# openinterests.renderers.long_form
render_long_form(read: Read) -> str
# openinterests.pointers
resolve_pointer(state: dict, pointer: str) -> Any          # raises KeyError/IndexError/ValueError if unresolvable
```

---

## File Structure

```
pyproject.toml                          # + [project] dependencies = ["anthropic>=0.40", "pydantic>=2"]
docs/voice-rubric.md                    # Task 2 — distilled craft + craft-anchor excerpts
exemplars/BTC-auction-2026-07-16-1228Z.read.json   # Task 3 — elevated gold (few-shot + judge target)
src/openinterests/
  read_model.py                         # Task 4 — Pydantic mirror + conversion
  pointer_index.py                      # Task 5 — flatten_state
  prompt.py                             # Task 6 — RECIPE/SCHEMA_GUIDE constants + builders
  copywriter.py                         # Task 7 — generate_read + self-repair loop + run_lint
  judge.py                              # Task 8 — judge_read + verdict_passed
scripts/eval_copywriter.py              # Task 9 — dev scorecard (not a test)
tests/
  test_read_model.py test_pointer_index.py test_prompt.py
  test_copywriter.py test_judge.py
  test_voice_rubric.py test_elevated_exemplar.py
  test_copywriter_live.py               # Task 10 — opt-in, skips without ANTHROPIC_API_KEY
```

---

### Task 1: Add dependencies

**Files:**
- Modify: `pyproject.toml`
- Test: `tests/test_deps.py`

**Interfaces:**
- Produces: `anthropic` and `pydantic` importable at runtime.

- [ ] **Step 1: Write the failing test** (`tests/test_deps.py`)

```python
def test_copywriter_deps_importable():
    import anthropic  # noqa: F401
    import pydantic   # noqa: F401
    assert int(pydantic.VERSION.split(".")[0]) >= 2
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd /Users/vsalamand/Claude/openinterests && python3 -m pytest tests/test_deps.py -q`
Expected: FAIL (`ModuleNotFoundError: No module named 'anthropic'`).

- [ ] **Step 3: Add deps and install**

Edit `pyproject.toml` — add a `dependencies` array to the existing `[project]` table (leave every other line unchanged):

```toml
[project]
name = "openinterests"
version = "0.1.0"
description = "Configurable market-read engine"
requires-python = ">=3.9"
dependencies = ["anthropic>=0.40", "pydantic>=2"]
```

Then install: `python3 -m pip install "anthropic>=0.40" "pydantic>=2"`

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/test_deps.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add pyproject.toml tests/test_deps.py
git commit -m "chore: add anthropic + pydantic deps for the copywriter"
```

---

### Task 2: Voice rubric from research-desk craft

**Files:**
- Create: `docs/voice-rubric.md`
- Test: `tests/test_voice_rubric.py`

**Interfaces:**
- Produces: `docs/voice-rubric.md` with sections `## Rubric` and `## Craft anchors`, consumed by `prompt.py` (Task 6).

This is a **content task with a structural gate**. The implementer fetches public research-desk writing and distills craft — it is judgment work, not code.

- [ ] **Step 1: Write the failing test** (`tests/test_voice_rubric.py`)

```python
from pathlib import Path

RUBRIC = Path(__file__).resolve().parent.parent / "docs" / "voice-rubric.md"


def test_rubric_has_required_sections_and_anchors():
    text = RUBRIC.read_text(encoding="utf-8")
    assert "## Rubric" in text
    assert "## Craft anchors" in text
    # at least two attributed craft-anchor excerpts (source named in parentheses or after an em dash)
    anchors = [ln for ln in text.splitlines() if ln.strip().startswith(">")]
    assert len(anchors) >= 2, "need >= 2 quoted craft-anchor excerpts"
    # each anchor must name a source
    assert sum(("(" in a or "—" in a) for a in anchors) >= 2
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/test_voice_rubric.py -q`
Expected: FAIL (`FileNotFoundError`).

- [ ] **Step 3: Produce `docs/voice-rubric.md`**

Fetch 3–5 recent, *analytical* (not headline/sensational) pieces from the public research desks — start with `https://insights.deribit.com/` (market-research / option-flows categories), plus Glassnode Insights, Kaiko research, Amberdata blog where publicly readable. Read them for sentence craft. Then write `docs/voice-rubric.md` with this exact skeleton (fill every section with real content — no placeholders):

```markdown
# Voice Rubric — trader copywriter

Craft only. Vocabulary and domain rules come from docs/LEXICON.md; structure comes
from the recipe. This governs *how a sentence is built*, not what it says.

## Rubric
- **Lead with the finding.** The first clause states what changed or who holds the edge,
  not the setup. (Desk pattern: the takeaway is the topic sentence.)
- **One idea per sentence.** No stacked clauses or arrow-chains; a claim, then its evidence.
- **Concrete over hedged.** Name the level, the flow, the shift — not "seems"/"appears".
- **Evidence adjacent to claim.** The number that backs a statement sits in the same sentence.
- **Plain connective tissue.** Ordinary verbs ("held", "eased", "rotated"); no jargon flourish.
- **End on consequence.** Close a paragraph on what it means for the map, not a restatement.
[Add 3–5 more rubric bullets grounded in what you actually observed in the sourced pieces.]

## Craft anchors
Short excerpts to emulate for *sentence craft* only — never their vocabulary or any
forward-looking framing.

> "<one representative sentence you selected>" — Deribit Insights, <article title>
> "<a second representative sentence>" — <source>, <title>
[Include 2–4 anchors, each attributed. Keep each under ~40 words.]

## What to avoid (from the same sources, when they lapse)
- Sensational headline register ("freefall", "all in").
- Forward-looking calls / price targets (banned by the lint regardless).
- House vocabulary not in our lexicon.
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/test_voice_rubric.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add docs/voice-rubric.md tests/test_voice_rubric.py
git commit -m "docs: voice rubric distilled from research-desk craft"
```

---

### Task 3: Elevated gold-standard exemplar

**Files:**
- Create: `exemplars/BTC-auction-2026-07-16-1228Z.read.json`
- Test: `tests/test_elevated_exemplar.py`

**Interfaces:**
- Consumes: `docs/voice-rubric.md` (Task 2), the shipped `validate_read`, `render_long_form`, `load_read`.
- Produces: the elevated exemplar `Read` (few-shot + judge target for Tasks 6–10).

Author an elevated read: **same atom set** (every `(pointer, value)`) as
`tests/fixtures/2026-07-16-1228Z-read.json`, with the **prose upgraded** to the rubric's
bar. The atoms guarantee discipline is preserved; only wording changes. The gate below is
strong: identical atoms + validate-clean + lint-pass.

- [ ] **Step 1: Write the failing test** (`tests/test_elevated_exemplar.py`)

```python
import json
import subprocess
import sys
import tempfile
from pathlib import Path

from openinterests.read import load_read
from openinterests.validate import validate_read
from openinterests.renderers.long_form import render_long_form

REPO = Path(__file__).resolve().parent.parent
FIX = REPO / "tests" / "fixtures"
EXEMPLAR = REPO / "exemplars" / "BTC-auction-2026-07-16-1228Z.read.json"
STATE = json.loads((FIX / "2026-07-16-1228Z-state.json").read_text(encoding="utf-8"))
LINT = REPO / "scripts" / "brief_lint.py"


def _atom_multiset(read):
    out = []
    def add(a): out.append((a.pointer, float(a.value)))
    for a in read.verdict.atoms: add(a)
    for b in read.story:
        for a in b.atoms: add(a)
    for l in read.levels:
        for a in [l.trigger, l.distance_pct, l.spot_ref] + list(l.atoms): add(a)
    return sorted(out)


def test_elevated_preserves_atoms_and_passes_gates():
    original = load_read(FIX / "2026-07-16-1228Z-read.json")
    elevated = load_read(EXEMPLAR)
    assert _atom_multiset(elevated) == _atom_multiset(original), "atoms must be identical"
    assert validate_read(elevated, STATE) == []
    brief = render_long_form(elevated)
    with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False, encoding="utf-8") as f:
        f.write(brief); tmp = f.name
    res = subprocess.run([sys.executable, str(LINT), tmp, "--state",
                          str(FIX / "2026-07-16-1228Z-state.json")],
                         capture_output=True, text=True)
    Path(tmp).unlink()
    assert res.returncode == 0, res.stdout + res.stderr


def test_prose_actually_differs_from_original():
    original = load_read(FIX / "2026-07-16-1228Z-read.json")
    elevated = load_read(EXEMPLAR)
    assert elevated.verdict.prose != original.verdict.prose, "prose should be elevated, not copied"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/test_elevated_exemplar.py -q`
Expected: FAIL (`FileNotFoundError`).

- [ ] **Step 3: Author `exemplars/BTC-auction-2026-07-16-1228Z.read.json`**

Start from `tests/fixtures/2026-07-16-1228Z-read.json` (copy it), then rewrite `bias`,
`verdict.prose`, each `story[].prose`, and each `level.prose_chain`/`guardrail` to the
rubric's craft bar — **without changing any atom** (`value`/`display`/`pointer`) or the
`meta`/`validity`/`visuals`. Keep every number that appears in prose backed by its existing
atom (the reconciliation rule) and keep the vocabulary inside `docs/LEXICON.md`. If a
reworded sentence would drop or add a number, adjust the wording — never the atoms. Iterate
against the test until both gate tests pass.

`mkdir -p exemplars` first.

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/test_elevated_exemplar.py -q`
Expected: PASS (3 assertions across 2 tests).

- [ ] **Step 5: Commit**

```bash
git add exemplars/BTC-auction-2026-07-16-1228Z.read.json tests/test_elevated_exemplar.py
git commit -m "feat: elevated gold-standard read exemplar (atoms preserved, prose upgraded)"
```

---

### Task 4: `read_model.py` — Pydantic mirror

**Files:**
- Create: `src/openinterests/read_model.py`
- Test: `tests/test_read_model.py`

**Interfaces:**
- Consumes: `openinterests.read` (`Read`, `read_from_dict`, `read_to_dict`).
- Produces: `ReadModel` (Pydantic), `read_from_model(ReadModel) -> Read`, `read_to_model(Read) -> ReadModel`.

- [ ] **Step 1: Write the failing test** (`tests/test_read_model.py`)

```python
import json
from pathlib import Path

from openinterests.read_model import ReadModel, read_from_model, read_to_model

FIX = Path(__file__).resolve().parent / "fixtures"
DICT = json.loads((FIX / "2026-07-16-1228Z-read.json").read_text(encoding="utf-8"))


def test_round_trip_model_read_model():
    m1 = ReadModel(**DICT)
    read = read_from_model(m1)
    m2 = read_to_model(read)
    assert m1 == m2  # compares by field values; avoids int/float dict mismatch


def test_extra_fields_forbidden():
    import pytest
    bad = dict(DICT)
    bad["surprise"] = 1
    with pytest.raises(Exception):
        ReadModel(**bad)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/test_read_model.py -q`
Expected: FAIL (`ModuleNotFoundError: openinterests.read_model`).

- [ ] **Step 3: Write the implementation** (`src/openinterests/read_model.py`)

```python
"""Pydantic mirror of the Read dataclasses for structured output.

No `from __future__ import annotations` here — Pydantic v2 resolves the
`list[...]` generics at runtime cleanly without it on Python 3.9.
"""
from pydantic import BaseModel, ConfigDict

from openinterests.read import Read, read_from_dict, read_to_dict


class _Base(BaseModel):
    model_config = ConfigDict(extra="forbid")


class AtomModel(_Base):
    value: float
    display: str
    pointer: str


class MetaModel(_Base):
    asset: str
    timestamp: str
    lens: str
    cadence: str
    state_path: str
    lexicon_version: str
    datetime_display: str
    frame_note: str


class ValidityModel(_Base):
    snapshot: str
    horizon: str
    spot_display: str


class BlockModel(_Base):
    prose: str
    atoms: list[AtomModel] = []


class LevelModel(_Base):
    direction: str
    trigger: AtomModel
    distance_pct: AtomModel
    spot_ref: AtomModel
    prose_chain: str
    guardrail: str
    atoms: list[AtomModel] = []


class VisualSpecModel(_Base):
    kind: str
    source: list[str] = []
    caption: str = ""


class ReadModel(_Base):
    meta: MetaModel
    bias: str
    validity: ValidityModel
    verdict: BlockModel
    story: list[BlockModel] = []
    levels: list[LevelModel] = []
    visuals: list[VisualSpecModel] = []


def read_from_model(model: ReadModel) -> Read:
    return read_from_dict(model.model_dump())


def read_to_model(read: Read) -> ReadModel:
    return ReadModel(**read_to_dict(read))
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/test_read_model.py -q`
Expected: PASS (2 tests).

- [ ] **Step 5: Commit**

```bash
git add src/openinterests/read_model.py tests/test_read_model.py
git commit -m "feat: Pydantic mirror of the Read schema for structured output"
```

---

### Task 5: `pointer_index.py` — provenance aid

**Files:**
- Create: `src/openinterests/pointer_index.py`
- Test: `tests/test_pointer_index.py`

**Interfaces:**
- Consumes: nothing (pure); validated against `openinterests.pointers.resolve_pointer` in the test.
- Produces: `flatten_state(state: dict) -> dict` — maps every dotted leaf path to its value.

- [ ] **Step 1: Write the failing test** (`tests/test_pointer_index.py`)

```python
import json
from pathlib import Path

from openinterests.pointer_index import flatten_state
from openinterests.pointers import resolve_pointer

FIX = Path(__file__).resolve().parent / "fixtures"
STATE = json.loads((FIX / "2026-07-16-1228Z-state.json").read_text(encoding="utf-8"))


def test_flatten_known_paths():
    idx = flatten_state(STATE)
    assert idx["structure.vp_week.poc"] == 64100
    assert idx["structure.last_4h_closes.0"] == 64200
    assert idx["levels.bull_trigger_usd"] == 65450


def test_every_flattened_path_resolves():
    idx = flatten_state(STATE)
    assert idx  # non-empty
    for path in idx:
        resolve_pointer(STATE, path)  # must not raise
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/test_pointer_index.py -q`
Expected: FAIL (`ModuleNotFoundError`).

- [ ] **Step 3: Write the implementation** (`src/openinterests/pointer_index.py`)

```python
from __future__ import annotations

from typing import Any


def _join(prefix: str, part: str) -> str:
    return part if not prefix else f"{prefix}.{part}"


def flatten_state(state: Any, prefix: str = "") -> dict:
    """Map every scalar leaf to its dotted path (list indices included)."""
    out: dict = {}
    if isinstance(state, dict):
        for k, v in state.items():
            out.update(flatten_state(v, _join(prefix, str(k))))
    elif isinstance(state, list):
        for i, v in enumerate(state):
            out.update(flatten_state(v, _join(prefix, str(i))))
    else:
        if prefix:
            out[prefix] = state
    return out
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/test_pointer_index.py -q`
Expected: PASS (2 tests).

- [ ] **Step 5: Commit**

```bash
git add src/openinterests/pointer_index.py tests/test_pointer_index.py
git commit -m "feat: flatten_state pointer index (provenance aid)"
```

---

### Task 6: `prompt.py` — prompt assembly

**Files:**
- Create: `src/openinterests/prompt.py`
- Test: `tests/test_prompt.py`

**Interfaces:**
- Consumes: nothing at import (pure builders); callers pass text.
- Produces:
  - `RECIPE: str`, `SCHEMA_GUIDE: str`, `ROLE: str` (module constants).
  - `format_pointer_index(index: dict) -> str`
  - `build_system_prompt(lexicon: str, rubric: str, exemplar_state_json: str, exemplar_read_json: str) -> list[dict]` — returns content blocks; exactly one carries `cache_control` and it is the last block.
  - `build_user_prompt(state_json: str, pointer_index_text: str, asset: str, cadence: str, lens: str) -> str`
  - `build_repair_message(violations: list) -> str`

- [ ] **Step 1: Write the failing test** (`tests/test_prompt.py`)

```python
from openinterests.prompt import (
    RECIPE, SCHEMA_GUIDE, ROLE,
    format_pointer_index, build_system_prompt, build_user_prompt, build_repair_message,
)


def test_system_prompt_has_single_trailing_cache_breakpoint():
    blocks = build_system_prompt("LEXICON-TEXT", "RUBRIC-TEXT", '{"s": 1}', '{"r": 2}')
    assert isinstance(blocks, list) and blocks
    caches = [i for i, b in enumerate(blocks) if b.get("cache_control")]
    assert caches == [len(blocks) - 1], "exactly one cache_control, on the last block"
    joined = "".join(b["text"] for b in blocks)
    for needle in (ROLE, RECIPE, SCHEMA_GUIDE, "LEXICON-TEXT", "RUBRIC-TEXT", '{"s": 1}', '{"r": 2}'):
        assert needle in joined


def test_format_pointer_index_lists_paths():
    txt = format_pointer_index({"a.b": 1, "c": 2.5})
    assert "a.b = 1" in txt and "c = 2.5" in txt


def test_user_prompt_carries_state_index_and_directive():
    u = build_user_prompt('{"ts": "x"}', "a.b = 1", "BTC", "daily-pre-asia", "auction-market")
    assert '{"ts": "x"}' in u and "a.b = 1" in u
    assert "BTC" in u and "daily-pre-asia" in u and "auction-market" in u


def test_repair_message_lists_violations():
    m = build_repair_message(["[provenance] bad", "[reconcile] worse"])
    assert "[provenance] bad" in m and "[reconcile] worse" in m
    assert "keep everything else" in m.lower()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/test_prompt.py -q`
Expected: FAIL (`ModuleNotFoundError`).

- [ ] **Step 3: Write the implementation** (`src/openinterests/prompt.py`)

```python
from __future__ import annotations

import json

ROLE = (
    "You are the trader copywriter for OpenInterests. From a facts file (state.json), "
    "you produce ONE structured market read through the auction-market lens. You are "
    "descriptive, never predictive; you carry no opinion and no bias. Every number you "
    "write must come from the facts file and be declared as an atom."
)

RECIPE = (
    "RECIPE (follow the shape exactly):\n"
    "- bias: one plain-language line naming who holds the edge right now.\n"
    "- verdict: one paragraph — who holds the edge + the evidence + the invalidation level.\n"
    "- story: exactly two paragraphs. Paragraph 1 leads with the NEW event of the session. "
    "Paragraph 2 lays out the map (the levels below and above and what sits at each).\n"
    "- levels: at least one 'up' and one 'down'. Each = trigger (Atom) + distance_pct (Atom) "
    "+ spot_ref (Atom) + a prose_chain (the causal chain in plain words) + an inline guardrail "
    "(the italic caveat, e.g. evaluated on the candle close / a magnet is not a target).\n"
    "- visuals: keep the same specs as the exemplar unless the facts file lacks them.\n"
    "Story-first: price is the least informative number; lead with what changed and who is positioned."
)

SCHEMA_GUIDE = (
    "OUTPUT SCHEMA (emit exactly this structure):\n"
    "Read{ meta, bias, validity, verdict:Block, story:[Block], levels:[Level], visuals:[VisualSpec] }\n"
    "Atom{ value:number, display:string (as written in prose, e.g. '64,100' or '-1.1k'), "
    "pointer:string (a dotted path into the facts file, e.g. 'structure.vp_week.poc') }\n"
    "Block{ prose:string, atoms:[Atom] }\n"
    "Level{ direction:'up'|'down', trigger:Atom, distance_pct:Atom, spot_ref:Atom, "
    "prose_chain:string, guardrail:string, atoms:[Atom] }\n"
    "PROVENANCE RULES (hard):\n"
    "1. Every atom.pointer must be a real path in the facts file AND its value must match "
    "the value at that path.\n"
    "2. Every number that appears in any prose/prose_chain must be declared as an atom of "
    "that same block (for a level, its trigger/distance_pct/spot_ref/atoms count as declared).\n"
    "3. Choose pointers from the POINTER INDEX provided in the user message — do not invent paths.\n"
    "4. Use ONLY domain vocabulary from the lexicon below. A concept not in the lexicon is a "
    "flag for human review — do not improvise it.\n"
    "5. Descriptive only: no predictions, no first person, no bias."
)


def format_pointer_index(index: dict) -> str:
    return "\n".join(f"{path} = {value}" for path, value in index.items())


def build_system_prompt(lexicon: str, rubric: str,
                        exemplar_state_json: str, exemplar_read_json: str) -> list:
    parts = [
        ROLE,
        "\n\n" + RECIPE,
        "\n\n" + SCHEMA_GUIDE,
        "\n\nLEXICON (the only permitted domain vocabulary):\n" + lexicon,
        "\n\nVOICE RUBRIC (emulate the sentence-craft only; vocabulary stays from the lexicon):\n" + rubric,
        "\n\nGOLD-STANDARD EXAMPLE — this facts file:\n" + exemplar_state_json
        + "\n\n...produces this read:\n" + exemplar_read_json,
        "\n\nWhen given a new facts file, produce a read of the same discipline and craft.",
    ]
    text = "".join(parts)
    return [{"type": "text", "text": text, "cache_control": {"type": "ephemeral"}}]


def build_user_prompt(state_json: str, pointer_index_text: str,
                      asset: str, cadence: str, lens: str) -> str:
    return (
        f"Generate the read for asset={asset}, cadence={cadence}, lens={lens}.\n\n"
        f"FACTS FILE:\n{state_json}\n\n"
        f"POINTER INDEX (path = value — pick every atom's pointer from this list):\n"
        f"{pointer_index_text}"
    )


def build_repair_message(violations: list) -> str:
    lines = "\n".join(f"- {v}" for v in violations)
    return (
        "The read failed these checks:\n" + lines + "\n\n"
        "Revise the read to fix every one of them; keep everything else. "
        "Return the corrected read in the same structure."
    )
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/test_prompt.py -q`
Expected: PASS (4 tests).

- [ ] **Step 5: Commit**

```bash
git add src/openinterests/prompt.py tests/test_prompt.py
git commit -m "feat: copywriter prompt assembly (role/recipe/schema + cache-split builders)"
```

---

### Task 7: `copywriter.py` — generate_read + self-repair loop

**Files:**
- Create: `src/openinterests/copywriter.py`
- Test: `tests/test_copywriter.py`

**Interfaces:**
- Consumes: `read_model` (`ReadModel`, `read_from_model`), `validate.validate_read`, `renderers.long_form.render_long_form`, `prompt.build_repair_message`.
- Produces:
  - `@dataclass CopywriterResult(read: Read | None, ok: bool, attempts: int, violations: list, transcript: list)`
  - `run_lint(read: Read, state_path: str) -> list` — `[]` if the rendered brief passes the vendored lint.
  - `gate(read: Read, state: dict, state_path: str) -> list`
  - `generate_read(state, state_path, *, client, system_blocks, user_text, model="claude-opus-4-8", max_attempts=3) -> CopywriterResult`

- [ ] **Step 1: Write the failing test** (`tests/test_copywriter.py`)

```python
import json
from pathlib import Path

from openinterests.read_model import ReadModel
from openinterests.copywriter import generate_read, CopywriterResult

FIX = Path(__file__).resolve().parent / "fixtures"
STATE_PATH = str(FIX / "2026-07-16-1228Z-state.json")
STATE = json.loads(Path(STATE_PATH).read_text(encoding="utf-8"))
GOLDEN = json.loads((FIX / "2026-07-16-1228Z-read.json").read_text(encoding="utf-8"))


def _valid_model() -> ReadModel:
    return ReadModel(**GOLDEN)


def _invalid_model() -> ReadModel:
    bad = json.loads(json.dumps(GOLDEN))
    # real value, wrong pointer -> validate_provenance rejects
    bad["verdict"]["atoms"][0]["display"] = "63,000"  # number not in state at that pointer
    return ReadModel(**bad)


class _Resp:
    def __init__(self, model): self.parsed_output = model


class _Messages:
    def __init__(self, seq): self.seq = list(seq); self.calls = 0
    def parse(self, **kw):
        m = self.seq[self.calls]; self.calls += 1; return _Resp(m)


class _Client:
    def __init__(self, seq): self.messages = _Messages(seq)


def test_repairs_then_succeeds():
    client = _Client([_invalid_model(), _valid_model()])
    result = generate_read(STATE, STATE_PATH, client=client,
                           system_blocks=[{"type": "text", "text": "sys"}],
                           user_text="go", max_attempts=3)
    assert isinstance(result, CopywriterResult)
    assert result.ok is True
    assert result.attempts == 2
    assert result.violations == []
    assert client.messages.calls == 2


def test_exhaustion_returns_human_fallback():
    client = _Client([_invalid_model(), _invalid_model(), _invalid_model()])
    result = generate_read(STATE, STATE_PATH, client=client,
                           system_blocks=[{"type": "text", "text": "sys"}],
                           user_text="go", max_attempts=3)
    assert result.ok is False
    assert result.attempts == 3
    assert result.violations  # non-empty
    assert result.read is not None  # best attempt returned for the human
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/test_copywriter.py -q`
Expected: FAIL (`ModuleNotFoundError: openinterests.copywriter`).

- [ ] **Step 3: Write the implementation** (`src/openinterests/copywriter.py`)

```python
from __future__ import annotations

import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from openinterests.read import Read
from openinterests.read_model import ReadModel, read_from_model
from openinterests.validate import validate_read
from openinterests.renderers.long_form import render_long_form
from openinterests.prompt import build_repair_message

REPO = Path(__file__).resolve().parent.parent.parent
LINT = REPO / "scripts" / "brief_lint.py"


@dataclass
class CopywriterResult:
    read: "Read | None"
    ok: bool
    attempts: int
    violations: list = field(default_factory=list)
    transcript: list = field(default_factory=list)


def run_lint(read: Read, state_path: str) -> list:
    brief = render_long_form(read)
    with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False, encoding="utf-8") as f:
        f.write(brief)
        tmp = f.name
    try:
        res = subprocess.run(
            [sys.executable, str(LINT), tmp, "--state", state_path],
            capture_output=True, text=True,
        )
    finally:
        Path(tmp).unlink(missing_ok=True)
    if res.returncode == 0:
        return []
    lines = [ln.strip() for ln in res.stdout.splitlines() if ln.strip().startswith("- ")]
    return lines or [res.stdout.strip() or "lint failed"]


def gate(read: Read, state: dict, state_path: str) -> list:
    return validate_read(read, state) + run_lint(read, state_path)


def generate_read(state: dict, state_path: str, *, client, system_blocks, user_text,
                  model: str = "claude-opus-4-8", max_attempts: int = 3) -> CopywriterResult:
    messages = [{"role": "user", "content": user_text}]
    best: "Read | None" = None
    violations: list = []
    transcript: list = []
    for attempt in range(1, max_attempts + 1):
        resp = client.messages.parse(
            model=model,
            max_tokens=16000,
            thinking={"type": "adaptive"},
            system=system_blocks,
            messages=messages,
            output_format=ReadModel,
        )
        model_out: ReadModel = resp.parsed_output
        read = read_from_model(model_out)
        best = read
        transcript.append(model_out.model_dump())
        violations = gate(read, state, state_path)
        if not violations:
            return CopywriterResult(read=read, ok=True, attempts=attempt,
                                    violations=[], transcript=transcript)
        messages.append({"role": "assistant", "content": model_out.model_dump_json()})
        messages.append({"role": "user", "content": build_repair_message(violations)})
    return CopywriterResult(read=best, ok=False, attempts=max_attempts,
                            violations=violations, transcript=transcript)
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/test_copywriter.py -q`
Expected: PASS (2 tests). The invalid model fails `validate_read` (display number not in state) so the loop retries; the valid model passes validate + the real lint subprocess.

- [ ] **Step 5: Commit**

```bash
git add src/openinterests/copywriter.py tests/test_copywriter.py
git commit -m "feat: copywriter generate_read with self-repair loop + human fallback"
```

---

### Task 8: `judge.py` — LLM-judge

**Files:**
- Create: `src/openinterests/judge.py`
- Test: `tests/test_judge.py`

**Interfaces:**
- Consumes: `openinterests.read` (`Read`, `read_to_dict`), an anthropic-style `client`.
- Produces:
  - `JudgeVerdict` (Pydantic: `accuracy:int`, `recipe:int`, `voice:int`, `notes:str`)
  - `verdict_passed(v: JudgeVerdict, threshold: int = 4) -> bool`
  - `judge_read(candidate: Read, candidate_state: dict, golden: Read, *, client, model="claude-opus-4-8") -> JudgeVerdict`

- [ ] **Step 1: Write the failing test** (`tests/test_judge.py`)

```python
import json
from pathlib import Path

from openinterests.read import load_read
from openinterests.judge import JudgeVerdict, verdict_passed, judge_read

FIX = Path(__file__).resolve().parent / "fixtures"
GOLDEN = load_read(FIX / "2026-07-16-1228Z-read.json")
STATE = json.loads((FIX / "2026-07-16-1228Z-state.json").read_text(encoding="utf-8"))


class _Resp:
    def __init__(self, v): self.parsed_output = v


class _Messages:
    def __init__(self, v): self.v = v
    def parse(self, **kw): return _Resp(self.v)


class _Client:
    def __init__(self, v): self.messages = _Messages(v)


def test_verdict_passed_threshold():
    assert verdict_passed(JudgeVerdict(accuracy=4, recipe=5, voice=4, notes="ok")) is True
    assert verdict_passed(JudgeVerdict(accuracy=4, recipe=3, voice=5, notes="thin")) is False


def test_judge_read_returns_parsed_verdict():
    v = JudgeVerdict(accuracy=5, recipe=4, voice=4, notes="clean")
    client = _Client(v)
    out = judge_read(GOLDEN, STATE, GOLDEN, client=client)
    assert isinstance(out, JudgeVerdict)
    assert out.accuracy == 5 and out.recipe == 4 and out.voice == 4
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/test_judge.py -q`
Expected: FAIL (`ModuleNotFoundError`).

- [ ] **Step 3: Write the implementation** (`src/openinterests/judge.py`)

```python
from __future__ import annotations

import json

from pydantic import BaseModel, ConfigDict

from openinterests.read import Read, read_to_dict

_JUDGE_SYSTEM = (
    "You are a strict editorial judge for market reads. Score a CANDIDATE read against a "
    "GOLD-STANDARD read on three axes, each 1-5:\n"
    "- accuracy: are the candidate's statements faithful to ITS OWN facts file (every number "
    "backed, nothing invented, no prediction)?\n"
    "- recipe: does it follow the required shape (bias; verdict = edge+evidence+invalidation; "
    "story = new-event-first then the map; each level = trigger+chain+guardrail)?\n"
    "- voice: sentence craft vs the gold standard (leads with the finding, one idea per "
    "sentence, evidence adjacent, plain connective tissue, ends on consequence).\n"
    "Return only the structured verdict with a short notes string."
)


class JudgeVerdict(BaseModel):
    model_config = ConfigDict(extra="forbid")
    accuracy: int
    recipe: int
    voice: int
    notes: str


def verdict_passed(v: JudgeVerdict, threshold: int = 4) -> bool:
    return v.accuracy >= threshold and v.recipe >= threshold and v.voice >= threshold


def judge_read(candidate: Read, candidate_state: dict, golden: Read, *,
               client, model: str = "claude-opus-4-8") -> JudgeVerdict:
    user = (
        "CANDIDATE facts file:\n" + json.dumps(candidate_state, ensure_ascii=False)
        + "\n\nCANDIDATE read:\n" + json.dumps(read_to_dict(candidate), ensure_ascii=False)
        + "\n\nGOLD-STANDARD read (voice/recipe reference):\n"
        + json.dumps(read_to_dict(golden), ensure_ascii=False)
    )
    resp = client.messages.parse(
        model=model,
        max_tokens=2000,
        thinking={"type": "adaptive"},
        system=[{"type": "text", "text": _JUDGE_SYSTEM, "cache_control": {"type": "ephemeral"}}],
        messages=[{"role": "user", "content": user}],
        output_format=JudgeVerdict,
    )
    return resp.parsed_output
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/test_judge.py -q`
Expected: PASS (2 tests).

- [ ] **Step 5: Commit**

```bash
git add src/openinterests/judge.py tests/test_judge.py
git commit -m "feat: LLM-judge for copywriter quality (accuracy/recipe/voice vs gold)"
```

---

### Task 9: `scripts/eval_copywriter.py` — dev scorecard

**Files:**
- Create: `scripts/eval_copywriter.py`
- Test: `tests/test_eval_script.py`

**Interfaces:**
- Consumes: `copywriter.generate_read`, `judge.judge_read`, `prompt.*`, `pointer_index.flatten_state`, `read.load_read`.
- Produces: a runnable dev tool (real API) `python scripts/eval_copywriter.py <state.json>`; and a helper `build_prompts_for(state, state_path) -> (system_blocks, user_text)` importable for the test.

- [ ] **Step 1: Write the failing test** (`tests/test_eval_script.py`)

```python
import importlib.util
import json
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
FIX = REPO / "tests" / "fixtures"


def _load_module():
    spec = importlib.util.spec_from_file_location("eval_copywriter", REPO / "scripts" / "eval_copywriter.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_build_prompts_for_assembles_cached_system_and_user():
    mod = _load_module()
    state = json.loads((FIX / "2026-07-16-1228Z-state.json").read_text(encoding="utf-8"))
    system_blocks, user_text = mod.build_prompts_for(state, str(FIX / "2026-07-16-1228Z-state.json"))
    assert system_blocks[-1].get("cache_control")           # cached prefix
    assert "structure.vp_week.poc = 64100" in user_text     # pointer index present
    assert "auction-market" in user_text
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/test_eval_script.py -q`
Expected: FAIL (`FileNotFoundError` on the script).

- [ ] **Step 3: Write the implementation** (`scripts/eval_copywriter.py`)

```python
#!/usr/bin/env python3
"""Dev scorecard: generate a read from a state, judge it vs the elevated gold. Needs ANTHROPIC_API_KEY."""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from openinterests.read import load_read                        # noqa: E402
from openinterests.pointer_index import flatten_state           # noqa: E402
from openinterests.prompt import (                              # noqa: E402
    build_system_prompt, build_user_prompt, format_pointer_index,
)
from openinterests.copywriter import generate_read             # noqa: E402
from openinterests.judge import judge_read, verdict_passed     # noqa: E402

REPO = Path(__file__).resolve().parent.parent
LEXICON = (REPO / "docs" / "LEXICON.md").read_text(encoding="utf-8")
RUBRIC = (REPO / "docs" / "voice-rubric.md").read_text(encoding="utf-8")
EXEMPLAR_STATE = (REPO / "tests" / "fixtures" / "2026-07-16-1228Z-state.json").read_text(encoding="utf-8")
EXEMPLAR_READ = (REPO / "exemplars" / "BTC-auction-2026-07-16-1228Z.read.json").read_text(encoding="utf-8")


def build_prompts_for(state: dict, state_path: str):
    system_blocks = build_system_prompt(LEXICON, RUBRIC, EXEMPLAR_STATE, EXEMPLAR_READ)
    index_text = format_pointer_index(flatten_state(state))
    user_text = build_user_prompt(
        json.dumps(state, ensure_ascii=False), index_text,
        asset="BTC", cadence="daily-pre-asia", lens="auction-market",
    )
    return system_blocks, user_text


def main(argv=None) -> int:
    import anthropic

    args = argv if argv is not None else sys.argv[1:]
    if not args:
        print("usage: eval_copywriter.py <state.json>")
        return 2
    state_path = args[0]
    state = json.loads(Path(state_path).read_text(encoding="utf-8"))
    client = anthropic.Anthropic()

    system_blocks, user_text = build_prompts_for(state, state_path)
    result = generate_read(state, state_path, client=client,
                           system_blocks=system_blocks, user_text=user_text)
    print(f"generate: ok={result.ok} attempts={result.attempts}")
    if not result.ok:
        for v in result.violations:
            print("  -", v)
        return 1

    gold = load_read(REPO / "exemplars" / "BTC-auction-2026-07-16-1228Z.read.json")
    verdict = judge_read(result.read, state, gold, client=client)
    print(f"judge: accuracy={verdict.accuracy} recipe={verdict.recipe} voice={verdict.voice} "
          f"pass={verdict_passed(verdict)}")
    print("notes:", verdict.notes)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/test_eval_script.py -q`
Expected: PASS (the test only exercises `build_prompts_for`, no API).

- [ ] **Step 5: Commit**

```bash
git add scripts/eval_copywriter.py tests/test_eval_script.py
git commit -m "feat: eval_copywriter dev scorecard (generate + judge)"
```

---

### Task 10: Opt-in live smoke test

**Files:**
- Create: `tests/test_copywriter_live.py`

**Interfaces:**
- Consumes: everything above + a real `anthropic.Anthropic()` client. Skips entirely without `ANTHROPIC_API_KEY`.

- [ ] **Step 1: Write the test** (`tests/test_copywriter_live.py`)

```python
import importlib.util
import json
import os
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
FIX = REPO / "tests" / "fixtures"

pytestmark = pytest.mark.skipif(
    not os.environ.get("ANTHROPIC_API_KEY"),
    reason="live copywriter test needs ANTHROPIC_API_KEY (opt-in)",
)


def _eval_mod():
    spec = importlib.util.spec_from_file_location("eval_copywriter", REPO / "scripts" / "eval_copywriter.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_live_generate_passes_gates():
    import anthropic
    from openinterests.copywriter import generate_read

    state_path = str(FIX / "2026-07-16-1228Z-state.json")
    state = json.loads(Path(state_path).read_text(encoding="utf-8"))
    system_blocks, user_text = _eval_mod().build_prompts_for(state, state_path)

    result = generate_read(state, state_path, client=anthropic.Anthropic(),
                           system_blocks=system_blocks, user_text=user_text)
    assert result.ok, result.violations
```

- [ ] **Step 2: Run it to confirm it skips cleanly with no key**

Run: `python3 -m pytest tests/test_copywriter_live.py -q`
Expected: `1 skipped` (no `ANTHROPIC_API_KEY`). With a key set, it runs and should PASS.

- [ ] **Step 3: Run the whole default suite**

Run: `python3 -m pytest -q`
Expected: all prior tests PASS; the live test shows as skipped. No regressions in the read-schema spike's tests.

- [ ] **Step 4: Commit**

```bash
git add tests/test_copywriter_live.py
git commit -m "test: opt-in live copywriter smoke test (skips without API key)"
```

---

## Self-Review

**1. Spec coverage** (design doc → task):
- §3 structured output (Pydantic mirror + conversion) → Task 4.
- §4 prompt (cached system: lexicon/recipe/rubric/anchors/schema/few-shot; user: state+pointer index+directive; repair) → Task 6 (+ pointer index Task 5).
- §5 voice pipeline (rubric from desks; elevated in-house exemplar; golden fixture untouched) → Tasks 2 & 3.
- §2/§4 self-repair loop (validate_read + lint, max 3, human fallback) → Task 7.
- §6 LLM-judge → Task 8; dev scorecard → Task 9.
- §7 model/caching (opus-4-8, adaptive, one cache breakpoint) → Task 6 (breakpoint) + Task 7 (call).
- §8 module structure + new deps → Task 1 + files across tasks.
- §9 testing (mock the boundary; opt-in live) → Tasks 7, 8, 10.
- Out of scope (adapters, X renderer, lens/cadence settings, fine-tuning) → not built. ✓

**2. Placeholder scan:** No TBD/TODO. The two content tasks (2, 3) carry complete deliverable skeletons + strong gate tests (rubric structure; exemplar atoms-identical + validate + lint). Every code task has full code. ✓

**3. Type consistency:** `ReadModel`/`read_from_model`/`read_to_model` (Task 4) used verbatim in Tasks 7. `generate_read(state, state_path, *, client, system_blocks, user_text, model, max_attempts)` and `CopywriterResult(read, ok, attempts, violations, transcript)` defined in Task 7, consumed in Tasks 9 & 10. `build_system_prompt/build_user_prompt/format_pointer_index/build_repair_message` (Task 6) used in Task 9 and inside Task 7 (repair). `flatten_state` (Task 5) used in Task 9. `judge_read`/`verdict_passed`/`JudgeVerdict` (Task 8) used in Task 9. The gate is `validate_read + run_lint` everywhere. ✓

*Note vs the design's §8 module list:* the design listed `prompt.py` building the user prompt; the plan puts the exemplar/lexicon file loading in the eval script's `build_prompts_for` (Task 9) rather than inside `prompt.py`, keeping `prompt.py` a pure, file-IO-free builder (more testable). Behavior unchanged.
