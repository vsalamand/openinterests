"""THE INITIAL CONFIGURATIONS OF THE SIX SWING CANDIDATES (docs/strategies/configs/, decisions D1-D11 of Vincent,
2026-10-15): one strategy document per version, in the store's own format. Each passes the code's own checks — the
editor's validation (roles and the rule after the fill included), the side's contradiction, the 4h clock, the rule
after the fill at activation — is created and saved by the store as it is, passes the activation's checks, and every
criterion is computed. Nothing here writes outside a temporary directory."""
from __future__ import annotations

import json
import tempfile
from pathlib import Path

import pytest

from openinterests.research.strategies import after_fill, registry, roles, store
from openinterests.research.strategies import document as doc
from openinterests.research.strategies import evaluate as ev
from tests.test_strategies_timeframes import reading as recorded

CONFIGS = Path(__file__).resolve().parents[1] / "docs" / "strategies" / "configs"
#: D1: 1 Long + Short, 2 Long + Short, 3 Long + Short, 4 Long + Short, 5 Long, 6 Short A + B
EXPECTED = {"1-long-breakout-after-consolidation", "1-short-breakout-after-consolidation",
            "2-long-expansion-after-compression", "2-short-expansion-after-compression",
            "3-long-pullback-in-a-trend", "3-short-pullback-in-a-trend",
            "4-long-rejected-breakout", "4-short-rejected-breakout",
            "5-long-reversal-after-capitulation", "6a-short-deleveraging-breakdown", "6b-short-deleveraging-sweep"}


def configs() -> dict:
    return {p.stem: json.loads(p.read_text()) for p in sorted(CONFIGS.glob("*.json"))}


def test_one_file_per_version_of_d1():
    assert set(configs()) == EXPECTED


@pytest.mark.parametrize("name", sorted(EXPECTED))
def test_each_passes_the_code_s_own_checks(name):
    d = configs()[name]
    assert doc.validate(d, editable=True) == []
    assert store.contradiction(d) is None and store.cadence(d) is None and after_fill.at_activation(d) is None
    crits = d["selection"]["criteria"]
    assert all(c.get("role") in roles.allowed(c) for c in crits)
    assert all(registry.status(c) == registry.COMPUTED for c in crits)
    comp = d["result"]["composition"]
    assert comp["direction"] == ("long" if "-long-" in name else "short") and "after_fill" in comp
    assert "hypothesis" in d["rules_text"]


@pytest.mark.parametrize("name", sorted(EXPECTED))
def test_each_is_created_saved_and_passes_the_activation_s_checks_in_a_scratch_store(name):
    d, root = configs()[name], Path(tempfile.mkdtemp())
    store.create(root, ident=d["id"], name=d["name"], rules=d, now="2026-10-15T00:00:00.000Z")
    v = store.save(root, d["id"], now="2026-10-15T00:00:00.000Z")
    assert v["version"] == 1 and doc.fingerprint(v) == doc.fingerprint(d)
    assert store._checked(root, d["id"], "activated")["version"] == 1      # reads only; nothing activated


@pytest.mark.parametrize("name", sorted(EXPECTED))
def test_each_criterion_gets_a_verdict_on_recorded_candles(name):
    out = ev.evaluate(configs()[name], recorded("AVAX"))
    assert all(v.state != ev.NOT_COMPUTED for v in out["verdicts"])


def test_the_consolidation_and_the_compression_are_measured_by_the_range_width():
    """Vincent, 2026-10-15 (a): the range width qualifies 1 as it does 2 — never the 30-day change."""
    for name, d in configs().items():
        if name[0] in "12":
            crits = d["selection"]["criteria"]
            width = [c for c in crits if c["element"] == "m.range_width"]
            assert len(width) == 1 and width[0]["role"] == roles.ABSTAIN, name
            assert not any(c["element"] == "m.change" and c["params"]["window"] == "30d" for c in crits), name
