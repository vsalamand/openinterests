"""THE CAMPAIGN'S TREE CARRIES WHAT ITS SUITES READ. `scripts/mutate_execution.py` mutates a copy holding only the
files of `CARRIED`; a suite that reads a file left out fails there before any mutation, and the campaign stops with no
verdict. Measured on the dev box on 025d6e10 (2026-11-22): the order path's baseline red on 47 tests — the strategies'
initial configurations, the driver's file, the capture tool, the Testnet deploy script — all green in the repository.

These are the files those suites read from the repository by path, outside `src/`, `scripts/machine/`, `deploy/` and
`tests/fixtures/`, which the tree already carries whole."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import mutate_execution  # noqa: E402

READ_BY_PATH = [
    "docs/machine/DRIVER.json",                       # tests/test_strategies_arming.py, test_strategies_configuration.py
    "scripts/capture_screens.py",                     # tests/test_markets_address.py
    "scripts/deploy_testnet.sh",                      # tests/test_markets_address.py
]


def test_the_files_the_suites_read_by_path_are_carried():
    carried = set(mutate_execution.CARRIED)
    assert [p for p in READ_BY_PATH if p not in carried] == []


def test_every_strategy_configuration_is_carried():
    """`tests/test_strategies_initial_configurations.py` reads each file of `docs/strategies/configs/`."""
    configs = sorted(str(p.relative_to(ROOT)) for p in (ROOT / "docs/strategies/configs").glob("*.json"))
    assert configs and [p for p in configs if p not in set(mutate_execution.CARRIED)] == []


def test_every_carried_file_exists():
    assert [p for p in mutate_execution.CARRIED if not (ROOT / p).is_file()] == []
