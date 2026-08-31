# OpenInterests — Volume Nodes (HVN/LVN) — Design

**Date:** 2026-07-22
**Status:** Approved (autonomous build — roadmap B3, "volume and market profiles").

**Scope note:** B1 (multi-TF structure) already delivered the core volume/market profiles — `vp_session`/`vp_week`/`vp_comp30` with POC + value area — and CVD/taker flow already exist. So B3's genuine incremental value is the **volume nodes** the level map reacts to: the high-volume shelf beyond value (HVN) and the low-volume gap inside value (LVN). This is a compute-only enrichment of the existing profiles. (If a broader "volume/profiles" scope was intended, flag it — this is the defensible incremental piece.)

---

## 1. Change

Extend `vprofile()` (`compute/structure.py`) to also return, from the buckets it already computes:
- **`hvn`** — the highest-volume bucket price OUTSIDE the value area (`key < val` or `key > vah`): the nearest external volume **shelf** price actively resisting/supporting. `None` if no bucket sits outside the value area.
- **`lvn`** — the lowest-volume bucket price INSIDE the value area (`val <= key <= vah`, excluding the POC): the **gap** within value that price traverses fast. `None` if the value area has ≤1 non-POC bucket.

Return `{poc, val, vah, hvn, lvn}` (additive keys). Every profile that calls `vprofile` (`vp_session`, `vp_week`, `vp_comp30`) gains `hvn`/`lvn` automatically.

---

## 2. Audit table

Add to the Structure block of `READINGS`: `vp_week.hvn` "Weekly HVN shelf", `vp_week.lvn` "Weekly LVN gap", `vp_comp30.hvn` "30d HVN shelf", `vp_comp30.lvn` "30d LVN gap" (session HVN/LVN optional — the weekly/composite are the meaningful ones).

---

## 3. Testing

- `test_structure.py`: extend the `vprofile` tests — on a known bucket distribution, assert `hvn` = the highest-volume bucket outside [val,vah] and `lvn` = the lowest-volume bucket inside; `None` cases (single-bucket profile → hvn/lvn None; flat VA). Update any existing exact-dict assertion to include the new keys.
- `test_audit.py`: the new node rows render.
- Conformance unchanged (additive keys; the exemplar's `vp_week.poc/val/vah` still resolve). **No fetch, no fixture change.**

---

## 4. Decisions

| Decision | Choice | Rationale |
|---|---|---|
| HVN | **Max-volume bucket OUTSIDE value area** | The external shelf, distinct from POC (inside) |
| LVN | **Min-volume bucket INSIDE value area (excl. POC)** | The gap price traverses fast |
| Scope | **Compute-only extension of `vprofile`** | No fetch/fixture change → zero drift risk; B1 already did POC/VA |
| Copywriter | **No change** | Auto-surfaced via pointer index + audit table |

---

*End of design — volume nodes.*
