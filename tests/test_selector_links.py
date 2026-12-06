"""EVERY FILE THAT RUNS ON MAINNET OR TESTS ITS PATH IS TIED TO THE TEST THAT READS IT (adversarial review M2 of #1640,
2026-12-06): `scripts/local_tests.py` selects, for a changed file outside `src/`, the tests naming its file between quotes
or importing its module by name. Ten tests loaded their file another way — `_load("deliver")`, a full path in one string,
a dotted name — and a change to the file they prove ran none of them before a push. Each pair below is the file and the
test that reads it; the selection must reach the test from the file alone.

Not here, said: `src/openinterests/orders/signer/signer.js` (read by `tests/test_orders_signer.py`). The local selection
reads no name for a file under `src/`, Python or not; tying it takes a change to `scripts/local_tests.py`, which only
Vincent's words release (`GATE`, `scripts/pr_says.py`)."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import local_tests  # noqa: E402

#: THE FILES BELOW ARE DATA HERE, never tested here: this test aims at none of them (`local_tests.aimed_at`)
NAMES_FILES_AS_DATA = True

#: (the file, the test that reads it)
LINKS = (
    ("scripts/deliver.py", "tests/test_deliver.py"),
    ("scripts/machine/heartbeat.py", "tests/test_unit_failure_alerts.py"),
    ("scripts/machine/signer_server.py", "tests/test_testnet_switch.py"),
    ("scripts/signer/testnet_journey.py", "tests/test_testnet_journey_probe.py"),
    ("scripts/machine/testnet_trial.py", "tests/test_testnet_trial.py"),
    ("scripts/machine/sandbox_probe.py", "tests/test_specialist_sandbox.py"),
    ("scripts/wallet/serve_local.py", "tests/test_wallet_window.py"),
    (".github/workflows/envsync.yml", "tests/test_ci_gating.py"),
    ("deploy/openinterests-paper.timer", "tests/test_mainnet_install_files.py"),
    ("deploy/requirements.txt", "tests/test_mainnet_install_files.py"),
    ("deploy/desk-requirements.txt", "tests/test_mainnet_install_files.py"),
    ("deploy/update.sh", "tests/test_update_sh.py"),
)


@pytest.fixture(scope="module")
def graph():
    return local_tests.graph_of(ROOT)


@pytest.mark.parametrize("path,test", LINKS, ids=[p for p, _ in LINKS])
def test_a_change_to_the_file_selects_the_test_that_reads_it(graph, path, test):
    assert (ROOT / path).exists() and (ROOT / test).exists(), (path, test)
    assert test in local_tests.concerned([path], graph=graph)
