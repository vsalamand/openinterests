# OpenInterests read-schema Spike — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Prove a hand-authored, format-free `read` can deterministically reproduce a real, lint-passing long-form market brief, with full number provenance and a rating capture wired in.

**Architecture:** Three isolated units — a hybrid `read` (prose + provenance-bound number atoms), a pure-template long-form renderer, and the BTCEdge blocking lint vendored unchanged. The read is hand-authored for the spike (the LLM copywriter is out of scope); the renderer never generates language, so the whole spike is deterministic and snapshot-testable. See design: `docs/superpowers/specs/2026-07-17-openinterests-read-schema-design.md`.

**Tech Stack:** Python 3.9+, standard library only at runtime, `pytest` (dev), `git`.

## Global Constraints

- Runtime dependencies: **standard library only**. `pytest` is the only dev dependency.
- Python floor: **`requires-python = ">=3.9"`**. Every module starts with `from __future__ import annotations`.
- Reuse over rewrite: **`scripts/brief_lint.py` and `docs/LEXICON.md` are vendored from BTCEdge UNCHANGED.** Do not edit them.
- The lint runs as `python3 scripts/brief_lint.py <brief> --state <state.json>` from the repo root; it reads `../docs/LEXICON.md` relative to `scripts/`. Preserve that layout.
- **Invariant:** every number in the `read` (and in any rendered output) must trace to the facts file. A number with no state origin is a failure, never a warning.
- Rounding rule (verbatim from the lint): a number matches a state value if the state value is within **half a unit of the number's displayed precision** (decimals if present, else trailing zeros), comparing absolute values.
- Reads are **descriptive**: no prediction, no first person, no personal bias (enforced by the vendored lint).
- Source fixtures are copied from `/Users/vsalamand/Claude/BTCEdge`: `data/2026-07-16-1228Z-state.json` and `briefs/2026-07-16-1228Z-EN.md` (verified `PASS` under the lint).
- Commit after every task with a green test suite.

---

## File Structure

```
openinterests/
  pyproject.toml                          # project metadata + pytest config (pythonpath=src)
  scripts/brief_lint.py                   # VENDORED, unchanged
  docs/LEXICON.md                         # VENDORED, unchanged
  src/openinterests/
    __init__.py
    pointers.py                           # resolve_pointer, tolerance, matches, num_key, prose_number_tokens
    read.py                               # dataclasses (Atom, Meta, Validity, Block, Level, VisualSpec, Read) + load/dump
    validate.py                           # validate_structure / _provenance / _reconciliation / validate_read
    renderers/__init__.py
    renderers/long_form.py                # render_long_form(read) -> str  (pure)
    rating.py                             # prompt_read_rating / prompt_heldup / append_rating / load_ratings / rolling_summary
    __main__.py                           # `python -m openinterests render ...`
  tests/
    fixtures/2026-07-16-1228Z-state.json         # copied
    fixtures/2026-07-16-1228Z-original-brief.md  # copied (coverage reference)
    fixtures/2026-07-16-1228Z-read.json          # hand-authored golden read
    test_pointers.py test_read_schema.py test_validate.py
    test_long_form_renderer.py test_lint_integration.py test_coverage.py
    test_rating.py test_cli.py
  data/                                   # ratings.jsonl created at runtime
```

---

### Task 1: Project scaffold + vendored lint + fixtures

**Files:**
- Create: `pyproject.toml`, `src/openinterests/__init__.py`, `src/openinterests/renderers/__init__.py`, `tests/__init__.py`
- Copy: `scripts/brief_lint.py`, `docs/LEXICON.md`, `tests/fixtures/2026-07-16-1228Z-state.json`, `tests/fixtures/2026-07-16-1228Z-original-brief.md` (all from `/Users/vsalamand/Claude/BTCEdge`)
- Test: `tests/test_lint_integration.py` (smoke portion only in this task)

**Interfaces:**
- Consumes: nothing.
- Produces: a runnable repo layout; the vendored lint invokable at `scripts/brief_lint.py`.

- [ ] **Step 1: Create the directory layout and copy vendored files + fixtures**

```bash
cd /Users/vsalamand/Claude/openinterests
mkdir -p src/openinterests/renderers tests/fixtures data
cp /Users/vsalamand/Claude/BTCEdge/scripts/brief_lint.py scripts/brief_lint.py
cp /Users/vsalamand/Claude/BTCEdge/docs/LEXICON.md docs/LEXICON.md
cp /Users/vsalamand/Claude/BTCEdge/data/2026-07-16-1228Z-state.json tests/fixtures/2026-07-16-1228Z-state.json
cp /Users/vsalamand/Claude/BTCEdge/briefs/2026-07-16-1228Z-EN.md tests/fixtures/2026-07-16-1228Z-original-brief.md
touch src/openinterests/__init__.py src/openinterests/renderers/__init__.py tests/__init__.py
```

Note: `scripts/` and `docs/` already exist (docs holds the specs/plans). The `cp` places `brief_lint.py` under `scripts/` and `LEXICON.md` under `docs/`, so the lint's `../docs/LEXICON.md` assumption holds.

- [ ] **Step 2: Create `pyproject.toml`**

```toml
[project]
name = "openinterests"
version = "0.1.0"
description = "Configurable market-read engine"
requires-python = ">=3.9"

[build-system]
requires = ["setuptools>=61"]
build-backend = "setuptools.build_meta"

[tool.setuptools.packages.find]
where = ["src"]

[tool.pytest.ini_options]
pythonpath = ["src"]
testpaths = ["tests"]
```

- [ ] **Step 3: Write the smoke test** (`tests/test_lint_integration.py`)

```python
from __future__ import annotations
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
FIX = REPO / "tests" / "fixtures"
LINT = REPO / "scripts" / "brief_lint.py"


def _run_lint(brief_path: Path, state_path: Path):
    return subprocess.run(
        [sys.executable, str(LINT), str(brief_path), "--state", str(state_path)],
        capture_output=True, text=True,
    )


def test_vendored_lint_passes_original_brief():
    res = _run_lint(
        FIX / "2026-07-16-1228Z-original-brief.md",
        FIX / "2026-07-16-1228Z-state.json",
    )
    assert res.returncode == 0, res.stdout + res.stderr
    assert "PASS" in res.stdout
```

- [ ] **Step 4: Run the smoke test to verify it passes**

Run: `cd /Users/vsalamand/Claude/openinterests && python3 -m pytest tests/test_lint_integration.py -v`
Expected: PASS (`test_vendored_lint_passes_original_brief`). If pytest is missing: `python3 -m pip install pytest`.

- [ ] **Step 5: Commit**

