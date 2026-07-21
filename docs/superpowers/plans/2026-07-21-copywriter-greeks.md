# Teach the Copywriter the Options Greeks — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Teach the copywriter to narrate the options greeks (dealer gamma/GEX regime, 25Δ skew, IV term structure) it already has the data and vocabulary for, strictly descriptively and only when the fields are present.

**Architecture:** Copywriter-side change only — the gold exemplar demonstrates the greeks (5 new atoms on existing clean `options.*` fields), a conditional prompt nudge, and a deterministic guard test. No lexicon change (Section 3 already defines the terms), no version bump, no fixture change (the fixture already carries the greek fields).

**Tech Stack:** Python, pytest. The gate is `tests/test_elevated_exemplar.py` (validate_read + vendored `brief_lint.py`).

## Global Constraints

- Strictly descriptive — NO prediction/first-person (the lint bans `will/should/expect/…`). GEX regime, skew, and IV term are STATED, never a directional call.
- Conditional narration: narrate the greeks ONLY when `options.gex_musd_1pct`/`options.skew_7d_pts`/`options.iv_front_pct` are present; omit cleanly when absent. The provenance validator enforces this from below.
- Every number in prose must be a declared atom (reconciliation). Lint number-parsing facts: only a `k` suffix multiplies (×1000); `M` is NOT multiplied (so "148.6M" → 148.6, matches state); temporal tokens (`8h`,`24h`,`7-day`,`30-day`) are skipped; a bare `1%` would extract an untraceable `1` — AVOID it.
- Lint "define once per brief": introduce `dealer gamma exposure (GEX)` at first use, then `GEX`. `GEX`/`IV` acronyms are already admitted in the lexicon.
- No lexicon/version-pin change (the lexicon is untouched, so no footer/version test moves). The `test_elevated_exemplar` atom invariant is already a SUBSET check (from the cross-venue work) — additions are allowed.
- TDD, frequent commits.

---

### Task 1 — Exemplar greeks narration + prompt nudge

**Files:**
- Modify: `exemplars/BTC-auction-2026-07-16-1228Z.read.json`
- Modify: `src/openinterests/prompt.py`

**Interfaces:** none new. Gate: `tests/test_elevated_exemplar.py`.

- [ ] **Step 1: Add the five new atoms to `story[1].atoms` FIRST (TDD red)**

Append these to the `story[1].atoms` array (all point at existing clean fields; values equal the fixture state exactly):
```json
{"value": 148.6, "display": "148.6", "pointer": "options.gex_musd_1pct"},
{"value": 2.9, "display": "2.9", "pointer": "options.skew_7d_pts"},
{"value": 4.1, "display": "4.1", "pointer": "options.skew_30d_pts"},
{"value": 37.4, "display": "37.4", "pointer": "options.iv_front_pct"},
{"value": 34.3, "display": "34.3", "pointer": "options.iv_30d_pct"}
```

- [ ] **Step 2: Run the gate → expect FAIL (reconciliation)**

Run: `PYTHONPATH=src python3 -m pytest tests/test_elevated_exemplar.py -q`
Expected: FAIL — the new atoms are declared but their numbers don't yet appear in `story[1].prose` (reconciliation is one-directional per block, but the lint/validate will flag the mismatch once prose is added; more importantly this establishes the atoms before the prose). If it already passes at this step, proceed — the decisive gate is Step 4.

- [ ] **Step 3: Rewrite `story[1].prose` to narrate the greeks (exact string)**

Replace `story[1].prose` with EXACTLY (this inserts one options-vol sentence after the spot/premium sentence, and weaves the GEX regime into the existing gamma-flip clause; everything else is unchanged):

```
Pressure eased into the catalyst. Funding cooled from this morning's spike to 0.0044% per 8h on Binance against 0.0012% on Hyperliquid — the centralized venue carries the richer funding — with taker buy/sell near even at 0.96 and Binance open interest down 3.1% in 24h against 139k aggregate across both venues: trimming, not adding. Spot still sells, with CVD at −1.1k BTC over 24h, while the US discount persists at −0.07%. On the options side the surface leans defensive: 25-delta skew is put-bid at +2.9 points on the 7-day, steepening to +4.1 on the 30-day, and front implied vol at 37.4% sits above the 34.3% 30-day — the print is priced as an event. Whichever way the print resolves, the map underneath holds: below, the 63,700 stops give way to the 63,400 value-area low, then the 63,000 max pain (the settlement price that costs option holders the most, the magnet into tomorrow's expiry), before the 61,400 gamma flip — above it, positive dealer gamma exposure (GEX) of +148.6M has dealers long gamma, dampening moves; below it, GEX turns negative and dealer hedging pushes with the move; above, the 65,400 weekly value-area high sits under the 65,450 trigger.
```

- [ ] **Step 4: Run the gate → expect PASS**

