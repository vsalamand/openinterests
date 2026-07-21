# Teach the Copywriter Cross-Venue Funding + Aggregate OI — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Teach the merged AI copywriter to narrate a Hyperliquid cross-venue signal — Binance (CeFi) vs Hyperliquid (DeFi) funding divergence + aggregate OI — strictly descriptively ("where leverage sits", never a prediction/convergence call), and ONLY when the state carries the fields (they are absent when Hyperliquid is unreachable). The vocabulary is admitted in lexicon v0.5; the gold exemplar demonstrates the *present* case; a prompt line teaches the *absent* case (omit); the provenance validator enforces the conditional from below.

**Architecture:** No new code paths — this is a content + governance change over the shipped copywriter. `docs/LEXICON.md` gains four descriptive Section-2 terms and a v0.5 bump (the model may only use admitted vocabulary; the lint scrapes this file). The fixture state gains the four `perps` cross-venue fields (data-layer parity). The gold exemplar's positioning paragraph narrates the split + aggregate, with two new atoms pointing at the new fields; `validate_read` guarantees each atom resolves and value-matches under the half-unit rule, and the vendored `brief_lint.py` guarantees every prose number traces to state. One RECIPE line makes the conditional explicit so the model omits cleanly when the fields are absent. A deterministic unit test proves the "absent → omit" contract is enforced from below.

**Tech Stack:** Python 3.9+, `pytest`, `git`. No new runtime deps. Reuses the shipped `openinterests.validate`, `openinterests.read`, `openinterests.renderers.long_form`, and the vendored `scripts/brief_lint.py` unchanged.

## Global Constraints

- **Strictly descriptive — no prediction/first-person** (the lint bans it). The cross-venue read describes *where leverage sits*, never a convergence/mean-reversion call.
- **Conditional narration:** the copywriter narrates cross-venue ONLY when `perps.funding_8h_pct_hl`/`perps.oi_btc_total` are present; it omits cleanly when absent. The provenance validator enforces this from below (an atom pointing at an absent field fails to resolve → self-repair drops it).
- **The read-schema-spike snapshot** (`tests/fixtures/2026-07-16-1228Z-read.json`, `tests/fixtures/2026-07-16-1228Z-original-brief.md`, and their version-pin tests) is a **HISTORICAL v0.4 artifact using no new terms — leave it at v0.4**; only bump what genuinely breaks (the build verifies). Its footer version comes from its own `meta.lexicon_version` (still `0.4`), not from the lexicon FILE, so the file bump does not touch it.
- **No new runtime deps. TDD, frequent commits.**

### Verified current state (read before starting)

- `docs/LEXICON.md:1` header is `# EDGE BRIEF LEXICON v0.4`, followed by a `Changelog vs v0.3:` block (lines 2–6). Section 2 `## 2. Perps / Flow / Orderflow` is a `| Term | Usage | Register |` table (rows start ~line 47). Registers: `core` / `amt` / `bridge` / `flag` / `BAN`. Section 10 is the reference corpus; §11 rule (line ~160): "lexicon entry kept only with 2+ independent corpus occurrences; log the citations."
- `brief_lint.py` scrapes acronyms with `\b([A-Z]{2,5})\b`. **"CeFi"/"DeFi" are mixed-case and "Hyperliquid" is an ordinary word — none are caught as acronyms**, so the lint will not block them regardless. The lexicon entries are for model discipline + the governance rule, not to un-block the lint.
- `tests/fixtures/2026-07-16-1228Z-state.json` `perps` currently has `oi_btc=102094`, `oi_d24h_pct=-3.1`, `funding_8h_pct=0.0044`, `taker_4h=0.96`, `cohort_7d`, etc. — but NOT the four cross-venue fields.
- `exemplars/BTC-auction-2026-07-16-1228Z.read.json`: `meta.lexicon_version="0.4"`; `story[1].prose` begins "Pressure eased into the catalyst. Funding cooled from this morning's spike to 0.0044% per 8h, taker buy/sell sits near even at 0.96, and open interest is down 3.1% in 24h: trimming, not adding. Spot still sells, with CVD at −1.1k BTC over 24h, while the US discount persists at −0.07%. …"; `story[1].atoms` include `perps.funding_8h_pct`(0.0044), `perps.taker_4h`(0.96), `perps.oi_d24h_pct`(3.1), plus spot/levels/options atoms.
- `src/openinterests/prompt.py` holds `ROLE`, `RECIPE`, `SCHEMA_GUIDE` as module constants; `build_system_prompt` concatenates `ROLE`→`RECIPE`→`SCHEMA_GUIDE`→lexicon→voice-rubric→exemplar pair.
- The copywriter gate is `openinterests.copywriter.gate() = validate_read(read, state) + run_lint(read, state_path)`. `tests/test_elevated_exemplar.py` is the primary gate the content change must pass.

