"""EVERY VISIBLE SURFACE HAS A VALIDATED REFERENCE, OR THE CI FAILS (Vincent, 2026-10-11: « toute nouvelle page
ou tout nouveau message visible doit avoir une référence validée, sinon la CI échoue »). The surfaces are
inventoried from the source (tests/ux_surfaces.py): every function that builds a page, every place that sends or
edits a Telegram message. Each is in tests/fixtures/ux/SURFACES.json with its references — each pinned by its
sha256 in a manifest whose validation is recorded — or, for a surface that existed without one on 2026-10-11,
as named debt, which can only shrink."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam
from tests.ux_surfaces import ROOT, inventory

REGISTRY = json.loads((ROOT / "tests" / "fixtures" / "ux" / "SURFACES.json").read_text())
#: THE DEBT OF 2026-10-11, frozen: a surface may leave it (gaining a validated reference, or removed), never enter it
DEBT_2026_10_11 = frozenset({
    "src/openinterests/research/momentum_breakout/market.py::standard_view",
    "src/openinterests/research/momentum_breakout/trades.py::ended_page",
    "src/openinterests/research/momentum_breakout/pages.py::fiche_page",
    "src/openinterests/research/momentum_breakout/pages.py::page_candidate",
    "src/openinterests/research/momentum_breakout/pages.py::page_scans",
    "src/openinterests/research/momentum_breakout/pages.py::page_strategy",
    "src/openinterests/research/momentum_breakout/pages.py::page_strategy_v3",
    "src/openinterests/research/momentum_breakout/pages.py::render",
    "src/openinterests/research/momentum_breakout/pages.py::render_live",
    "src/openinterests/research/momentum_breakout/pages.py::render_plan",
    "src/openinterests/research/momentum_breakout/web.py::pair_page",
    "src/openinterests/research/momentum_breakout/web.py::plan_page",
    "src/openinterests/research/paper/dashboard.py::_momentum_home",
    "src/openinterests/research/paper/dashboard.py::page_catalogue",
    "src/openinterests/research/paper/dashboard.py::page_home",
    "src/openinterests/research/paper/dashboard.py::page_journal",
    "src/openinterests/research/paper/dashboard.py::page_performance",
    "src/openinterests/research/paper/dashboard.py::page_trade",
    "src/openinterests/research/strategies/builder_page.py::builder_page",
    "src/openinterests/research/strategies/edit_page.py::edit_page",
    "src/openinterests/research/strategies/pages.py::catalogue",
    "src/openinterests/research/strategies/preview_page.py::preview_page",
    "scripts/machine/momentum_unit_alert.py::main",
    "src/openinterests/research/machine/l4/emission.py::_void",
    "src/openinterests/research/machine/l4/service.py::_commande",
    "src/openinterests/research/machine/l4/service.py::_lien_web",
    "src/openinterests/research/paper/pilot.py::_send",
})


@pytest.mark.parametrize("kind", ["pages", "messages"])
def test_every_surface_in_the_source_is_registered_and_none_registered_is_gone(kind):
    found, known = inventory()[kind], set(REGISTRY[kind])
    assert found - known == set(), f"NEW {kind} without a validated reference: {sorted(found - known)}"
    assert known - found == set(), f"registered {kind} no longer in the source: {sorted(known - found)}"


def test_the_debt_only_shrinks():
    debt = {k for kind in ("pages", "messages") for k, v in REGISTRY[kind].items() if "debt" in v}
    assert debt <= DEBT_2026_10_11, f"a surface entered the debt: {sorted(debt - DEBT_2026_10_11)}"


def _references():
    for kind in ("pages", "messages"):
        for key, entry in sorted(REGISTRY[kind].items()):
            for ref in entry.get("refs", ()):
                yield key, ref


@pytest.mark.parametrize("key, ref", list(_references()), ids=lambda x: x if isinstance(x, str) else x["manifest"])
def test_each_reference_is_pinned_and_validated(key, ref):
    manifest = ROOT / ref["manifest"]
    m = json.loads(manifest.read_text())
    assert m.get("validated"), f"{ref['manifest']} not validated by Vincent yet — {key} cannot ship"
    #: A CANDIDATE awaiting Vincent's grouped decision (the four journeys, 2026-10-29) stands for its state until he
    #: decides — listed state by state in its manifest, never merged as validated: validated, it moves into « states »
    pins = dict(m["states"], **(m.get("candidate") or {}).get("states", {}))
    for state in ref["states"]:
        assert state in pins, f"{key}: reference « {state} » absent from {ref['manifest']}"
        f = manifest.parent / f"{state}.html"
        assert f.exists() and hashlib.sha256(f.read_bytes()).hexdigest() == pins[state], \
            f"{key}: « {state} » differs from its validated pin"


def test_no_page_address_outside_the_validated_patterns(tmp_path, sdk_types):
    """A NEW PAGE FROM A FUNCTION ALREADY REGISTERED (review, 2026-10-11): the functions are inventoried above;
    the addresses a full render of the path scene writes (Momentum and another strategy) are checked here
    against the validated patterns. Scope, said: what this scene renders — a plan to decide, a recommendation,
    their markets and lists; a page only some other state renders is covered by its builder's references."""
    from tests.test_parcours_common import Path_
    from tests.ux_surfaces import page_pattern
    s = Path_(tmp_path)
    s.tn.notify()
    s.propose()
    found = {page_pattern(k) for k in s.site()}
    allowed = set(REGISTRY["page_paths"]["patterns"])
    assert found - allowed == set(), f"NEW page addresses without a validated reference: {sorted(found - allowed)}"