```bash
git add -A
git commit -m "chore: scaffold openinterests; vendor lint + lexicon + fixtures"
```

---

### Task 2: `pointers.py` — pointer resolution & number semantics

**Files:**
- Create: `src/openinterests/pointers.py`
- Test: `tests/test_pointers.py`

**Interfaces:**
- Consumes: nothing.
- Produces:
  - `resolve_pointer(state: dict, pointer: str) -> Any` — dotted path (`"a.b.0"`); raises `KeyError`/`IndexError`/`ValueError` if unresolvable.
  - `tolerance(display: str) -> float` — half a unit at `display`'s precision.
  - `matches(display: str, value: float, state_value) -> bool` — abs-value match within tolerance.
  - `num_key(token: str) -> str` — normalized number key (strips signs/commas/`%`/`$`, keeps digits/`.`/`k`).
  - `prose_number_tokens(text: str) -> list[str]` — raw number tokens in prose, skipping times/dates/durations.

- [ ] **Step 1: Write the failing test** (`tests/test_pointers.py`)

```python
from __future__ import annotations
import json
from pathlib import Path

import pytest

from openinterests.pointers import (
    resolve_pointer, tolerance, matches, num_key, prose_number_tokens,
)

FIX = Path(__file__).resolve().parent / "fixtures"
STATE = json.loads((FIX / "2026-07-16-1228Z-state.json").read_text(encoding="utf-8"))


def test_resolve_nested_and_array():
    assert resolve_pointer(STATE, "structure.vp_week.poc") == 64100
    assert resolve_pointer(STATE, "structure.last_4h_closes.0") == 64200
    assert resolve_pointer(STATE, "structure.last_4h_closes.2") == 64121


def test_resolve_missing_raises():
    with pytest.raises((KeyError, IndexError, ValueError)):
        resolve_pointer(STATE, "structure.nope")


def test_tolerance_precision():
    assert tolerance("64,100") == 50.0        # trailing-zero hundreds -> half unit
    assert tolerance("0.0044") == pytest.approx(0.00005)
    assert tolerance("2.0") == pytest.approx(0.05)
    assert tolerance("27.5k") == 50.0


def test_matches_abs_and_tolerance():
    assert matches("27.5k", 27500, 27519) is True       # within half unit (50)
    assert matches("3.1", 3.1, -3.1) is True             # abs values
    assert matches("−0.07", 0.07, -0.072) is True        # unicode minus + tolerance
    assert matches("64,100", 64100, 64500) is False


def test_num_key_normalizes():
    assert num_key("64,100") == "64100"
    assert num_key("−1.1k") == "1.1k"
    assert num_key("+1,000") == "1000"
    assert num_key("±2.0%") == "2.0"


def test_prose_number_tokens_skips_times_and_durations():
    toks = prose_number_tokens("Funding 0.0044% per 8h at 12:30 UTC, OI down 3.1% in 24h; 64,100 POC.")
    keys = {num_key(t) for t in toks}
    assert "0.0044" in keys
    assert "3.1" in keys
    assert "64100" in keys
    assert "8" not in keys and "12" not in keys and "24" not in keys
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/test_pointers.py -v`
Expected: FAIL (`ModuleNotFoundError: openinterests.pointers`).

- [ ] **Step 3: Write the implementation** (`src/openinterests/pointers.py`)

```python
"""Pointer resolution and number semantics.

`tolerance`, `matches`, and the token skip-list mirror the rounding rule in
scripts/brief_lint.py so read-level checks use the same notion of "a number"
the output lint enforces.
"""
from __future__ import annotations

import re
from typing import Any


def resolve_pointer(state: dict, pointer: str) -> Any:
    cur: Any = state
    for part in pointer.split("."):
        if isinstance(cur, list):
            cur = cur[int(part)]  # may raise IndexError/ValueError
        else:
            cur = cur[part]       # may raise KeyError
    return cur


def num_key(token: str) -> str:
    """Normalized comparison key: keep digits, dot, and 'k'; drop signs/commas/%/$."""
    return re.sub(r"[^0-9.k]", "", token.lower())


def tolerance(display: str) -> float:
    """Half a unit at the display's precision (decimals if any, else trailing zeros)."""
    s = num_key(display)
    mult = 1000 if s.endswith("k") else 1
    s = s.rstrip("k")
    if "." in s:
        unit = 10 ** -len(s.split(".")[1])
    else:
        tz = len(s) - len(s.rstrip("0")) if s.rstrip("0") else 0
        unit = 10 ** tz
    return (unit * mult) / 2


def matches(display: str, value: float, state_value) -> bool:
    try:
        sv = float(state_value)
    except (TypeError, ValueError):
        return False
    return abs(abs(sv) - abs(float(value))) <= tolerance(display)


_NUM_SKIP = [
    r"\d{1,2}:\d{2}", r"\d{1,2}(?::\d{2})?\s*(?:am|pm)", r"\b20\d\d\b",
    r"\d+[\-‑]?(?:hour|day|week|month|minute)s?\b", r"\b\d+[hdwm]\b",
    r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s+\d{1,2}",
    r"\b\d{1,2}[dD]\b", r"\bv\d[\d.]*\b", r"\b\d+x\b",
]
_NUM_RE = re.compile(r"[±$+\-]?\d[\d,]*(?:\.\d+)?k?%?")


def prose_number_tokens(text: str) -> list:
    masked = text
    for pat in _NUM_SKIP:
        masked = re.sub(pat, " ", masked, flags=re.I)
    out = []
    for m in _NUM_RE.finditer(masked):
        raw = m.group(0)
        core = num_key(raw).rstrip("k")
        if not core or core == ".":
            continue
        out.append(raw)
    return out
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/test_pointers.py -v`
Expected: PASS (6 tests).

- [ ] **Step 5: Commit**

```bash
git add src/openinterests/pointers.py tests/test_pointers.py
git commit -m "feat: pointer resolution and number semantics"
```

---

### Task 3: `read.py` — the hybrid `read` dataclasses

**Files:**
- Create: `src/openinterests/read.py`
- Test: `tests/test_read_schema.py`

**Interfaces:**
- Consumes: nothing.
- Produces:
  - Dataclasses `Atom(value, display, pointer)`, `Meta(...)`, `Validity(snapshot, horizon, spot_display)`, `Block(prose, atoms)`, `Level(direction, trigger, distance_pct, spot_ref, prose_chain, guardrail, atoms)`, `VisualSpec(kind, source, caption)`, `Read(meta, bias, validity, verdict, story, levels, visuals)`.
  - `read_from_dict(d: dict) -> Read`, `read_to_dict(read: Read) -> dict`, `load_read(path) -> Read`, `dump_read(read, path) -> None`.