> **Reconciliation (defined, not an open decision) — atom invariant in `test_elevated_exemplar.py`.**
> `test_elevated_preserves_atoms_and_passes_gates` currently asserts
> `_atom_multiset(elevated) == _atom_multiset(original)` against the untouched v0.4 fixture read
> `tests/fixtures/2026-07-16-1228Z-read.json`. That `==` invariant is **stale** — it dates from when
> the elevated exemplar was a pure prose upgrade over identical facts. The approved design explicitly
> adds two cross-venue atoms (`perps.funding_8h_pct_hl`, `perps.oi_btc_total`) to the exemplar, so the
> correct, minimally-relaxed invariant is a **subset** check: every original v0.4-snapshot atom must
> still be present in the elevated exemplar (elevation never drops or alters provenance), while NEW
> atoms are allowed. This preserves the anti-regression guarantee and permits the intended additions.
> Task 2 Step 5 makes this a concrete edit to the test. The v0.4 snapshot read stays untouched.

---

### Task 1 — Lexicon v0.5 (terms + version + citations)

**Files:**
- Modify: `docs/LEXICON.md`

**Interfaces:** none (data file). No new test in this task (the lexicon is data; existing tests that scrape it must stay green).

- [ ] **Step 1: Confirm the pre-change suite is green**

Run: `cd /Users/vsalamand/Claude/openinterests && PYTHONPATH=src python3 -m pytest tests/ -q`
Expected: green (baseline). No test asserts the lexicon **file** version (the footer pins come from per-read `meta.lexicon_version`), so this baseline is the reference for "nothing regressed."

- [ ] **Step 2: Add the four descriptive rows to Section 2**

In `docs/LEXICON.md`, Section `## 2. Perps / Flow / Orderflow`, append these four rows to the `| Term | Usage | Register |` table (exact text):

```
| funding divergence (CeFi vs DeFi) | "Binance funding richer than Hyperliquid: leverage on the centralized venue" | core |
| aggregate / cross-venue open interest | "OI 139k BTC across Binance and Hyperliquid" | core |
| Hyperliquid | the on-chain (DeFi) perp venue, named like Binance/Coinbase | amt |
| CeFi / DeFi | centralized vs on-chain venue descriptors | bridge |
```

- [ ] **Step 3: Bump the header and prepend a v0.4→v0.5 changelog**

Change line 1 from `# EDGE BRIEF LEXICON v0.4` to `# EDGE BRIEF LEXICON v0.5`, and **prepend** a new changelog block immediately under the header, **keeping the existing `Changelog vs v0.3:` block beneath it**. The top of the file becomes exactly:

```markdown
# EDGE BRIEF LEXICON v0.5
Changelog vs v0.4:
- Section 2: NEW term "funding divergence (CeFi vs DeFi)" (core) — descriptive cross-venue funding read (Binance vs Hyperliquid).
- Section 2: NEW term "aggregate / cross-venue open interest" (core) — total BTC OI across both venues.
- Section 2: NEW term "Hyperliquid" (amt) — the on-chain (DeFi) perp venue, named like Binance/Coinbase.
- Section 2: NEW term "CeFi / DeFi" (bridge) — centralized vs on-chain venue descriptors.
Changelog vs v0.3:
- NEW register: bridge (ICT entry points with mandatory mechanical translation)
- Section 1bis added (ICT bridge vocabulary, 5 terms, max 2 per brief)
- Section 9: OUT OF SCOPE reduced to intentionality-narrative terms only
- Section 10: CT corpus list integrated from Grok curation + Vincent additions, with verification status. PENDING entries must be click-verified by Vincent before the generator's corpus tooling uses them.
```

