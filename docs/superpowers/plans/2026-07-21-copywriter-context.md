# Teach the Copywriter Macro + Stablecoins — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Teach the copywriter to narrate the macro (NQ/DXY correlation regime + catalyst) and stablecoin-liquidity context blocks, strictly descriptively and only when present.

**Architecture:** Copywriter-side change — add a `stablecoins` block to the fixture state, demonstrate the narration in the gold exemplar (4 new atoms), a conditional prompt nudge, and a guard test. No lexicon change (Sections 5 + 4 already define the vocabulary), no version bump.

**Tech Stack:** Python, pytest. Gate: `tests/test_elevated_exemplar.py` (validate_read + vendored `brief_lint.py`).

## Global Constraints

- Strictly descriptive — no prediction/first-person. Correlation regime + liquidity are STATED, never a directional call.
- Conditional narration: narrate macro/stablecoins ONLY when `macro.corr_nq`/`stablecoins.change_7d_pct` are present; omit when absent. Provenance validator enforces from below.
- **Negative-value convention:** the exemplar stores negative numbers as `value` = the ABSOLUTE magnitude with a typographic-minus (`−`, U+2212) in `display` — the rounding rule is "abs values" (see the existing `spot.coinbase_premium_pct` atom `{"value": 0.07, "display": "−0.07"}`). Follow it for the correlation atoms. The lint extracts the magnitude from a `−`-prefixed prose number and matches the state's absolute — same as the existing `−0.07`/`−1.1k` atoms.
- Every prose number traces to a declared atom; temporal tokens (`12:30`, `30 days`, `4-hour`) are skipped; avoid an absolute `$…B` stablecoin total (the `B` suffix wouldn't reconcile).
- No lexicon/version-pin change. `test_elevated_exemplar`'s atom invariant is already a SUBSET check — additions allowed.
- TDD, frequent commits.

---

### Task 1 — Fixture stablecoins block + exemplar narration + prompt nudge

**Files:**
- Modify: `tests/fixtures/2026-07-16-1228Z-state.json`
- Modify: `exemplars/BTC-auction-2026-07-16-1228Z.read.json`
- Modify: `src/openinterests/prompt.py`

**Interfaces:** none new. Gate: `tests/test_elevated_exemplar.py`.

- [ ] **Step 1: Add the `stablecoins` block to the fixture state**

In `tests/fixtures/2026-07-16-1228Z-state.json`, add a top-level `stablecoins` block (the `macro` block already exists with `corr_nq=-0.02`, `corr_dxy=-0.08`):
```json
"stablecoins": {
  "total_usd": 250000000000,
  "change_7d_pct": 0.4,
  "change_30d_pct": 2.1
}
```

- [ ] **Step 2: Add the four new atoms to `story[0].atoms` (TDD red first)**

Append to the `story[0].atoms` array (correlation atoms use ABS value + `−` display per the convention above; stablecoin changes are positive):
```json
{"value": 0.02, "display": "−0.02", "pointer": "macro.corr_nq"},
{"value": 0.08, "display": "−0.08", "pointer": "macro.corr_dxy"},
{"value": 0.4, "display": "0.4", "pointer": "stablecoins.change_7d_pct"},
{"value": 2.1, "display": "2.1", "pointer": "stablecoins.change_30d_pct"}
```

- [ ] **Step 3: Run the gate → expect FAIL, then rewrite `story[0].prose`**

Run: `PYTHONPATH=src python3 -m pytest tests/test_elevated_exemplar.py -q` (expect FAIL until prose declares the numbers).
Replace `story[0].prose` with EXACTLY (the first three sentences unchanged; two session-context sentences appended):

```
The morning tested the balance and resolved nothing new. A dip to 63,843 held above the 63,700 stops and rotated straight back into value: tested, not broken. The last three 4-hour candle closes stack directly on top of the weekly POC (64,200 · 64,227 · 64,121), confirming the range holds. The tape stays decorrelated from the macro session — NQ correlation −0.02, DXY −0.08 — a crypto-specific bid into the 12:30 retail sales catalyst. Stablecoin supply is up 0.4% on the week and 2.1% over 30 days: dry powder building.
```

(The `−` before `0.02`/`0.08` is U+2212, matching the existing `−0.07`/`−1.1k` atoms.)

- [ ] **Step 4: Run the gate → expect PASS**

Run: `PYTHONPATH=src python3 -m pytest tests/test_elevated_exemplar.py -q`
Expected: PASS. `validate_read` clean (the 4 new atoms resolve + value-match: `macro.corr_nq`/`corr_dxy` abs 0.02/0.08 vs state −0.02/−0.08; `stablecoins.change_7d_pct`/`change_30d_pct` 0.4/2.1 exact); `brief_lint.py` PASSes (−0.02/−0.08/0.4/2.1 all declared atoms; `12:30`/`30 days`/`4-hour` temporal-skipped; `decorrelated`/`correlation`/`catalyst`/`stablecoin supply` are lexicon terms; no predictive/first-person; no untraceable absolute total). Subset atom-invariant holds (exactly 4 additions).

**If the lint/validate flags a number or the sign convention:** the correlation atoms are the likely culprit — confirm against the existing `spot.coinbase_premium_pct` atom (`value` = abs, `display` = `−`-prefixed) and adjust the `value` (not the prose), re-run, and report. If a value genuinely can't reconcile, STOP and report the exact violation.

- [ ] **Step 5: Add the conditional prompt nudge**

In `src/openinterests/prompt.py`, append ONE line to the `RECIPE` constant (next to the greeks/cross-venue conditionals), exact text:
```
If — and only if — the facts file carries macro/stablecoin context (macro.corr_nq/macro.corr_dxy, stablecoins.change_7d_pct), note the correlation regime (decorrelated vs risk-on/off) and any scheduled catalyst, and the stablecoin-supply liquidity direction (dry powder building/shrinking via the change %, not the absolute total), descriptively — never a directional call. If those fields are absent, omit them.
```

- [ ] **Step 6: Full suite + commit**

Run: `PYTHONPATH=src python3 -m pytest tests/ -q` → all green (no version pins move).
```bash
git add tests/fixtures/2026-07-16-1228Z-state.json exemplars/BTC-auction-2026-07-16-1228Z.read.json src/openinterests/prompt.py
git commit -m "feat: copywriter narrates macro correlation regime + stablecoin liquidity in the exemplar + prompt"
```

---

### Task 2 — Conditional-omission guard test

**Files:**
- Create: `tests/test_context_narration_conditional.py`

**Interfaces:** uses the real `openinterests.validate.validate_read`. Deterministic — no LLM.

- [ ] **Step 1: Write the guard test**

```python
import json
from pathlib import Path

from openinterests.read import load_read
from openinterests.validate import validate_read

REPO = Path(__file__).resolve().parent.parent
EXEMPLAR = REPO / "exemplars" / "BTC-auction-2026-07-16-1228Z.read.json"


def _state_without_context():
    """Fixture state with the macro correlations and the whole stablecoins block removed."""
    full = json.loads(
        (REPO / "tests" / "fixtures" / "2026-07-16-1228Z-state.json").read_text(encoding="utf-8")
    )
    for k in ("corr_nq", "corr_dxy"):
        full.get("macro", {}).pop(k, None)
    full.pop("stablecoins", None)
    return full


def test_context_atoms_unresolved_when_fields_absent():
    read = load_read(EXEMPLAR)  # now carries macro.corr_nq/corr_dxy + stablecoins.change_* atoms
    violations = validate_read(read, _state_without_context())
    assert violations, "expected provenance violations when macro/stablecoin fields are absent"
    joined = " ".join(violations)
    assert any(
        p in joined for p in ("macro.corr_nq", "macro.corr_dxy", "stablecoins.change_7d_pct")
    ), joined
```

- [ ] **Step 2: Run it → PASS**

Run: `PYTHONPATH=src python3 -m pytest tests/test_context_narration_conditional.py -q`
Expected: PASS — `validate_read` returns non-empty violations naming an unresolved macro/stablecoin pointer.

- [ ] **Step 3: Full suite + commit**

Run: `PYTHONPATH=src python3 -m pytest tests/ -q` → all green.
```bash
git add tests/test_context_narration_conditional.py
git commit -m "test: conditional-omission guard — macro/stablecoin atom fails when field absent"
```

---

## Self-Review

**Spec coverage:** §3 exemplar narration (4 atoms + prose) → Task 1 Steps 1-4; §4 fixture stablecoins block → Task 1 Step 1; §5 conditional prompt nudge → Task 1 Step 5; §6 gate + guard → Task 1 Step 4, Task 2. No lexicon/version change → respected. ✓

**Values consistency:** corr atoms abs 0.02/0.08 match state |−0.02|/|−0.08|; stablecoin changes 0.4/2.1 match the new fixture block; total_usd present but not surfaced. All prose numbers map to atoms; absolute total avoided. ✓

**Placeholder scan:** no TBD; the one adaptive step is Task 1 Step 4's sign-convention check, bounded to the atom `value` with a STOP-and-report escape. ✓

*End of plan.*
