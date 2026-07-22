# Volume Nodes (HVN/LVN) — Build Report

Roadmap B3, branch `volume-nodes` off `main`. Compute-only enrichment of the
existing volume profiles (`vp_session`/`vp_week`/`vp_comp30`) — no fetch, no
fixture change.

## Definitions

`vprofile(candles, bucket=100, va=0.70)` in
`src/openinterests/data/compute/structure.py` already builds `buckets` (a
`Counter` of `{price bucket: volume}`) and derives `poc`/`val`/`vah` by
expanding a value-area window around the POC bucket until it holds `va`
(default 70%) of total volume. This change adds two additive keys computed
from the same `buckets`/`val`/`vah`/`poc` the function already has:

- **`hvn`** (high-volume node / "shelf"): the bucket key with the **maximum**
  volume among keys strictly outside the value area (`key < val or key >
  vah`). `None` if no key sits outside `[val, vah]` (i.e. the value area
  spans the whole observed range).
- **`lvn`** (low-volume node / "gap"): the bucket key with the **minimum**
  volume among keys inside the value area, excluding the POC itself (`val <=
  key <= vah and key != poc`). `None` if the value area has no non-POC
  buckets (e.g. a single-bucket profile).

`poc`/`val`/`vah` are unchanged byte-for-byte — the new keys are purely
additive reads over the same `keys`/`buckets` already computed. The
empty-buckets early return (`if not buckets`) now also returns `hvn: None,
lvn: None`.

Because `vp_session`, `vp_week`, and `vp_comp30` (in `build_structure`, same
file) all call `vprofile`, they gain `hvn`/`lvn` automatically — no other
compute-layer change was needed.

## Audit table

`src/openinterests/renderers/audit.py`, `STRUCTURE` block of `READINGS`:
added four rows (session HVN/LVN omitted per design — "optional", weekly/
composite are the meaningful ones):

- `vp_week.hvn` → "Weekly HVN shelf", reading "volume shelf"
- `vp_week.lvn` → "Weekly LVN gap", reading "low-volume gap"
- `vp_comp30.hvn` → "30d HVN shelf", reading "volume shelf"
- `vp_comp30.lvn` → "30d LVN gap", reading "low-volume gap"

All four are `$` (`_usd` formatter), matching the existing POC/VAL/VAH rows.

## Tests (TDD — written first, watched RED, then made GREEN)

`tests/data/test_structure.py`:

- `test_vprofile_hvn_lvn_known_distribution` — hand-built 7-bucket candle set
  (bucket=10): volumes `80:2, 90:60, 100:100(POC), 110:5, 120:20, 130:70,
  140:3`. Value-area expansion (va=0.70, total=260, threshold=182) walks
  100→+90(60)=160→+110(5)=165→+120(20)=185≥182, giving `val=90, vah=120`.
  Asserts the full dict: `{"poc": 100, "val": 90, "vah": 120, "hvn": 130,
  "lvn": 110}` — `hvn=130` is the max-volume bucket outside `[90,120]`
  (the 70-volume "shelf"); `lvn=110` is the min-volume bucket inside
  `[90,120]` excluding POC (the 5-volume "gap" in the middle, not a
  boundary).
- `test_vprofile_hvn_lvn_none_for_single_bucket_profile` — one candle, one
  bucket → `hvn` and `lvn` both `None` (no outside keys, no non-POC inside
  keys).
- `test_vprofile_hvn_none_when_value_area_spans_whole_range` — two
  equal-volume buckets (POC's share is under the 70% threshold, so expansion
  pulls in the only other bucket); the whole observed range becomes the
  value area → `hvn is None` (nothing outside), while `lvn` is still defined
  (the lone non-POC bucket inside VA).
- `test_vprofile_empty_candles_returns_none_for_all_keys` — empty candle list
  → all five keys `None`, confirming the early-return path.
- Updated `test_build_structure_shape`'s exact key-set assertion:
  `assert set(s["vp_week"]) == {"poc", "val", "vah", "hvn", "lvn"}` (was
  missing `hvn`/`lvn` — this is the one existing exact-equality assertion
  the design flagged to update, not weaken).

`tests/test_audit.py`:

- Extended `STATE["structure"]["vp_week"]` and `["vp_comp30"]` fixtures with
  `hvn`/`lvn` values.
- New `test_render_full_data_includes_volume_node_rows` asserts all four new
  rows render with the correct label/value pairs.

## Full-suite result

`PYTHONPATH=src python3 -m pytest tests/ -q` → **215 passed, 3 skipped**
(was 210 passed, 3 skipped; +5 new tests, no regressions, no skips changed).

`tests/data/test_conformance.py` passes unchanged (3/3) — the exemplar's
`vp_week.poc/val/vah` pointers still resolve; the additive `hvn`/`lvn` keys
don't affect pointer resolution.

## Fixture drift check

`git status` shows only source/test files modified:
- `src/openinterests/data/compute/structure.py`
- `src/openinterests/renderers/audit.py`
- `tests/data/test_structure.py`
- `tests/test_audit.py`

No file under `tests/fixtures/` or `exemplars/` is modified. `record_fixtures`
was not run (not needed — compute-only, no fetch layer touched).