- [ ] **Step 1: Write the failing test** (`tests/test_read_schema.py`)

```python
from __future__ import annotations

from openinterests.read import read_from_dict, read_to_dict, Read, Atom

MINIMAL = {
    "meta": {
        "asset": "BTC", "timestamp": "2026-07-16T12:28Z", "lens": "auction-market",
        "cadence": "daily-pre-asia", "state_path": "data/x-state.json",
        "lexicon_version": "0.4", "datetime_display": "Jul 16, 2026, 12:28 UTC",
        "frame_note": "AMT frame",
    },
    "bias": "Balance into the print",
    "validity": {"snapshot": "S.", "horizon": "H.", "spot_display": "Spot $64,146."},
    "verdict": {"prose": "V at 64,100.",
                "atoms": [{"value": 64100, "display": "64,100", "pointer": "structure.vp_week.poc"}]},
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
    assert read_to_dict(read) == MINIMAL
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/test_read_schema.py -v`
Expected: FAIL (`ModuleNotFoundError: openinterests.read`).

- [ ] **Step 3: Write the implementation** (`src/openinterests/read.py`)

```python
from __future__ import annotations

import json
from dataclasses import dataclass, field, asdict
from pathlib import Path


@dataclass
class Atom:
    value: float
    display: str
    pointer: str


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


@dataclass
class Validity:
    snapshot: str
    horizon: str
    spot_display: str


@dataclass
class Block:
    prose: str
    atoms: list = field(default_factory=list)  # list[Atom]


@dataclass
class Level:
    direction: str  # "up" | "down"
    trigger: Atom
    distance_pct: Atom
    spot_ref: Atom
    prose_chain: str
    guardrail: str
    atoms: list = field(default_factory=list)  # list[Atom]


@dataclass
class VisualSpec:
    kind: str
    source: list = field(default_factory=list)  # list[str]
    caption: str = ""


@dataclass
class Read:
    meta: Meta
    bias: str
    validity: Validity
    verdict: Block
    story: list = field(default_factory=list)   # list[Block]
    levels: list = field(default_factory=list)  # list[Level]
    visuals: list = field(default_factory=list)  # list[VisualSpec]


def _atom(d: dict) -> Atom:
    return Atom(value=d["value"], display=d["display"], pointer=d["pointer"])


def _block(d: dict) -> Block:
    return Block(prose=d["prose"], atoms=[_atom(a) for a in d.get("atoms", [])])


def _level(d: dict) -> Level:
    return Level(
        direction=d["direction"],
        trigger=_atom(d["trigger"]),
        distance_pct=_atom(d["distance_pct"]),
        spot_ref=_atom(d["spot_ref"]),
        prose_chain=d["prose_chain"],
        guardrail=d["guardrail"],
        atoms=[_atom(a) for a in d.get("atoms", [])],
    )


def read_from_dict(d: dict) -> Read:
    return Read(
        meta=Meta(**d["meta"]),
        bias=d["bias"],
        validity=Validity(**d["validity"]),
        verdict=_block(d["verdict"]),
        story=[_block(b) for b in d.get("story", [])],
        levels=[_level(l) for l in d.get("levels", [])],
        visuals=[VisualSpec(kind=v["kind"], source=list(v.get("source", [])),
                            caption=v.get("caption", "")) for v in d.get("visuals", [])],
    )


def read_to_dict(read: Read) -> dict:
    return asdict(read)


def load_read(path) -> Read:
    return read_from_dict(json.loads(Path(path).read_text(encoding="utf-8")))


def dump_read(read: Read, path) -> None:
    Path(path).write_text(
        json.dumps(read_to_dict(read), ensure_ascii=False, indent=2), encoding="utf-8"
    )
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/test_read_schema.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/openinterests/read.py tests/test_read_schema.py
git commit -m "feat: hybrid read schema (dataclasses + serialization)"
```

---

### Task 4: `validate.py` — structural, provenance & reconciliation checks

**Files:**
- Create: `src/openinterests/validate.py`
- Test: `tests/test_validate.py`

**Interfaces:**
- Consumes: `openinterests.read` (`Read`, `Block`, `Level`), `openinterests.pointers` (`resolve_pointer`, `matches`, `num_key`, `prose_number_tokens`).
- Produces:
  - `validate_structure(read: Read) -> list[str]`
  - `validate_provenance(read: Read, state: dict) -> list[str]`
  - `validate_reconciliation(read: Read) -> list[str]`
  - `validate_read(read: Read, state: dict) -> list[str]` (concatenation; empty = valid)

- [ ] **Step 1: Write the failing test** (`tests/test_validate.py`)

```python
from __future__ import annotations
import copy
import json
from pathlib import Path

from openinterests.read import read_from_dict
from openinterests.validate import (
    validate_structure, validate_provenance, validate_reconciliation, validate_read,
)

FIX = Path(__file__).resolve().parent / "fixtures"
STATE = json.loads((FIX / "2026-07-16-1228Z-state.json").read_text(encoding="utf-8"))

GOOD = {
    "meta": {"asset": "BTC", "timestamp": "2026-07-16T12:28Z", "lens": "auction-market",
             "cadence": "daily-pre-asia", "state_path": "data/x-state.json",
             "lexicon_version": "0.4", "datetime_display": "d", "frame_note": "AMT frame"},
    "bias": "Balance",
    "validity": {"snapshot": "S.", "horizon": "H.", "spot_display": "Spot $64,146."},
    "verdict": {"prose": "Balancing on the weekly point of control at 64,100.",
                "atoms": [{"value": 64100, "display": "64,100", "pointer": "structure.vp_week.poc"}]},
    "story": [
        {"prose": "Dip to 63,843 held.",
         "atoms": [{"value": 63843, "display": "63,843", "pointer": "structure.day_low"}]},
        {"prose": "OI down 3.1% in 24h.",
         "atoms": [{"value": 3.1, "display": "3.1", "pointer": "perps.oi_d24h_pct"}]},
    ],
    "levels": [
        {"direction": "up",
         "trigger": {"value": 65450, "display": "65,450", "pointer": "levels.bull_trigger_usd"},
         "distance_pct": {"value": 2.0, "display": "2.0", "pointer": "derived.dist_up_pct"},
         "spot_ref": {"value": 64146, "display": "64,146", "pointer": "structure.spot_usd"},
         "prose_chain": "Buying >= 1,000 BTC.",
         "guardrail": "4-hour candle close.",
         "atoms": [{"value": 1000, "display": "1,000", "pointer": "levels.spot_buy_confirm_btc"}]},
        {"direction": "down",
         "trigger": {"value": 63700, "display": "63,700", "pointer": "levels.bear_trigger_usd"},
         "distance_pct": {"value": 0.7, "display": "0.7", "pointer": "derived.dist_dn_pct"},
         "spot_ref": {"value": 64146, "display": "64,146", "pointer": "structure.spot_usd"},
         "prose_chain": "Stops near 63,700.",
         "guardrail": "A magnet is not a target.",
         "atoms": []},
    ],
    "visuals": [],
}


def test_good_read_passes():
    read = read_from_dict(GOOD)
    assert validate_structure(read) == []
    assert validate_provenance(read, STATE) == []
    assert validate_reconciliation(read) == []
    assert validate_read(read, STATE) == []


def test_missing_down_level_fails_structure():
    d = copy.deepcopy(GOOD)
    d["levels"] = [d["levels"][0]]  # only "up"
    errs = validate_structure(read_from_dict(d))
    assert any("down" in e for e in errs)


def test_mislabeled_atom_fails_provenance():
    d = copy.deepcopy(GOOD)
    # value 64100 is real, but point it at a field holding a different value
    d["verdict"]["atoms"][0]["pointer"] = "structure.pdh"  # 65590, not 64100
    errs = validate_provenance(read_from_dict(d), STATE)
    assert any("mismatch" in e for e in errs)


def test_unresolvable_pointer_fails_provenance():
    d = copy.deepcopy(GOOD)
    d["verdict"]["atoms"][0]["pointer"] = "structure.does_not_exist"
    errs = validate_provenance(read_from_dict(d), STATE)
    assert any("does not resolve" in e for e in errs)


def test_undeclared_prose_number_fails_reconciliation():
    d = copy.deepcopy(GOOD)
    d["story"][0]["prose"] = "Dip to 63,843 held; funding 0.0044% per 8h."  # 0.0044 not declared
    errs = validate_reconciliation(read_from_dict(d))
    assert any("0.0044" in e for e in errs)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/test_validate.py -v`