- [ ] **Step 4: Source and log ≥2 genuine corpus citations per new concept (§11 rule)**

The §11 rule keeps a lexicon entry only with **2+ independent corpus occurrences per term**. WebSearch for **real professional-desk usage** of (a) cross-venue / CeFi-vs-DeFi funding divergence and (b) aggregate open interest across exchanges — sources such as **Kaiko, Glassnode, Deribit Insights, Amberdata, Velo**. Log **≥2 genuine citations per new concept** in `docs/LEXICON.md` Section 10 (reference corpus) as a new subsection, each with **source name + URL + a short quoted phrase**. Suggested placement (append under Section 10, "Non-X core"):

```markdown
### v0.5 cross-venue citations (§11: 2+ occurrences per concept)
Funding divergence (CeFi vs DeFi):
- <Source> — "<quoted phrase using cross-venue / CeFi-vs-DeFi funding>" (<URL>)
- <Source> — "<quoted phrase>" (<URL>)
Aggregate / cross-venue open interest:
- <Source> — "<quoted phrase on aggregate/cross-exchange OI>" (<URL>)
- <Source> — "<quoted phrase>" (<URL>)
```

> **⚠ FLAG rule (do not fabricate):** if you cannot find genuine citations for a concept, **FLAG that in your report and leave the citation lines marked `UNVERIFIED — no corpus occurrence found`.** Never invent a URL or a quote. Sourcing real citations is a build step, not a placeholder — but a fabricated citation is worse than an honest gap.

- [ ] **Step 5: Verify the full suite is still green (some tests scrape the lexicon)**

Run: `PYTHONPATH=src python3 -m pytest tests/ -q`
Expected: green — same result as the Step-1 baseline. The lint (`brief_lint.py`) re-scrapes registers/bans/acronyms from the file; the four new rows add `core`/`amt`/`bridge` terms and no new `BAN` or all-caps acronym, so no brief is newly blocked. **Note for the reviewer:** because the acronym scrape is `\b([A-Z]{2,5})\b`, the mixed-case "CeFi"/"DeFi" and the word "Hyperliquid" are **not** caught as acronyms — the lint would not block them even without these entries; the entries exist for model discipline + the §11 governance rule.

- [ ] **Step 6: Commit**

```bash
git add docs/LEXICON.md
git commit -m "docs: lexicon v0.5 — cross-venue funding divergence + aggregate OI terms (+citations)"
```

---

### Task 2 — Content: fixture state + exemplar + prompt nudge (the coupled change)

**Files:**
- Modify: `tests/fixtures/2026-07-16-1228Z-state.json`
- Modify: `exemplars/BTC-auction-2026-07-16-1228Z.read.json`
- Modify: `src/openinterests/prompt.py`
- Modify: `tests/test_elevated_exemplar.py` (relax the stale atom-equality invariant to a subset check — Step 5)

**Interfaces:** none new. The gate is `tests/test_elevated_exemplar.py` (loads the exemplar, runs `validate_read` against the fixture state, renders + runs `brief_lint.py`).

- [ ] **Step 1: TDD framing — establish the expected pre-edit failure**

The primary gate is `tests/test_elevated_exemplar.py`. To make the provenance dimension fail first (TDD), add the **two new atoms to the exemplar's `story[1].atoms` before** adding the fields to the fixture state, then run the gate:

Run: `PYTHONPATH=src python3 -m pytest tests/test_elevated_exemplar.py -q`
Expected: **FAIL** — `validate_read` reports the new pointers `perps.funding_8h_pct_hl` / `perps.oi_btc_total` as unresolved against the (not-yet-updated) state. This is the "absent → provenance fails" contract in action. (See the FLAG at the end of this task: a *second*, independent assertion in this test will also be red and will remain red after the edits.)

- [ ] **Step 2: Add the four cross-venue fields to the fixture state `perps` (internally consistent)**

In `tests/fixtures/2026-07-16-1228Z-state.json`, add these four keys to the `perps` object (exact values):

```json
"funding_8h_pct_hl": 0.0012,
"funding_divergence_pts": -0.0032,
"oi_btc_hl": 36800,
"oi_btc_total": 138894
```

