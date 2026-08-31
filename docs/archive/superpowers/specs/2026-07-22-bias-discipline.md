# OpenInterests — Bias Discipline (Bias Check + Frame Reasoning) — Design

**Date:** 2026-07-22
**Status:** Approved (autonomous build — Vincent directed "continue with C then B" while out; design calls documented here).
**Roadmap:** item (C) from the [brief-enrichment gap analysis](../../..). Reinstates the bias-discipline scaffolding BTCEdge had.

---

## 1. Purpose

The read is descriptive and disciplined, but it lacks two things BTCEdge enforced:
1. **Bias Check** — an explicit self-challenge: the strongest counter-arguments to the read's own verdict, so the brief never reads as one-sided conviction.
2. **Frame reasoning** — *why* this lens/frame is dominant today and *what would promote a different one* (BTCEdge's `dominant_block`/`promotion_check`); currently only a short `meta.frame_note` label survives.

**Deferred (its own later feature):** day-over-day verdict tracking (`verdict_yesterday`) — needs a persisted read-history store; out of scope here.

---

## 2. Schema changes (`read.py` + `read_model.py`)

- **`Read.bias_check: list[Block]`** — 0..N counter-argument blocks (each `prose` + `atoms`, exactly like `story`), so any number in a counter-argument is provenance-traced. Required: **≥ 2** non-empty blocks (the discipline).
- **`Meta.dominant_block: str`** — one sentence: which block/lens holds the read today and why (e.g. "Auction-market: price is balancing at the weekly POC, structure dominates flow").
- **`Meta.promotion_check: str`** — one sentence: what would promote a different block/frame tomorrow (e.g. "Options promotes if front IV inverts or GEX flips negative").
- `frame_note` stays (the short label); `dominant_block`/`promotion_check` are the fuller reasoning.

The Pydantic mirror (`read_model.py`) gains `bias_check: list[BlockModel] = []`, `MetaModel.dominant_block/promotion_check: str`. Round-trip test enforces mirror↔dataclass parity.

---

## 3. Validation (`validate.py`)

- **Structure:** `len(read.bias_check) >= 2` → else `[structure] bias_check has N block(s), need >= 2`.
- **Provenance + reconciliation:** `bias_check` blocks join `_iter_atoms` and `_iter_blocks`, so their atoms resolve+value-match and their prose numbers reconcile — identical treatment to `story`/`verdict`.

---

## 4. Prompt (`prompt.py`)

RECIPE gains:
- `- bias_check: at least 2 counter-arguments to your own verdict — the strongest cases the other way, stated descriptively (what in the facts could flip the edge). Never a prediction; a genuine self-challenge.`
- `- meta.dominant_block: one line — which lens/block holds the read today and why. meta.promotion_check: one line — what data would promote a different block tomorrow.`
SCHEMA_GUIDE's `Read{...}` line updates to include `bias_check:[Block]`.

---

## 5. Renderer (`renderers/long_form.py`)

- After the verdict (or after the story, before the levels), emit **`### Bias check`** — each counter-argument as a bullet/paragraph (its `prose`). This is prominent, in the linted body (numbers trace).
- The frame reasoning renders near the footer/"Under the hood": a line carrying `meta.dominant_block` and `meta.promotion_check` (fuller than today's bare `frame_note`).

---

## 6. Fixtures / exemplar / snapshots (the churn)

- **Elevated exemplar** (`exemplars/…read.json`): add 2-3 `bias_check` blocks (real counter-arguments to its "balance into the print" verdict, with traced atoms), and `meta.dominant_block`/`promotion_check`. Must pass `validate_read` + `brief_lint.py`.
- **Read-schema-spike fixture** (`tests/fixtures/2026-07-16-1228Z-read.json`) + **`…-original-brief.md`**: add `bias_check` (≥2) + the meta fields, and the rendered "Bias check" section + frame line, so the snapshot/coverage/lint tests reflect the new schema. (This is a v0.4-era artifact but the SCHEMA changed, so it must carry the new fields to stay a valid read.)
- No lexicon change, **no version bump** (no new vocabulary — "bias check", "counter-argument", "dominant block" are plain English; verify none trips the acronym/ban lint).

---

## 7. Testing

- `read_model` round-trip incl. `bias_check` + meta fields.
- `validate`: a read with < 2 bias_check blocks fails structure; a bias_check atom that doesn't resolve fails provenance; an untraced number in a counter-argument fails reconciliation.
- `long_form`: renders "### Bias check" with each counter-argument + the frame-reasoning line; snapshot updated.
- `test_elevated_exemplar` (subset atom-invariant already relaxed) + `test_coverage` + `test_cli` updated for the new sections.
- Full suite green. (Live copywriter generation of `bias_check` is exercised opportunistically only — the deterministic exemplar + validation are the gate.)

---

## 8. Design decisions log

| Decision | Choice | Rationale |
|---|---|---|
| Bias Check shape | **`list[Block]` (prose+atoms), ≥2** | Provenance-consistent with story; numbers trace; genuine self-challenge |
| Frame reasoning | **`Meta.dominant_block` + `promotion_check` strings** | The BTCEdge discipline, currently lost to a bare `frame_note` |
| Day-over-day | **Deferred** | Needs a persisted read-history store — its own feature |
| Lexicon | **No change / no version bump** | No new domain vocabulary |
| Snapshot fixtures | **Carry the new fields** | Schema changed; the v0.4 snapshot must remain a valid read |

---

*End of design — bias discipline.*
