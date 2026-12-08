"""The fast lane of `browser-nightly` in three parts, its slowest tests named (lot D, 2026-12-06: the two parts of the
last proofs ended at 14 min, the longest test alone taking 5 min in part 1; Vincent's rule: the fast path is the default
and the slow one is refused by the tooling). The parts are read from the workflow by `scripts/proof_coverage.py` and
`scripts/full_suite_green.py`: the three of them must agree with it."""
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
FLOW = ROOT / ".github" / "workflows" / "browser-nightly.yml"
sys.path.insert(0, str(ROOT / "scripts"))


def _fast_step() -> dict:
    jobs = yaml.safe_load(FLOW.read_text(encoding="utf-8"))["jobs"]
    return jobs["fast"], next(s for s in jobs["fast"]["steps"] if "whole fast suite" in s.get("name", ""))


def test_the_fast_lane_is_cut_into_three_parts_and_names_its_fifty_slowest_tests():
    job, step = _fast_step()
    assert job["strategy"]["matrix"]["shard"] == [1, 2, 3]
    assert "--shard=${{ matrix.shard }}/3" in step["run"], step["run"]
    assert "of 3" in step["name"], step["name"]
    assert "--durations=50" in step["run"], step["run"]
    assert not re.search(r"--shard=\S+/2\b", step["run"])


def test_each_part_names_its_failures_in_pytest_s_short_summary():
    """`scripts/deliver.py` reads a red part's log at once (Vincent, 2026-12-08: « On laisse pas courir 70 minutes si,
    tout de suite, on se rend compte que ça va pas »): each part prints its `FAILED`/`ERROR` lines (`-rfE`), and still
    lists its skips (`s`), which the strict lanes refuse."""
    jobs = yaml.safe_load(FLOW.read_text(encoding="utf-8"))["jobs"]
    for name in ("browser", "fast", "heavy"):
        runs = [s["run"] for s in jobs[name]["steps"] if "-p tests.proof_plugin" in (s.get("run") or "")]
        assert len(runs) == 1 and " -rfEs " in runs[0], name


def test_the_verifiers_read_three_fast_parts_from_the_workflow():
    import full_suite_green
    import proof_coverage
    assert [p for p, lane in proof_coverage.parts_of(FLOW) if lane == "fast"] == ["fast-1", "fast-2", "fast-3"]
    assert [j for j in full_suite_green.needed(FLOW) if j.startswith("fast")] == ["fast (1)", "fast (2)", "fast (3)"]


def test_the_failure_at_each_gesture_of_the_mainnet_switch_is_its_own_test():
    """The loop over the gestures took 282 to 351 s in one test, on one worker of part 1: one test per gesture, spread
    over the parts by their node ids."""
    import subprocess
    import os
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    out = subprocess.run([sys.executable, "-m", "pytest", "tests/test_mainnet_env.py", "--collect-only", "-q", "-p", "no:cacheprovider",
                          "-k", "a_failure_at_any_gesture"], cwd=ROOT, env=env, capture_output=True, text=True, timeout=300).stdout
    ids = [x for x in out.split("\n") if x.startswith("tests/") and "::" in x]
    import zlib
    sys.path.insert(0, str(ROOT / "tests"))
    from test_mainnet_env import GESTURES
    assert len(ids) == GESTURES and all("[" in x for x in ids), ids
    #: `tests/proof_plugin.py`'s own hash: the gestures are spread, no part of the three gets them all
    per_part = [sum(zlib.crc32(x.encode()) % 3 == i for x in ids) for i in range(3)]
    assert all(n >= GESTURES // 6 for n in per_part), per_part