Consistency (must hold so the atoms value-match): `funding_divergence_pts = funding_8h_pct_hl − funding_8h_pct = 0.0012 − 0.0044 = −0.0032`; `oi_btc_total = oi_btc + oi_btc_hl = 102094 + 36800 = 138894`.

- [ ] **Step 3: Rewrite the exemplar `story[1].prose` first two sentences + add two atoms + bump version**

In `exemplars/BTC-auction-2026-07-16-1228Z.read.json`, replace the first two sentences of `story[1].prose` so `story[1].prose` reads **exactly** (keep the remainder — "Spot still sells, with CVD…" onward — unchanged):

```
Pressure eased into the catalyst. Funding cooled from this morning's spike to 0.0044% per 8h on Binance against 0.0012% on Hyperliquid — the centralized venue carries the richer funding — with taker buy/sell near even at 0.96 and Binance open interest down 3.1% in 24h against 139k aggregate across both venues: trimming, not adding. Spot still sells, with CVD at −1.1k BTC over 24h, while the US discount persists at −0.07%. Whichever way the print resolves, the map underneath holds: below, the 63,700 stops give way to the 63,400 value-area low, then the 63,000 max pain (the settlement price that costs option holders the most, the magnet into tomorrow's expiry), before the 61,400 gamma flip; above, the 65,400 weekly value-area high sits under the 65,450 trigger.
```

Add these two atoms to `story[1].atoms` (from Step 1 if not already present):

```json
{"value": 0.0012, "display": "0.0012", "pointer": "perps.funding_8h_pct_hl"},
{"value": 139000, "display": "139k", "pointer": "perps.oi_btc_total"}
```

Bump `meta.lexicon_version` from `"0.4"` to `"0.5"`.

- Note on discipline: the funding-gap **direction** is carried in words ("the centralized venue carries the richer funding"), not as a signed `funding_divergence_pts` number, avoiding a "−0.0032pt" display. `funding_divergence_pts` / `oi_btc_hl` remain in the state (data-layer parity) but are not surfaced numerically. The existing `perps.oi_d24h_pct`(3.1) is attributed to **Binance** OI; `perps.oi_btc_total`(139k) is the **aggregate** — kept distinct, not conflated.

- [ ] **Step 4: Add the conditional prompt nudge**

In `src/openinterests/prompt.py`, add **one line** to the `RECIPE` constant (append it to the multi-line string, before the closing `Story-first:` sentence or as a new bullet), exact text:

```
If — and only if — the facts file carries cross-venue funding/OI (perps.funding_8h_pct_hl, perps.oi_btc_total), note the CeFi/DeFi funding split and the aggregate OI in the positioning paragraph, descriptively (where leverage sits — never a convergence call). If those fields are absent, omit the cross-venue read entirely.
```

The exemplar (Step 3) teaches the *present* case by example; this line teaches the *absent* case. No schema change — the pointer index auto-surfaces the new fields when present.

- [ ] **Step 5: Relax the stale atom-equality invariant to a subset check**

The elevated exemplar now legitimately carries **two new atoms** the v0.4 snapshot predates, so the `==` invariant is stale (it dates from when the exemplar was a pure prose upgrade over identical facts). Change the assertion in `tests/test_elevated_exemplar.py::test_elevated_preserves_atoms_and_passes_gates` from full-multiset **equality** to a **subset** check — every original atom must still be present in the elevated exemplar (elevation never drops or alters provenance), while NEW atoms are allowed.

`_atom_multiset(...)` currently returns `sorted(out)` — a plain list acting as a multiset. Adapt it to `collections.Counter` subset semantics (Counter supports `<=` as multiset-subset). Add `import collections` (or `from collections import Counter`) at the top of the test file, and replace the equality line:

```python
# was: assert _atom_multiset(elevated) == _atom_multiset(original), "atoms must be identical"
# elevation preserves every original atom; the exemplar may ALSO carry new cross-venue atoms
# (perps.funding_8h_pct_hl, perps.oi_btc_total) the v0.4 snapshot predates.
assert Counter(_atom_multiset(original)) <= Counter(_atom_multiset(elevated)), (
    "elevation must preserve every original v0.4 atom (subset), new atoms allowed"
)
```