Expected: FAIL (`ModuleNotFoundError: openinterests.validate`).

- [ ] **Step 3: Write the implementation** (`src/openinterests/validate.py`)

```python
from __future__ import annotations

from openinterests.read import Read, Level
from openinterests.pointers import (
    resolve_pointer, matches, num_key, prose_number_tokens,
)


def _level_atoms(level: Level) -> list:
    return [level.trigger, level.distance_pct, level.spot_ref] + list(level.atoms)


def _iter_atoms(read: Read):
    for a in read.verdict.atoms:
        yield a
    for b in read.story:
        for a in b.atoms:
            yield a
    for l in read.levels:
        for a in _level_atoms(l):
            yield a


def _iter_blocks(read: Read):
    yield "verdict", read.verdict.prose, read.verdict.atoms
    for i, b in enumerate(read.story):
        yield f"story[{i}]", b.prose, b.atoms
    for i, l in enumerate(read.levels):
        yield f"level[{i}]", l.prose_chain, _level_atoms(l)


def validate_structure(read: Read) -> list:
    v = []
    if len(read.story) < 2:
        v.append(f"[structure] story has {len(read.story)} block(s), need >= 2")
    dirs = [l.direction for l in read.levels]
    if "up" not in dirs:
        v.append("[structure] no 'up' level")
    if "down" not in dirs:
        v.append("[structure] no 'down' level")
    for i, l in enumerate(read.levels):
        if not l.prose_chain.strip():
            v.append(f"[structure] level[{i}] missing prose_chain")
        if not l.guardrail.strip():
            v.append(f"[structure] level[{i}] missing guardrail")
    return v


def validate_provenance(read: Read, state: dict) -> list:
    v = []
    for atom in _iter_atoms(read):
        try:
            sv = resolve_pointer(state, atom.pointer)
        except (KeyError, IndexError, ValueError):
            v.append(f"[provenance] pointer «{atom.pointer}» does not resolve in state")
            continue
        if not matches(atom.display, atom.value, sv):
            v.append(
                f"[provenance] atom «{atom.display}» value mismatch: "
                f"pointer «{atom.pointer}» holds {sv}"
            )
    return v


def validate_reconciliation(read: Read) -> list:
    v = []
    for label, prose, atoms in _iter_blocks(read):
        declared = {num_key(a.display) for a in atoms}
        for tok in prose_number_tokens(prose):
            if num_key(tok) not in declared:
                v.append(f"[reconcile] number «{tok}» in {label} prose is not a declared atom")
    return v


def validate_read(read: Read, state: dict) -> list:
    return (
        validate_structure(read)
        + validate_provenance(read, state)
        + validate_reconciliation(read)
    )
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/test_validate.py -v`
Expected: PASS (5 tests).

- [ ] **Step 5: Commit**

```bash
git add src/openinterests/validate.py tests/test_validate.py
git commit -m "feat: read validator (structure, provenance, reconciliation)"
```

---

### Task 5: The golden read fixture + validation proof

**Files:**
- Create: `tests/fixtures/2026-07-16-1228Z-read.json`
- Test: add `test_golden_read_is_valid` to `tests/test_validate.py`

**Interfaces:**
- Consumes: `load_read`, `validate_read`.
- Produces: `tests/fixtures/2026-07-16-1228Z-read.json` — the hand-authored read used by the renderer, lint, and coverage tasks.

- [ ] **Step 1: Write the failing test** (append to `tests/test_validate.py`)

```python
from openinterests.read import load_read  # add to imports at top


def test_golden_read_is_valid():
    read = load_read(FIX / "2026-07-16-1228Z-read.json")
    assert validate_read(read, STATE) == []
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/test_validate.py::test_golden_read_is_valid -v`
Expected: FAIL (`FileNotFoundError` — the golden read does not exist yet).

- [ ] **Step 3: Create the golden read** (`tests/fixtures/2026-07-16-1228Z-read.json`)

Transcribed from the reference brief; every prose number is a declared atom whose pointer value-matches the state.

