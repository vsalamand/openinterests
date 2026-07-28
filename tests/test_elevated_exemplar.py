import json
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

from openinterests.read import load_read
from openinterests.validate import validate_read
from openinterests.renderers.long_form import render_long_form

REPO = Path(__file__).resolve().parent.parent
FIX = REPO / "tests" / "fixtures"
EXEMPLAR = REPO / "exemplars" / "BTC-auction-2026-07-16-1228Z.read.json"
STATE = json.loads((FIX / "2026-07-16-1228Z-state.json").read_text(encoding="utf-8"))
LINT = REPO / "scripts" / "brief_lint.py"


def _atom_multiset(read):
    out = []
    def add(a): out.append((a.pointer, float(a.value)))
    for a in read.verdict.atoms: add(a)
    for b in read.story:
        for a in b.atoms: add(a)
    for l in read.levels:
        for a in [l.trigger, l.distance_pct, l.spot_ref] + list(l.atoms): add(a)
    return sorted(out)


def test_exemplar_carries_the_trade_plan_recipe_and_passes_gates():
    # The atom-subset guard vs the v0.4 snapshot was retired with the
    # 2026-07-28 trade-plan pivot: the exemplar is now a deliberate rewrite,
    # not an elevation of the old read. What we guard instead is the SHAPE the
    # copywriter imitates.
    exemplar = load_read(EXEMPLAR)
    # bias = conditional thesis (carries its own condition level)
    assert any(ch.isdigit() for ch in exemplar.bias), "bias must name its condition level"
    # levels = conditional branches: if-trigger, target, invalidation
    for lv in exemplar.levels:
        chain = lv.prose_chain
        assert chain.startswith("Trigger:"), chain
        assert "Then:" in chain and "→" in chain, chain  # arrow-chain targets
        assert "Invalidation:" in chain, chain
    # story = the fixed metric walk, regime named first, one trap block at most
    assert "regime" in exemplar.story[0].prose.lower()
    assert sum(b.prose.lower().startswith("the trap") for b in exemplar.story) <= 1
    assert validate_read(exemplar, STATE) == []
    brief = render_long_form(exemplar)
    with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False, encoding="utf-8") as f:
        f.write(brief); tmp = f.name
    res = subprocess.run([sys.executable, str(LINT), tmp, "--state",
                          str(FIX / "2026-07-16-1228Z-state.json")],
                         capture_output=True, text=True)
    Path(tmp).unlink()
    assert res.returncode == 0, res.stdout + res.stderr


def test_prose_actually_differs_from_original():
    original = load_read(FIX / "2026-07-16-1228Z-read.json")
    elevated = load_read(EXEMPLAR)
    assert elevated.verdict.prose != original.verdict.prose, "prose should be elevated, not copied"