Run: `PYTHONPATH=src python3 -m pytest tests/test_elevated_exemplar.py -q`
Expected: PASS. `validate_read` clean (the 5 new atoms resolve + value-match the fixture: 148.6/2.9/4.1/37.4/34.3 all exact); `brief_lint.py` PASSes (every prose number traces — 2.9/4.1/37.4/34.3/148.6 are declared atoms, "148.6M"→148.6, no bare "1%"; GEX defined once; "the print is priced as an event" uses the lexicon's `event is priced`; no predictive/first-person); subset atom-invariant holds (exactly 5 additions).

**If the lint flags a number or phrasing:** adjust ONLY the prose wording (e.g. reword to remove an untraceable number, or fix a define-once), NOT the atoms or their values, and re-run. If a value genuinely can't reconcile (e.g. a display that won't value-match), STOP and report the exact violation — do not delete the atom to dodge it.

- [ ] **Step 5: Add the conditional prompt nudge**

In `src/openinterests/prompt.py`, append ONE line to the `RECIPE` constant (next to the existing cross-venue conditional line), exact text:
```
If — and only if — the facts file carries options greeks (perps has options.gex_musd_1pct, options.skew_7d_pts, options.iv_front_pct/options.iv_30d_pct), note the dealer-gamma (GEX) regime around the flip, the 25-delta skew, and the IV term structure, descriptively (define GEX once; say the print is 'priced as an event' only when front IV is above the 30-day — never a directional call). If those fields are absent, omit the greeks.
```

- [ ] **Step 6: Run the full suite + commit**

Run: `PYTHONPATH=src python3 -m pytest tests/ -q` → all green (no version pins move; the data-layer tests are unaffected).
```bash
git add exemplars/BTC-auction-2026-07-16-1228Z.read.json src/openinterests/prompt.py
git commit -m "feat: copywriter narrates options greeks (GEX regime, 25d skew, IV term) in the exemplar + prompt"
```

---

### Task 2 — Conditional-omission guard test

**Files:**
- Create: `tests/test_greeks_conditional.py`

**Interfaces:** uses the real `openinterests.validate.validate_read`. Deterministic — no LLM.

- [ ] **Step 1: Write the guard test**

```python
import json
from pathlib import Path

from openinterests.read import load_read
from openinterests.validate import validate_read

REPO = Path(__file__).resolve().parent.parent
EXEMPLAR = REPO / "exemplars" / "BTC-auction-2026-07-16-1228Z.read.json"


def _state_without_greeks():
    """Fixture state with the options greek fields removed (Deribit unreachable / options absent)."""
    full = json.loads(
        (REPO / "tests" / "fixtures" / "2026-07-16-1228Z-state.json").read_text(encoding="utf-8")
    )
    for k in ("gex_musd_1pct", "skew_7d_pts", "skew_30d_pts", "iv_front_pct", "iv_30d_pct"):
        full["options"].pop(k, None)
    return full


def test_greek_atom_unresolved_when_field_absent():
    read = load_read(EXEMPLAR)  # now carries options.gex_musd_1pct / skew / iv atoms
    violations = validate_read(read, _state_without_greeks())
    assert violations, "expected provenance violations when the options greeks are absent"
    joined = " ".join(violations)
    assert any(
        p in joined for p in ("options.gex_musd_1pct", "options.skew_7d_pts", "options.iv_front_pct")
    ), joined
```

- [ ] **Step 2: Run it → PASS**

Run: `PYTHONPATH=src python3 -m pytest tests/test_greeks_conditional.py -q`
Expected: PASS — `validate_read` returns non-empty violations naming an unresolved greek pointer (the "absent → omit" contract enforced from below).

- [ ] **Step 3: Full suite + commit**

Run: `PYTHONPATH=src python3 -m pytest tests/ -q` → all green.
```bash
git add tests/test_greeks_conditional.py
git commit -m "test: conditional-omission guard — options greek atom fails when field absent"
```

---

## Self-Review

**Spec coverage:** §3 exemplar greeks (5 atoms + prose) → Task 1 Steps 1-4; §4 conditional prompt nudge → Task 1 Step 5; §5 test_elevated_exemplar gate → Task 1 Step 4, conditional-omission guard → Task 2, full suite green → both. No lexicon/fixture/version change → respected (Task 1 touches only exemplar + prompt). ✓

**Values consistency:** the 5 atom values (148.6, 2.9, 4.1, 37.4, 34.3) equal the fixture `options` fields exactly; displays are the bare numbers (no `k`/`M` in the display string) so value-match is exact. Prose numbers all map to atoms; "148.6M" parses to 148.6 (M not multiplied); no bare "1%". GEX defined once. ✓

**Placeholder scan:** no TBD; the one adaptive step is Task 1 Step 4's "reword if the lint flags" — bounded to prose wording, never atoms/values, with a STOP-and-report escape. ✓

*End of plan.*