```json
{
  "meta": {
    "asset": "BTC",
    "timestamp": "2026-07-16T12:28Z",
    "lens": "auction-market",
    "cadence": "daily-pre-asia",
    "state_path": "data/2026-07-16-1228Z-state.json",
    "lexicon_version": "0.4",
    "datetime_display": "Jul 16, 2026, 12:28 UTC (8:28am ET)",
    "frame_note": "AMT frame"
  },
  "validity": {
    "snapshot": "Snapshot taken minutes before the US retail sales print (12:30 UTC, 8:30am ET).",
    "horizon": "Valid through the print reaction, then tomorrow's weekly options expiry at 08:00 UTC.",
    "spot_display": "Spot $64,146 (Binance)."
  },
  "bias": "Balance into the print, map unchanged",
  "verdict": {
    "prose": "The auction spent the morning balancing on the weekly point of control at 64,100. The dip to 63,843 held above the 63,700 trigger, leverage pressure eased, and the market goes into the catalyst balanced, with ±2.0% priced.",
    "atoms": [
      {"value": 64100, "display": "64,100", "pointer": "structure.vp_week.poc"},
      {"value": 63843, "display": "63,843", "pointer": "structure.day_low"},
      {"value": 63700, "display": "63,700", "pointer": "levels.bear_trigger_usd"},
      {"value": 2.0, "display": "2.0", "pointer": "derived.breakeven_display_pct"}
    ]
  },
  "story": [
    {
      "prose": "The morning tested the balance and resolved nothing. A dip to 63,843 held above the 63,700 stops and rotated back into value: tested, not broken. The last three 4-hour candle closes all sit on top of the weekly POC (64,200 · 64,227 · 64,121).",
      "atoms": [
        {"value": 63843, "display": "63,843", "pointer": "structure.day_low"},
        {"value": 63700, "display": "63,700", "pointer": "levels.bear_trigger_usd"},
        {"value": 64200, "display": "64,200", "pointer": "structure.last_4h_closes.0"},
        {"value": 64227, "display": "64,227", "pointer": "structure.last_4h_closes.1"},
        {"value": 64121, "display": "64,121", "pointer": "structure.last_4h_closes.2"}
      ]
    },
    {
      "prose": "Pressure eased into the catalyst. Funding cooled from this morning's spike to 0.0044% per 8h, taker buy/sell is near even at 0.96, and open interest is down 3.1% in 24h: trimming, not adding. Spot still sells (CVD −1.1k BTC / 24h) and the US discount persists at −0.07%. Whichever way the print resolves, the map is unchanged: below, the 63,700 stops, the 63,400 value-area low, the 63,000 max pain (the settlement price that costs option holders the most, the magnet into tomorrow's expiry), then the 61,400 gamma flip; above, the 65,400 weekly value-area high and the 65,450 trigger.",
      "atoms": [
        {"value": 0.0044, "display": "0.0044", "pointer": "perps.funding_8h_pct"},
        {"value": 0.96, "display": "0.96", "pointer": "perps.taker_4h"},
        {"value": 3.1, "display": "3.1", "pointer": "perps.oi_d24h_pct"},
        {"value": 1100, "display": "−1.1k", "pointer": "spot.cvd_24h_btc"},
        {"value": 0.07, "display": "−0.07", "pointer": "spot.coinbase_premium_pct"},
        {"value": 63700, "display": "63,700", "pointer": "levels.bear_trigger_usd"},
        {"value": 63400, "display": "63,400", "pointer": "structure.vp_week.val"},
        {"value": 63000, "display": "63,000", "pointer": "options.max_pain_jul17"},
        {"value": 61400, "display": "61,400", "pointer": "options.flip_display"},
        {"value": 65400, "display": "65,400", "pointer": "structure.vp_week.vah"},
        {"value": 65450, "display": "65,450", "pointer": "levels.bull_trigger_usd"}
      ]
    }
  ],
  "levels": [
    {
      "direction": "up",
      "trigger": {"value": 65450, "display": "65,450", "pointer": "levels.bull_trigger_usd"},
      "distance_pct": {"value": 2.0, "display": "2.0", "pointer": "derived.dist_up_pct"},
      "spot_ref": {"value": 64146, "display": "64,146", "pointer": "structure.spot_usd"},
      "prose_chain": "4-hour candle close above + net spot buying ≥ +1,000 BTC on the day. Yesterday topped at 65,392: tested, not broken.",
      "guardrail": "Evaluated on the 4-hour candle close. A wick doesn't count.",
      "atoms": [
        {"value": 1000, "display": "1,000", "pointer": "levels.spot_buy_confirm_btc"},
        {"value": 65392, "display": "65,392", "pointer": "levels.best_4h_candle_close_jul15"}
      ]
    },
    {
      "direction": "down",
      "trigger": {"value": 63700, "display": "63,700", "pointer": "levels.bear_trigger_usd"},
      "distance_pct": {"value": 0.7, "display": "0.7", "pointer": "derived.dist_dn_pct"},
      "spot_ref": {"value": 64146, "display": "64,146", "pointer": "structure.spot_usd"},
      "prose_chain": "The stops of the 27.5k BTC of longs opened this week near 63,700; this morning's dip came within 143 dollars and held. Below: forced selling, the 63,400 value-area low as the only shelf, the 63,000 magnet, then the 61,400 gamma flip.",
      "guardrail": "A magnet is not a target: it only pulls into tomorrow's settlement.",
      "atoms": [
        {"value": 27500, "display": "27.5k", "pointer": "perps.cohort_7d.btc"},
        {"value": 143, "display": "143", "pointer": "derived.dip_to_trigger_usd"},
        {"value": 63400, "display": "63,400", "pointer": "structure.vp_week.val"},
        {"value": 63000, "display": "63,000", "pointer": "options.max_pain_jul17"},
        {"value": 61400, "display": "61,400", "pointer": "options.flip_display"}
      ]
    }
  ],
  "visuals": [
    {"kind": "structure-levels", "source": ["structure.spot_usd", "structure.vp_week.poc"], "caption": "30-day price with key levels"},
    {"kind": "perps-panel", "source": ["perps.oi_btc", "perps.funding_8h_pct"], "caption": "OI and funding"}
  ]
}
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/test_validate.py::test_golden_read_is_valid -v`
Expected: PASS. If a `[provenance]` or `[reconcile]` error appears, the failing atom/number is named in the message — fix its pointer/display in the fixture (do not weaken the validator).

- [ ] **Step 5: Commit**

```bash
git add tests/fixtures/2026-07-16-1228Z-read.json tests/test_validate.py
git commit -m "feat: hand-authored golden read for Jul-16 12:28Z; validates clean"
```

---

### Task 6: `renderers/long_form.py` — read → brief

**Files:**
- Create: `src/openinterests/renderers/long_form.py`
- Test: `tests/test_long_form_renderer.py`

**Interfaces:**
- Consumes: `openinterests.read` (`Read`, `Level`).
- Produces: `render_long_form(read: Read) -> str` — deterministic markdown; ends with a single trailing newline.

- [ ] **Step 1: Write the failing test** (`tests/test_long_form_renderer.py`)

