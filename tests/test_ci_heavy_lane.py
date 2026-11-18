"""THE HEAVY TESTS STILL RUN (Vincent, 2026-11-18: « Les tests déplacés tournent chaque nuit et avant merge lorsqu'une PR
affecte leur périmètre. Montre la liste exacte et vérifie que la sélection nocturne les exécute réellement »).

The PR lane leaves `heavy` out only outside its perimeter; the nightly lane selects `heavy`. Both are read here from
the workflows themselves, so that neither can drop them silently."""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TESTS = ROOT / ".github" / "workflows" / "tests.yml"
NIGHTLY = ROOT / ".github" / "workflows" / "browser-nightly.yml"

#: THE EXACT LIST, each with the perimeter that makes a PR run it
HEAVY = {
    "tests/test_mutation_reprise.py": "scripts/mutate_execution.py",
    "tests/test_mutation_frontier.py": "scripts/mutate_execution.py",
    "tests/test_markets_facts_heavy_hour.py": "scripts/machine/markets_facts.py",
    "tests/test_markets_facts_daily_first.py": "src/openinterests/market/markets_facts.py",
}


def _perimeter() -> re.Pattern:
    text = TESTS.read_text()
    found = re.search(r"grep -qE \\\n\s+'([^']+)'", text)
    assert found, "tests.yml decides `heavy` from the paths a PR touches"
    return re.compile(found.group(1))


def test_the_exact_list_is_marked_heavy_and_nothing_else_is():
    marked = {str(p.relative_to(ROOT)) for p in (ROOT / "tests").glob("test_*.py")
              if p.name != Path(__file__).name and "\npytestmark = pytest.mark.heavy\n" in p.read_text()}
    assert marked == set(HEAVY)


def test_a_pr_touching_each_perimeter_runs_its_heavy_tests():
    rule = _perimeter()
    for test, source in HEAVY.items():
        assert rule.match(source), f"a PR changing {source} must run {test}"
        assert rule.match(test), f"a PR changing {test} itself must run it"


def test_a_pr_outside_every_perimeter_does_not_pay_them():
    rule = _perimeter()
    for path in ("src/openinterests/research/momentum_breakout/pages.py", "docs/PILOTAGE.md",
                 "tests/test_wallet_window.py", "src/openinterests/account/sessions.py"):
        assert not rule.match(path), path


def test_the_pr_lane_leaves_heavy_out_only_when_outside_the_perimeter():
    text = TESTS.read_text()
    assert 'if [ "${{ steps.lane.outputs.heavy }}" != "yes" ]; then SELECT="$SELECT and not heavy"; fi' in text
    assert '-m "$SELECT"' in text


def test_the_nightly_lane_selects_every_heavy_test():
    text = NIGHTLY.read_text()
    assert re.search(r'-m "heavy and not sdk_contract and not render"', text)
    assert 'cron: "40 2 * * *"' in text
