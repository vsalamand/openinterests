import json
import subprocess
import sys
import tempfile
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


def test_elevated_preserves_atoms_and_passes_gates():
    original = load_read(FIX / "2026-07-16-1228Z-read.json")
    elevated = load_read(EXEMPLAR)
    assert _atom_multiset(elevated) == _atom_multiset(original), "atoms must be identical"
    assert validate_read(elevated, STATE) == []
    brief = render_long_form(elevated)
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