```python
from __future__ import annotations
from pathlib import Path

from openinterests.read import load_read
from openinterests.renderers.long_form import render_long_form

FIX = Path(__file__).resolve().parent / "fixtures"


def test_renders_required_sections_and_content():
    read = load_read(FIX / "2026-07-16-1228Z-read.json")
    md = render_long_form(read)
    assert md.startswith("# Edge Brief · Jul 16, 2026, 12:28 UTC (8:28am ET)")
    assert "## Balance into the print, map unchanged" in md
    assert "### The story" in md
    assert "### The levels that matter" in md
    assert "### Under the hood" in md
    # verdict is bold
    assert "**The auction spent the morning balancing" in md
    # level head line, verbatim shape
    assert "**↑ 65,450 · 2.0% away ($64,146 vs $65,450).**" in md
    assert "**↓ 63,700 · 0.7% away ($64,146 vs $63,700).**" in md
    # footer carries lexicon version + state path (lint requirement)
    assert "Lexicon v0.4" in md
    assert "data/2026-07-16-1228Z-state.json" in md
    assert md.endswith("\n") and not md.endswith("\n\n")


def test_render_is_deterministic():
    read = load_read(FIX / "2026-07-16-1228Z-read.json")
    assert render_long_form(read) == render_long_form(read)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/test_long_form_renderer.py -v`
Expected: FAIL (`ModuleNotFoundError: openinterests.renderers.long_form`).

- [ ] **Step 3: Write the implementation** (`src/openinterests/renderers/long_form.py`)

```python
from __future__ import annotations

from openinterests.read import Read, Level

_ARROW = {"up": "↑", "down": "↓"}


def _level_line(lv: Level) -> str:
    arrow = _ARROW.get(lv.direction, "•")
    head = (
        f"**{arrow} {lv.trigger.display} · {lv.distance_pct.display}% away "
        f"(${lv.spot_ref.display} vs ${lv.trigger.display}).**"
    )
    return f"{head} {lv.prose_chain} *{lv.guardrail}*"


def render_long_form(read: Read) -> str:
    m, v = read.meta, read.validity
    out = [
        f"# Edge Brief · {m.datetime_display}",
        "",
        f"## {read.bias}",
        f"*{v.snapshot} {v.horizon} {v.spot_display}*",
        "",
        f"**{read.verdict.prose}**",
        "",
        "### The story",
    ]
    for block in read.story:
        out.append(block.prose)
        out.append("")
    out.append("### The levels that matter")
    for lv in read.levels:
        out.append(_level_line(lv))
        out.append("")
    out.append("### Under the hood")
    if read.visuals:
        kinds = " · ".join(vs.kind for vs in read.visuals)
        out.append(f"Fixed visuals: {kinds}. Full data audit table at the bottom.")
    else:
        out.append("Full data audit table at the bottom.")
    out.append("")
    out.append(
        f"Lexicon v{m.lexicon_version} · state: `{m.state_path}` · {m.frame_note}. "
        f"*Descriptive, not investment advice.*"
    )
    return "\n".join(out).rstrip() + "\n"
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/test_long_form_renderer.py -v`
Expected: PASS (2 tests).

- [ ] **Step 5: Commit**

```bash
git add src/openinterests/renderers/long_form.py tests/test_long_form_renderer.py
git commit -m "feat: deterministic long-form renderer (read -> brief)"
```

---

### Task 7: Lint integration — the rendered brief passes the vendored lint

**Files:**
- Test: add `test_rendered_golden_brief_passes_lint` to `tests/test_lint_integration.py`

**Interfaces:**
- Consumes: `load_read`, `render_long_form`, the vendored `scripts/brief_lint.py`, the `_run_lint` helper from Task 1.
- Produces: proof that the read→render→lint chain preserves discipline end-to-end.

- [ ] **Step 1: Write the failing test** (append to `tests/test_lint_integration.py`)

```python
from openinterests.read import load_read              # add to imports
from openinterests.renderers.long_form import render_long_form  # add to imports


def test_rendered_golden_brief_passes_lint(tmp_path):
    read = load_read(FIX / "2026-07-16-1228Z-read.json")
    brief = render_long_form(read)
    out = tmp_path / "rendered.md"
    out.write_text(brief, encoding="utf-8")
    res = _run_lint(out, FIX / "2026-07-16-1228Z-state.json")
    assert res.returncode == 0, res.stdout + res.stderr
    assert "PASS" in res.stdout
```

- [ ] **Step 2: Run test to verify it fails or passes**

Run: `python3 -m pytest tests/test_lint_integration.py::test_rendered_golden_brief_passes_lint -v`
Expected: PASS (no new production code needed — this wires existing units). If it FAILS, the lint output names each violating number/term: reconcile the golden read (Task 5) or the renderer (Task 6) with the state — never edit the vendored lint.

- [ ] **Step 3: (No implementation — integration only)**

This task adds no production code; it composes Tasks 3, 5, 6 and the vendored lint.

- [ ] **Step 4: Run the full suite**

Run: `python3 -m pytest -v`
Expected: all tests PASS.

- [ ] **Step 5: Commit**

```bash
git add tests/test_lint_integration.py
git commit -m "test: rendered golden brief passes the vendored lint end-to-end"
```

---

### Task 8: Coverage — the rendered brief reproduces the original

**Files:**
- Create: `tests/test_coverage.py`
- Create (if any gap found): append to the `Schema gaps` section of the design doc

**Interfaces:**
- Consumes: `load_read`, `render_long_form`, `openinterests.pointers` (`prose_number_tokens`, `num_key`).
- Produces: proof that every state-derived number and section in the original brief appears in the rendered output; a recorded gap list otherwise.

- [ ] **Step 1: Write the failing test** (`tests/test_coverage.py`)

```python
from __future__ import annotations
from pathlib import Path

from openinterests.read import load_read
from openinterests.renderers.long_form import render_long_form
from openinterests.pointers import prose_number_tokens, num_key

FIX = Path(__file__).resolve().parent / "fixtures"


def _body(md: str) -> str:
    return md.split("Under the hood")[0]


def test_rendered_covers_original_numbers_and_sections():
    original = (FIX / "2026-07-16-1228Z-original-brief.md").read_text(encoding="utf-8")
    rendered = render_long_form(load_read(FIX / "2026-07-16-1228Z-read.json"))

    orig_keys = {num_key(t) for t in prose_number_tokens(_body(original))}
    rend_keys = {num_key(t) for t in prose_number_tokens(_body(rendered))}
    missing = orig_keys - rend_keys
    assert not missing, f"numbers in original brief missing from render: {sorted(missing)}"

    for section in ("The story", "The levels that matter"):
        assert section in rendered
```

- [ ] **Step 2: Run test to verify it fails or passes**

Run: `python3 -m pytest tests/test_coverage.py -v`
Expected: PASS. If `missing` is non-empty, each missing number is either (a) a transcription gap → add it to the golden read, or (b) something the schema genuinely cannot carry → record it in the design doc's `Schema gaps` section (§9) as `what the brief had → proposed schema change`, then adjust the test's expectation with a comment pointing at that entry.

