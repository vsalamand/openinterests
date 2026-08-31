"""Protection effective du patrimoine technique (REGLE-CONSERVATION-BRIQUES).

Fails the build when a registered brick is deleted or moved without the
registry being updated, when a py brick stops importing, or when the VPS
collector configs disappear. Deliberately light: it protects traceability,
it certifies neither functional equivalence nor strategy validity.
"""
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REG = ROOT / "docs" / "BRIQUES.md"


def _paths():
    out = []
    for row in REG.read_text().splitlines():
        if not row.startswith("|") or row.startswith("|---"):
            continue
        for m in re.findall(r"`([\w./-]+\.(?:py|service|sh))`", row):
            out.append(m)
        for m in re.findall(r"`(src/[\w./-]+/|deploy/[\w./-]+/)`", row):
            out.append(m)
    return sorted(set(out))


def test_registry_exists_and_names_bricks():
    assert REG.exists()
    assert len(_paths()) >= 10


def test_every_registered_brick_path_exists():
    missing = [p for p in _paths() if not (ROOT / p).exists()]
    assert not missing, (
        f"briques enregistrees ABSENTES du repo: {missing} — une suppression/"
        "deplacement exige la mise a jour du registre (destination de "
        "conservation + motif), jamais un delete silencieux")


def test_python_bricks_still_import():
    mods = ["openinterests.data.adapters.binance",
            "openinterests.data.adapters.deribit",
            "openinterests.data.adapters.hyperliquid",
            "openinterests.data.compute.flow",
            "openinterests.data.compute.structure",
            "openinterests.data.compute.options",
            "openinterests.data.assemble"]
    r = subprocess.run(
        ["python3", "-c", "import sys; sys.path.insert(0,'src'); " +
         "; ".join(f"import {m}" for m in mods) + "; print('ok')"],
        capture_output=True, text=True, cwd=ROOT)
    assert "ok" in r.stdout, r.stderr[-400:]


def test_collectors_are_not_silently_disabled():
    # The decommission guard must touch ONLY the product runners, never the
    # collectors (irreplaceable collection -> Vincent escalation).
    for f in ("deploy/hlflow_ws.py", "deploy/hlflow.service",
              "deploy/hlpos_cron.py", "scripts/archive_hl.py"):
        assert (ROOT / f).exists(), f
        assert ".decommissioned" not in (ROOT / f).read_text(), (
            f"{f}: un collecteur ne se met jamais sous la garde de "
            "decommission produit — separer service et collecte")
