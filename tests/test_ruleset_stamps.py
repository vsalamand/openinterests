"""Every live version stamp has ONE source and a RULESET.md header.

The 2026-08-15 review found the cohort key forked between two files:
`cards/ruleset.py` said "intraday-1.0" while `scripts/intraday_scan.py`
carried its own literal "intraday-2.8", and RULESET.md's headers said
2.2 (lab) and 2.2 (swing) while the code ran 2.8 and 2.3. The stamp is
the cohort key — silent drift here mislabels every card it touches.

Two guards, one per failure mode:
- the scan's stamp IS the shared constant (identity, not an equal
  literal — an equal literal is the twin that drifts);
- every live stamp appears in a `## ` header of RULESET.md, so the
  pre-registration of record cannot claim a version the code does not
  run.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

from openinterests.cards import ruleset

REPO = Path(__file__).resolve().parent.parent


def _load_scan():
    spec = importlib.util.spec_from_file_location(
        "intraday_scan", REPO / "scripts" / "intraday_scan.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_the_scan_stamp_is_the_shared_constant_not_a_copied_literal():
    scan = _load_scan()
    assert scan.RULESET_ID is ruleset.LAB_RULESET


def test_every_live_stamp_has_a_ruleset_md_header():
    md = (REPO / "docs" / "RULESET.md").read_text(encoding="utf-8")
    headers = [ln for ln in md.splitlines() if ln.startswith("## ")]
    live = set(ruleset.RULESET.values()) | {ruleset.LAB_RULESET}
    for stamp in live:
        assert any(f"**{stamp}**" in h for h in headers), (
            f"{stamp} is a live stamp with no RULESET.md header — the "
            "doc of record claims a version the code does not run")


def test_the_launch_gated_swing_stamp_is_a_known_version():
    # `active_swing_ruleset` may lag RULESET["swing"] before a launch
    # instant; whatever it returns must still be a version the doc of
    # record and the management table both know.
    active = ruleset.active_swing_ruleset()
    assert active in ruleset.MANAGEMENT or active in ruleset.RULESET.values()