- [ ] **Step 3: (No implementation unless a real gap is found)**

If a schema gap is recorded, that becomes an input to the next plan — it is a finding, not a spike failure.

- [ ] **Step 4: Run the full suite**

Run: `python3 -m pytest -v`
Expected: all PASS.

- [ ] **Step 5: Commit**

```bash
git add tests/test_coverage.py docs/superpowers/specs/2026-07-17-openinterests-read-schema-design.md
git commit -m "test: rendered brief reproduces original brief's numbers and sections"
```

---

### Task 9: `rating.py` — the daily read rating (Story 7)

**Files:**
- Create: `src/openinterests/rating.py`
- Test: `tests/test_rating.py`

**Interfaces:**
- Consumes: nothing (independent module).
- Produces:
  - `prompt_read_rating(run_id, asset, cadence, input_fn=input, now=None) -> dict` — keys: `ts, run_id, asset, cadence, worth_reading, trust, held_up(None), note`.
  - `prompt_heldup(run_id, input_fn=input, now=None) -> dict` — keys: `ts, run_id, held_up`.
  - `append_rating(record: dict, path=DEFAULT_RATINGS) -> None`
  - `load_ratings(path=DEFAULT_RATINGS) -> list[dict]`
  - `rolling_summary(path=DEFAULT_RATINGS, window_days=14, now=None) -> dict` — keys: `window_days, quality_rated, quality_at_target_pct, held_up_rated, held_up_at_target_pct`.
  - Module constant `DEFAULT_RATINGS = Path("data/ratings.jsonl")`.

- [ ] **Step 1: Write the failing test** (`tests/test_rating.py`)

```python
from __future__ import annotations
from datetime import datetime, timezone

from openinterests import rating


def _inputs(seq):
    it = iter(seq)
    return lambda _prompt="": next(it)


NOW = datetime(2026, 7, 16, 12, 30, tzinfo=timezone.utc)


def test_prompt_read_rating_captures_scores():
    rec = rating.prompt_read_rating(
        "2026-07-16T12:28Z", "BTC", "daily-pre-asia",
        input_fn=_inputs(["4", "5", "sharp read"]), now=NOW,
    )
    assert rec["worth_reading"] == 4
    assert rec["trust"] == 5
    assert rec["held_up"] is None
    assert rec["note"] == "sharp read"
    assert rec["ts"] == "2026-07-16T12:30Z"
    assert rec["run_id"] == "2026-07-16T12:28Z"


def test_blank_score_is_skipped():
    rec = rating.prompt_read_rating(
        "r1", "BTC", "daily-pre-asia", input_fn=_inputs(["", "", ""]), now=NOW,
    )
    assert rec["worth_reading"] is None and rec["trust"] is None and rec["note"] is None


def test_append_and_load_round_trip(tmp_path):
    path = tmp_path / "ratings.jsonl"
    rating.append_rating({"run_id": "r1", "worth_reading": 4, "trust": 4, "held_up": None}, path=path)
    rating.append_rating({"run_id": "r0", "held_up": 5}, path=path)
    recs = rating.load_ratings(path=path)
    assert len(recs) == 2 and recs[0]["run_id"] == "r1"


def test_rolling_summary_percentages(tmp_path):
    path = tmp_path / "ratings.jsonl"
    rating.append_rating({"ts": "2026-07-16T12:30Z", "worth_reading": 4, "trust": 4, "held_up": None}, path=path)
    rating.append_rating({"ts": "2026-07-15T12:30Z", "worth_reading": 3, "trust": 5, "held_up": None}, path=path)
    rating.append_rating({"ts": "2026-07-15T12:30Z", "worth_reading": None, "trust": None, "held_up": 4}, path=path)
    s = rating.rolling_summary(path=path, window_days=14, now=NOW)
    assert s["quality_rated"] == 2
    assert s["quality_at_target_pct"] == 50.0    # 1 of 2 meet WR>=4 & Trust>=4
    assert s["held_up_rated"] == 1
    assert s["held_up_at_target_pct"] == 100.0
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/test_rating.py -v`
Expected: FAIL (`ModuleNotFoundError: openinterests.rating`).

- [ ] **Step 3: Write the implementation** (`src/openinterests/rating.py`)

```python
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

DEFAULT_RATINGS = Path("data/ratings.jsonl")
_TS_FMT = "%Y-%m-%dT%H:%MZ"


def _now_iso(now=None) -> str:
    return (now or datetime.now(timezone.utc)).strftime(_TS_FMT)


def _ask_score(prompt: str, input_fn) -> "int | None":
    raw = input_fn(prompt).strip()
    if not raw:
        return None
    val = int(raw)
    if not 1 <= val <= 5:
        raise ValueError(f"score {val} out of range 1-5")
    return val


def prompt_read_rating(run_id, asset, cadence, input_fn=input, now=None) -> dict:
    wr = _ask_score("Worth reading (1-5, blank to skip): ", input_fn)
    tr = _ask_score("Trust (1-5, blank to skip): ", input_fn)
    note = input_fn("Note (optional): ").strip()
    return {
        "ts": _now_iso(now), "run_id": run_id, "asset": asset, "cadence": cadence,
        "worth_reading": wr, "trust": tr, "held_up": None, "note": note or None,
    }


def prompt_heldup(run_id, input_fn=input, now=None) -> dict:
    hu = _ask_score(f"Held up (1-5) for {run_id} (blank to skip): ", input_fn)
    return {"ts": _now_iso(now), "run_id": run_id, "held_up": hu}


def append_rating(record: dict, path=DEFAULT_RATINGS) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")


def load_ratings(path=DEFAULT_RATINGS) -> list:
    path = Path(path)
    if not path.exists():
        return []
    return [json.loads(ln) for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]


def rolling_summary(path=DEFAULT_RATINGS, window_days=14, now=None) -> dict:
    now = now or datetime.now(timezone.utc)
    cutoff = now - timedelta(days=window_days)

    def in_window(r) -> bool:
        try:
            t = datetime.strptime(r["ts"], _TS_FMT).replace(tzinfo=timezone.utc)
        except (KeyError, ValueError):
            return False
        return t >= cutoff

    recs = [r for r in load_ratings(path) if in_window(r)]
    quality = [r for r in recs if r.get("worth_reading") is not None and r.get("trust") is not None]
    quality_ok = [r for r in quality if r["worth_reading"] >= 4 and r["trust"] >= 4]
    held = [r for r in recs if r.get("held_up") is not None]
    held_ok = [r for r in held if r["held_up"] >= 4]
    return {
        "window_days": window_days,
        "quality_rated": len(quality),
        "quality_at_target_pct": round(100 * len(quality_ok) / len(quality), 1) if quality else None,
        "held_up_rated": len(held),
        "held_up_at_target_pct": round(100 * len(held_ok) / len(held), 1) if held else None,
    }
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/test_rating.py -v`
Expected: PASS (4 tests).

