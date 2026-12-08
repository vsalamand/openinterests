"""THE HEAVY TESTS STILL RUN (Vincent, 2026-11-18: « Les tests déplacés tournent chaque nuit et avant merge lorsqu'une PR
affecte leur périmètre. Montre la liste exacte et vérifie que la sélection nocturne les exécute réellement »), EACH ON
ITS OWN PERIMETER (Vincent, 2026-11-21: « sélection des tests lourds fondée sur leur périmètre réel »): a PR pays the
heavy tests whose code it touches, all of them when it touches what rules them all; the night plays them all.

The PR lane and the nightly lane are read here from the workflows themselves, so that neither can drop them silently;
the PR lane's shell is run as written, on a list of changed paths."""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TESTS = ROOT / ".github" / "workflows" / "tests.yml"
NIGHTLY = ROOT / ".github" / "workflows" / "browser-nightly.yml"

#: THE EXACT LIST, each with a path of its own perimeter
HEAVY = {
    "tests/test_mutation_reprise.py": "scripts/mutate_execution.py",
    "tests/test_mutation_frontier.py": "src/openinterests/execution/execution.py",
    "tests/test_markets_facts_heavy_hour.py": "scripts/machine/markets_facts.py",
    "tests/test_markets_facts_daily_first.py": "src/openinterests/market/markets_facts.py",
    "tests/test_load_charge.py": "src/openinterests/orders/relay.py",
}


def _selected(changed: list, event: str = "pull_request") -> set:
    """The heavy files the PR lane's own shell selects for these changed paths."""
    text = TESTS.read_text()
    start = text.index("          ALL='")
    end = text.index('          echo "heavy=$HEAVY" >> "$GITHUB_OUTPUT"')
    shell = "\n".join(line[10:] for line in text[start:end].splitlines())
    shell = shell.replace("${{ github.event_name }}", event)
    script = f"printf '%s\\n' {' '.join(repr(c) for c in changed) or repr('')} > \"$CHANGED\"\n" \
             + shell.replace("/tmp/changed", '"$CHANGED"') + '\necho "$HEAVY"\n'
    import tempfile, os
    with tempfile.NamedTemporaryFile() as f:
        out = subprocess.run(["bash", "-c", script], env=dict(os.environ, CHANGED=f.name), capture_output=True,
                             text=True, check=True)
    return set(out.stdout.split())


def test_the_exact_list_is_marked_heavy_and_nothing_else_is():
    marked = {str(p.relative_to(ROOT)) for p in (ROOT / "tests").glob("test_*.py")
              if p.name != Path(__file__).name and ("\npytestmark = pytest.mark.heavy\n" in p.read_text()
                                                     or "\n@pytest.mark.heavy\n" in p.read_text())}
    assert marked == set(HEAVY)


def test_a_pr_touching_a_perimeter_runs_its_heavy_tests_and_only_its_group():
    for test, source in HEAVY.items():
        got = _selected([source])
        assert test in got, f"a PR changing {source} must run {test}"
        assert test in _selected([test]), f"a PR changing {test} itself must run it"
    #: A MARKETS CHANGE NEVER PAYS THE MUTATION TOOLING
    assert _selected(["src/openinterests/market/markets_facts.py"]) == {
        "tests/test_markets_facts_heavy_hour.py", "tests/test_markets_facts_daily_first.py"}
    #: THE LOAD RUN BUILDS ITS MARKET FROM THE CAPTURE (Codex on bbdedf6a: `scripts/load/charge.py` calls `capture.append`)
    assert "tests/test_load_charge.py" in _selected(["src/openinterests/market/capture.py"])
    #: THE LOAD RUN STARTS THE REAL SERVER AND ITS SIGN-IN (review of 2026-11-21: `scripts/load/serve.py` imports
    #: `web_decide`, `siwe`, `routes` and `serve_local`): a change of the order path's server pays the load test
    for path in ("src/openinterests/app/web_decide.py", "src/openinterests/account/siwe.py",
                 "src/openinterests/account/routes.py", "scripts/wallet/serve_local.py", "scripts/load/serve.py"):
        assert "tests/test_load_charge.py" in _selected([path]), path
    #: A PURELY VISUAL CHANGE STAYS OUT OF IT: the pages, their shell and style
    for path in ("src/openinterests/app/asset_page.py", "src/openinterests/app/ui.py",
                 "src/openinterests/app/markets_filters.py"):
        assert _selected([path]) == set(), path


def test_what_rules_them_all_and_a_hand_run_play_every_heavy_test():
    for path in ("tests/conftest.py", "pyproject.toml", ".github/workflows/tests.yml"):
        assert _selected([path]) == set(HEAVY), path
    assert _selected(["docs/PILOTAGE.md"], event="workflow_dispatch") == set(HEAVY)


def test_a_pr_outside_every_perimeter_does_not_pay_them():
    for path in ("src/openinterests/app/pages.py", "docs/PILOTAGE.md",
                 "tests/test_wallet_window.py", "src/openinterests/account/sessions.py"):
        assert _selected([path]) == set(), path


def test_the_pr_lane_leaves_heavy_out_then_runs_the_selected_files():
    text = TESTS.read_text()
    assert 'SELECT="not sdk_contract and not render and not heavy and not retired"' in text
    assert '-m "heavy and not sdk_contract and not render and not retired"' in text and "python -m pytest $HEAVY" in text


def test_the_nightly_lane_selects_every_heavy_test():
    """The heavy JOB's own run (fresh-context review of abba9d7b: the plan's collection carries the same expression)."""
    import yaml
    text = NIGHTLY.read_text()
    heavy = yaml.safe_load(text)["jobs"]["heavy"]
    runs = [s["run"] for s in heavy["steps"] if "python -m pytest tests" in (s.get("run") or "")]
    assert len(runs) == 1 and '-m "heavy and not sdk_contract and not render and not retired"' in runs[0], runs
    assert "--collect-only" not in runs[0]
    assert set(yaml.load(text, Loader=yaml.BaseLoader)["on"]) == {"workflow_dispatch", "schedule"}