Reviewer confirmation — the elevated exemplar must add **exactly these two** atoms over the original, and nothing else:
`(perps.funding_8h_pct_hl, 0.0012)` and `(perps.oi_btc_total, 139000.0)`. Verify the difference is precisely `Counter(_atom_multiset(elevated)) - Counter(_atom_multiset(original))` == those two entries — no other atom added, dropped, or altered. (`_atom_multiset` stores `(pointer, float(value))` tuples.)

- [ ] **Step 6: Run the gate**

Run: `PYTHONPATH=src python3 -m pytest tests/test_elevated_exemplar.py -q`
Expected: **PASS**. The subset assertion holds (every original atom preserved; the two cross-venue atoms added); the updated exemplar `validate_read`s clean against the updated fixture state — the new atoms resolve and value-match under the half-unit rule (`0.0012` exact to state `0.0012`; `"139k"`→`139000` within 500 of state `138894`) — and `brief_lint.py` PASSes (`0.0044`, `0.0012`, `3.1`, `139k` all trace to state; "CeFi"/"DeFi"/"Hyperliquid" not acronym-flagged; no predictive/first-person phrasing). **The current `test_elevated_exemplar.py` does NOT pin `meta.lexicon_version`** — if a later revision of that test adds such a pin, update the pin to `"0.5"` in **that test only**.

- [ ] **Step 7: Commit**

```bash
git add tests/fixtures/2026-07-16-1228Z-state.json exemplars/BTC-auction-2026-07-16-1228Z.read.json src/openinterests/prompt.py tests/test_elevated_exemplar.py
git commit -m "feat: copywriter narrates cross-venue funding split + aggregate OI (exemplar + state + prompt); relax exemplar atom invariant to subset"
```

---

### Task 3 — Conditional-omission guard + full-suite reconciliation

**Files:**
- Create: `tests/test_crossvenue_conditional.py`
- Possibly modify: version-pin reconciliation (only if the build proves a genuine break)

**Interfaces:** uses the real `openinterests.validate.validate_read` and a hand-built state dict. Deterministic — no LLM.

- [ ] **Step 1: Write the failing test** (`tests/test_crossvenue_conditional.py`)

Prove the "absent → omit" contract is enforced from below: a `Read` whose atom points at `perps.funding_8h_pct_hl` must FAIL `validate_read` when the state's `perps` lacks that field.

```python
import json
from pathlib import Path

from openinterests.read import load_read
from openinterests.validate import validate_read

REPO = Path(__file__).resolve().parent.parent
EXEMPLAR = REPO / "exemplars" / "BTC-auction-2026-07-16-1228Z.read.json"


def _state_without_crossvenue():
    """Minimal state whose perps LACKS the cross-venue fields (Hyperliquid unreachable)."""
    full = json.loads(
        (REPO / "tests" / "fixtures" / "2026-07-16-1228Z-state.json").read_text(encoding="utf-8")
    )
    for k in ("funding_8h_pct_hl", "funding_divergence_pts", "oi_btc_hl", "oi_btc_total"):
        full["perps"].pop(k, None)
    return full


def test_crossvenue_atom_unresolved_when_field_absent():
    read = load_read(EXEMPLAR)  # carries perps.funding_8h_pct_hl / perps.oi_btc_total atoms
    violations = validate_read(read, _state_without_crossvenue())
    assert violations, "expected provenance violations when cross-venue fields are absent"
    joined = " ".join(violations)
    assert "perps.funding_8h_pct_hl" in joined or "perps.oi_btc_total" in joined, joined
```

- [ ] **Step 2: Run the guard to verify it passes (contract is already enforced)**

Run: `PYTHONPATH=src python3 -m pytest tests/test_crossvenue_conditional.py -q`
Expected: **PASS** — `validate_read` returns non-empty violations naming the unresolved cross-venue pointer(s). (This test asserts the enforcement, so it goes green immediately against the Task-2 exemplar; if the exemplar does not yet carry those atoms, run it after Task 2.)

- [ ] **Step 3: Full-suite reconciliation**