- [ ] **Step 5: Commit**

```bash
git add src/openinterests/rating.py tests/test_rating.py
git commit -m "feat: daily read rating capture + rolling summary"
```

---

### Task 10: `__main__.py` — CLI wiring (validate → render → lint → rate)

**Files:**
- Create: `src/openinterests/__main__.py`
- Test: `tests/test_cli.py`

**Interfaces:**
- Consumes: `load_read`, `validate_read`, `render_long_form`, `rating`, the vendored lint.
- Produces: `main(argv=None, input_fn=input) -> int`; command `render <read.json> --state <state.json> --out <brief.md> [--no-rate]`. Returns 0 on success, 1 on invalid read or lint failure.

- [ ] **Step 1: Write the failing test** (`tests/test_cli.py`)

```python
from __future__ import annotations
from pathlib import Path

from openinterests.__main__ import main

FIX = Path(__file__).resolve().parent / "fixtures"


def test_render_no_rate_writes_brief_and_passes(tmp_path):
    out = tmp_path / "brief.md"
    rc = main(
        ["render", str(FIX / "2026-07-16-1228Z-read.json"),
         "--state", str(FIX / "2026-07-16-1228Z-state.json"),
         "--out", str(out), "--no-rate"],
    )
    assert rc == 0
    text = out.read_text(encoding="utf-8")
    assert text.startswith("# Edge Brief ·")
    assert "Lexicon v0.4" in text


def test_invalid_read_returns_1(tmp_path):
    # a read whose atom points nowhere → validator blocks before render
    bad = tmp_path / "bad.json"
    good = (FIX / "2026-07-16-1228Z-read.json").read_text(encoding="utf-8")
    bad.write_text(good.replace("structure.vp_week.poc", "structure.NOPE"), encoding="utf-8")
    out = tmp_path / "brief.md"
    rc = main(
        ["render", str(bad), "--state", str(FIX / "2026-07-16-1228Z-state.json"),
         "--out", str(out), "--no-rate"],
    )
    assert rc == 1
    assert not out.exists()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/test_cli.py -v`
Expected: FAIL (`ModuleNotFoundError` / no `main`).

- [ ] **Step 3: Write the implementation** (`src/openinterests/__main__.py`)

```python
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

from openinterests.read import load_read
from openinterests.validate import validate_read
from openinterests.renderers.long_form import render_long_form
from openinterests import rating

REPO = Path(__file__).resolve().parent.parent.parent  # openinterests/ root
LINT = REPO / "scripts" / "brief_lint.py"


def _cmd_render(args, input_fn) -> int:
    read = load_read(args.read)
    state = json.loads(Path(args.state).read_text(encoding="utf-8"))

    violations = validate_read(read, state)
    if violations:
        print("READ INVALID:")
        for v in violations:
            print("  -", v)
        return 1

    brief = render_long_form(read)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(brief, encoding="utf-8")

    res = subprocess.run(
        [sys.executable, str(LINT), str(out), "--state", args.state],
        capture_output=True, text=True,
    )
    print(res.stdout.strip())
    if res.returncode != 0:
        print("LINT FAILED — brief not marked ready")
        return 1

    if not args.no_rate:
        rec = rating.prompt_read_rating(
            read.meta.timestamp, read.meta.asset, read.meta.cadence, input_fn=input_fn,
        )
        rating.append_rating(rec, path=REPO / "data" / "ratings.jsonl")

    print(f"READY: {out}")
    return 0


def main(argv=None, input_fn=input) -> int:
    parser = argparse.ArgumentParser(prog="openinterests")
    sub = parser.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("render")
    r.add_argument("read")
    r.add_argument("--state", required=True)
    r.add_argument("--out", required=True)
    r.add_argument("--no-rate", action="store_true")

    args = parser.parse_args(argv)
    if args.cmd == "render":
        return _cmd_render(args, input_fn)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/test_cli.py -v`
Expected: PASS (2 tests). Then run the whole suite: `python3 -m pytest -v` → all PASS.

- [ ] **Step 5: Commit**

```bash
git add src/openinterests/__main__.py tests/test_cli.py
git commit -m "feat: render CLI wiring validate->render->lint->rate"
```

---

## Manual end-to-end check (after Task 10)

```bash
cd /Users/vsalamand/Claude/openinterests
PYTHONPATH=src python3 -m openinterests render \
  tests/fixtures/2026-07-16-1228Z-read.json \
  --state tests/fixtures/2026-07-16-1228Z-state.json \
  --out /tmp/oi-brief.md --no-rate
# Expect: "PASS /tmp/oi-brief.md (LEXICON v0.4)" then "READY: /tmp/oi-brief.md"
cat /tmp/oi-brief.md
```

Drop `--no-rate` to exercise the rating prompts (writes to `data/ratings.jsonl`).

---

## Self-Review

**1. Spec coverage** (design doc → task):
- Read schema (§3) → Task 3; Atom/prose/level shape → Task 3, exercised by Task 5.
- Provenance + reconciliation rules (§4) → Task 4 (`validate_provenance`, `validate_reconciliation`).
- Three validation layers (§5): read validator → Task 4; output lint reuse → Tasks 1 & 7; coverage + gaps → Task 8.
- Determinism (§6) → Task 6 (`test_render_is_deterministic`) + golden fixture (Task 5).
- Module structure (§7) → Tasks 1–10 create exactly those files.
- Testing strategy (§8) → one test file per row; all present.
- Rating (Story 7) → Task 9; CLI wiring → Task 10.
- Out of scope (copywriter, X renderer, adapters, lens/cadence settings) → not built. ✓

**2. Placeholder scan:** No TBD/TODO; every code step carries complete code; the golden read is fully specified in Task 5. ✓

**3. Type consistency:** `resolve_pointer/matches/num_key/prose_number_tokens` (Task 2) are consumed with identical signatures in Task 4; `Read/Block/Level/Atom` (Task 3) used identically in Tasks 4–6 and 10; `validate_read(read, state) -> list` used in Task 10; `render_long_form(read) -> str` used in Tasks 7, 8, 10; `rating.prompt_read_rating/append_rating` signatures match between Task 9 and Task 10. ✓

*One refinement vs the design doc's §7:* `tolerance`, `num_key`, and `prose_number_tokens` live in `pointers.py` alongside `resolve_pointer`/`matches` (one cohesive "pointer + number semantics" module) rather than a separate file — noted for consistency; behavior unchanged.
