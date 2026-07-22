# Chart data plumbing — report

Branch: `charts-hero`

## 1. `compute/structure.py` — `vprofile` gains `buckets`

Added `"buckets": [{"price": p, "vol": v} for p, v in sorted(buckets.items())]` to the
return dict, and `"buckets": []` to the empty-candles early return. POC/VAL/VAH/HVN/LVN
are computed exactly as before (byte-identical) — only the additive key changed.
`vp_session`, `vp_week`, `vp_comp30` (all call `vprofile`) automatically gain `buckets`.

## 2. `assemble.py` — persist `state["series"]["candles_4h"]`

After `c4h` is fetched, added:

```python
if c4h:
    state["series"] = safe("series", lambda: {
        "candles_4h": [
            {"t": c["t"], "o": float(c["o"]), "h": float(c["h"]), "l": float(c["l"]),
             "c": float(c["c"]), "v": float(c.get("vb", 0)) + float(c.get("vs", 0))}
            for c in c4h[-120:]
        ]
    }) or state.get("series")
```

No new fetch — reuses the already-fetched `c4h`. Guarded so `state["series"]` is only
set when `c4h` is present (truthy); if the `candles_4h` HTTP fetch itself fails, `c4h`
is `None` and the whole block is skipped (honest gap, key absent).

### Candle dict keys found

Confirmed from `adapters/binance.py::fetch_candles` and existing usage in
`compute/structure.py`/`compute/flow.py`: `t` (int, unix seconds), `o`, `h`, `l`, `c`
(floats), and volume split across `vb` (buy) + `vs` (sell) — no single `v` key on the
raw candle, so the trimmed series computes `v = vb + vs` per the design doc.

## Testing

- `tests/data/test_structure.py`: updated the 5 existing `vprofile` assertions
  (previously exact-dict-equality in several cases) to include the new `buckets` list,
  and extended `test_vprofile_poc_and_value_area` / the "whole range" test with explicit
  bucket assertions. Empty-candles case now asserts `buckets == []`. Added a
  `vp_week`-includes-`buckets` check in `test_build_structure_shape`. No POC/VAL/VAH/HVN/LVN
  value was changed in any assertion — only the dict shape gained `buckets`.
- `tests/data/test_assemble.py`: added
  `test_series_candles_4h_present_on_happy_path` (asserts `state["series"]["candles_4h"]`
  present, `0 < len <= 120`, each item has exactly `{t,o,h,l,c,v}` with `t` int and the
  rest float) and `test_series_absent_when_candles_4h_fetch_fails` (mocks the 4h klines
  fetch to raise `HttpError`; asserts `"series" not in state`, `"spot" in state` still
  present via the `c1h` fallback path, and a `candles_4h` gap recorded).
- `test_conformance.py` unaffected — reviewed; it resolves exemplar pointers under
  `SPINE_BLOCKS = {structure, perps, spot, levels, derived, options}` and never touches
  `structure.*.buckets` or `series`, so both additive changes are invisible to it. Still
  passes.

## Full suite

`PYTHONPATH=src python3 -m pytest tests/ -q` → **273 passed, 3 skipped** (271 baseline +
2 new tests, 3 skipped unchanged). All green.

## Fixture drift

`git status --short` shows only 4 modified files, all source/test — no
`tests/**/fixtures/*.json` touched:

```
 M src/openinterests/data/assemble.py
 M src/openinterests/data/compute/structure.py
 M tests/data/test_assemble.py
 M tests/data/test_structure.py
```

No new fetch was added; both changes are pure compute/assemble additions over data
already fetched by the existing pipeline.