Run: `PYTHONPATH=src python3 -m pytest tests/ -q`
Expected reasoning: the footer version in `render_long_form` comes from each read's `meta.lexicon_version` (`long_form.py:44`), and the version pins in `test_long_form_renderer.py`, `test_read_schema.py`, `test_validate.py`, `test_cli.py` each construct their own read meta with an inline `"lexicon_version": "0.4"` — **none re-derives the footer from the lexicon FILE**. So bumping `docs/LEXICON.md` to v0.5 must **not** change those results, and the v0.4 snapshot (`2026-07-16-1228Z-read.json` / `-original-brief.md`) stays a valid v0.4 artifact.

- If a test genuinely re-derives the footer/version from the lexicon **file** (not from per-read meta), reconcile per design §7: the snapshot stays a v0.4 artifact; bump only what actually breaks. **If it is ambiguous whether a break is "genuine re-derivation" vs "should stay v0.4", STOP-and-report rather than blindly bumping the snapshot.**
- The `test_elevated_exemplar.py` atom invariant is handled in Task 2 Step 5 (equality→subset), so the whole suite should be green here; no open decision remains for it.

- [ ] **Step 4: Commit**

```bash
git add tests/test_crossvenue_conditional.py
git commit -m "test: conditional-omission guard — cross-venue atom fails when field absent"
```

---

## Self-Review

**1. Spec coverage** (design § → task):

| Design § | Requirement | Task |
|---|---|---|
| §3 | Lexicon v0.5: 4 new Section-2 terms + version bump + ≥2 corpus citations/term | Task 1 |
| §4 | Fixture state: 4 new `perps` fields, internally consistent | Task 2 (Step 2) |
| §5 | Gold exemplar narrates the split + aggregate; 2 new atoms; `meta.lexicon_version`→0.5; direction in words | Task 2 (Step 3) |
| §6 | Conditional prompt nudge (present → narrate; absent → omit) | Task 2 (Step 4) |
| §7 | Version-pin reconciliation; v0.4 snapshot left intact | Task 3 (Step 3) |
| §8 | `test_elevated_exemplar` primary gate; deterministic conditional-omission guard; full suite green | Task 2 (Step 5), Task 3 |
| §2/out-of-scope | No data layer, no new methodology, no Deribit options, no multi-asset | not built ✓ |

**2. Type / values consistency:**
- `funding_divergence_pts = HL − Binance = 0.0012 − 0.0044 = −0.0032` ✓ (matches the fixture value).
- `oi_btc_total = Binance + HL = 102094 + 36800 = 138894` ✓ (matches the fixture value).
- Aggregate-OI atom display `"139k"` ↔ state `138894`: `139000 − 138894 = 106`, within the half-unit tolerance for a `k`/thousands display (500) ✓.
- HL-funding atom `0.0012` display `"0.0012"` ↔ state `0.0012`: exact ✓.
- New atoms declared in the same block (`story[1]`) as the prose numbers they back (`0.0012`, `139k`) — satisfies the reconciliation rule ✓.
- Lint interaction: `\b([A-Z]{2,5})\b` does not match "CeFi"/"DeFi"/"Hyperliquid" — no new acronym flag ✓; prose adds no predictive/first-person tokens ✓.

**3. Placeholder scan:** No TBD/TODO in the plan's concrete edits. The only intentionally-open items are (a) the corpus citation URLs/quotes in Task 1 Step 4, which are a genuine WebSearch build step with an explicit "FLAG, never fabricate" rule, and (b) the one STOP-and-report point in Task 3 Step 3 (ambiguous lexicon-file version re-derivation) — surfaced deliberately, not fixed.

**4. Atom invariant reconciliation (defined):** `tests/test_elevated_exemplar.py::test_elevated_preserves_atoms_and_passes_gates` asserted the exemplar's atom multiset **equals** the untouched v0.4 fixture read's — a stale invariant from when the exemplar was a pure prose upgrade over identical facts. The approved design adds two cross-venue atoms to the exemplar, so the defined reconciliation is to relax that assertion to a **subset** check (`Counter(original) <= Counter(elevated)`): every original v0.4 atom is preserved (no atom dropped or altered), new atoms allowed. This keeps the anti-regression guarantee and permits exactly the two intended additions (`perps.funding_8h_pct_hl`, `perps.oi_btc_total`). Implemented as Task 2 Step 5; the v0.4 snapshot read stays untouched. Not an open decision.

*End of plan — teach the copywriter cross-venue funding + aggregate OI.*
