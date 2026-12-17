"""The spread proof's verifier (`scripts/proof_coverage.py`): it accepts a complete proof and refuses each missing part."""
from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("proof_coverage", ROOT / "scripts" / "proof_coverage.py")
PC = importlib.util.module_from_spec(spec)
spec.loader.exec_module(PC)

PARTS = [("browser-1", "browser"), ("browser-2", "browser"), ("fast-1", "fast"), ("heavy", "heavy"), ("sdk", "sdk")]
TESTS = ["tests/a.py::t1", "tests/a.py::t2", "tests/b.py::t[1]", "tests/c.py::heavy", "tests/d.py::fast"]
SDK = ["tests/s.py::contract"]


def proof(tmp_path, **change):
    (tmp_path / "expected-tests.txt").write_text("\n".join(TESTS) + "\n")
    (tmp_path / "expected-sdk.txt").write_text("\n".join(SDK) + "\n")
    rows = {"browser-1": ["tests/a.py::t1\tpassed"], "browser-2": ["tests/a.py::t2\tpassed", "tests/b.py::t[1]\txfailed"],
            "fast-1": ["tests/d.py::fast\tpassed"], "heavy": ["tests/c.py::heavy\tpassed"],
            "sdk": ["tests/s.py::contract\tpassed"]}
    rows.update(change)
    for part, lines in rows.items():
        if lines is not None:
            (tmp_path / f"outcomes-{part}.tsv").write_text("\n".join(lines) + ("\n" if lines else ""))
    return PC.check(tmp_path, PARTS)


def test_a_complete_proof_is_accepted(tmp_path):
    refused, summary, skipped = proof(tmp_path)
    assert refused == [] and skipped == [] and "5 tests and 1 SDK" in summary


def test_a_missing_part_is_refused(tmp_path):
    refused, _, _ = proof(tmp_path, **{"browser-2": None})
    assert "part browser-2 missing: no outcomes-browser-2.tsv" in refused
    assert "tests/a.py::t2: required, played in no part" in refused


def test_an_empty_part_is_refused(tmp_path):
    assert "part heavy played no test" in proof(tmp_path, heavy=[])[0]


def test_a_required_test_played_nowhere_is_refused(tmp_path):
    refused, _, _ = proof(tmp_path, **{"fast-1": ["tests/zzz.py::other\tpassed"]})
    assert refused == ["tests/d.py::fast: required, played in no part"]


def test_a_failure_or_an_error_is_refused(tmp_path):
    assert "tests/a.py::t1: failed (browser-1)" in proof(tmp_path, **{"browser-1": ["tests/a.py::t1\tfailed"]})[0]
    assert "tests/c.py::heavy: error (heavy)" in proof(tmp_path, heavy=["tests/c.py::heavy\terror"])[0]


def test_a_skip_is_refused_outside_the_fast_lane_and_listed_inside_it(tmp_path):
    assert "tests/a.py::t1: skipped (browser-1)" in proof(tmp_path, **{"browser-1": ["tests/a.py::t1\tskipped"]})[0]
    refused, _, skipped = proof(tmp_path, **{"fast-1": ["tests/d.py::fast\tskipped"]})
    assert refused == [] and skipped == ["tests/d.py::fast"]


def test_the_sdk_contract_must_be_played_in_its_own_part(tmp_path):
    refused, _, _ = proof(tmp_path, sdk=["tests/a.py::t1\tpassed"], **{"fast-1": ["tests/d.py::fast\tpassed",
                                                                                    "tests/s.py::contract\tpassed"]})
    assert "tests/s.py::contract: SDK form contract, not played in the sdk part" in refused


def test_an_unknown_inventory_is_refused(tmp_path):
    proof(tmp_path)
    (tmp_path / "expected-sdk.txt").write_text("")
    assert "expected-sdk.txt absent or empty: the tests required are not known" in PC.check(tmp_path, PARTS)[0]


def test_the_parts_are_read_from_the_workflow(tmp_path):
    flow = tmp_path / "w.yml"
    #: `due`, THE DAILY RUN'S GATE (2026-12-17), PLAYS NO TEST: never a part
    flow.write_text("jobs:\n  due: {}\n  plan: {}\n  browser:\n    strategy:\n      matrix:\n        shard: [1, 2, 3]\n"
                    "  sdk: {}\n  verify: {}\n")
    assert PC.parts_of(flow) == [("browser-1", "browser"), ("browser-2", "browser"), ("browser-3", "browser"),
                                 ("sdk", "sdk")]


def test_conftest_shards_cover_every_test_once(tmp_path):
    """`--shard i/k` (tests/proof_plugin.py): the parts of one collection are disjoint and together are the whole."""
    import subprocess
    import sys
    t = tmp_path / "test_many.py"
    t.write_text("import pytest\n@pytest.mark.parametrize('n', range(40))\ndef test_n(n):\n    pass\n")
    got = []
    for i in (1, 2, 3):
        out = tmp_path / f"o{i}.tsv"
        r = subprocess.run([sys.executable, "-m", "pytest", str(t), "-q", "-p", "no:cacheprovider", "-p", "tests.proof_plugin", f"--shard={i}/3",
                            f"--outcomes={out}"], cwd=tmp_path, capture_output=True, text=True,
                           env={"PYTHONPATH": f"{ROOT / 'src'}:{ROOT}", "PATH": "/usr/bin:/bin"})
        assert r.returncode == 0, r.stdout[-2000:] + r.stderr[-2000:]
        got.append([x.split("\t")[0] for x in out.read_text().split("\n") if x])
    flat = [x for g in got for x in g]
    assert len(flat) == 40 and len(set(flat)) == 40 and all(got)


def test_a_strict_lane_s_test_skipped_elsewhere_is_never_counted_played(tmp_path):
    """Fresh-context review of 10471dcc: a browser test also selected by the fast lane, skipped there, its browser part
    truncated — the fast skip alone counted it played. With the browser lane's own inventory, it is refused."""
    proof(tmp_path)
    (tmp_path / "expected-browser.txt").write_text("tests/a.py::t1\ntests/a.py::t2\ntests/b.py::t[1]\n")
    refused, _, _ = proof(tmp_path, **{"browser-1": ["tests/zzz.py::other\tpassed"],
                                       "fast-1": ["tests/d.py::fast\tpassed", "tests/a.py::t1\tskipped"]})
    assert "tests/a.py::t1: required in the browser lane, not played there" in refused
    (tmp_path / "expected-browser.txt").write_text("tests/a.py::t2\n")
    assert proof(tmp_path)[0] == []


def test_a_test_skipped_in_every_part_is_never_counted_played(tmp_path):
    """Run 46433540558 on 81e976f5: 45 tests skipped in the fast lane and played nowhere else (Testnet-only paths,
    PGPy kept out of GitHub) were counted in « 11219 played ». They are said apart, listed; a fast-lane skip of a test
    played in another lane is no skip of the proof."""
    refused, summary, skipped = proof(tmp_path, **{"fast-1": ["tests/d.py::fast\tskipped", "tests/a.py::t1\tskipped"]})
    assert refused == [] and skipped == ["tests/d.py::fast"]
    assert "5 played" in summary and "1 skipped in every part" in summary


def test_a_pr_verdict_names_its_parts_its_lenient_lanes_and_may_go_without_the_sdk(tmp_path):
    """Lot 2 of discovery 79 (the PR lanes in parallel): the PR's two verdicts hold their own parts — `tests` the fast
    parts, the heavy tests and the SDK contract; `journeys` its parts alone, no SDK there. A part a small selection
    leaves empty is no refusal there; a test of the selection played nowhere still is."""
    (tmp_path / "expected-tests.txt").write_text("tests/j.py::a\ntests/j.py::b\n")
    (tmp_path / "outcomes-journey-1.tsv").write_text("tests/j.py::a\tpassed\ntests/j.py::b\tpassed\n")
    (tmp_path / "outcomes-journey-2.tsv").write_text("")
    parts = [("journey-1", "journey"), ("journey-2", "journey")]
    assert PC.check(tmp_path, parts, sdk=False, allow_empty=True)[0] == []
    assert "part journey-2 played no test" in PC.check(tmp_path, parts, sdk=False)[0]
    assert "expected-sdk.txt absent or empty: the tests required are not known" in PC.check(tmp_path, parts)[0]
    (tmp_path / "outcomes-journey-1.tsv").write_text("tests/j.py::a\tpassed\ntests/j.py::b\tskipped\n")
    assert "tests/j.py::b: skipped (journey-1)" in PC.check(tmp_path, parts, sdk=False, allow_empty=True)[0]
    assert PC.check(tmp_path, parts, sdk=False, allow_empty=True, lenient={"journey"})[0] == []
    assert PC.main([str(tmp_path), "--parts", "journey-1:journey,journey-2:journey", "--no-sdk",
                    "--allow-empty-parts", "--lenient", "journey"]) == 0
    assert PC.main([str(tmp_path), "--parts", "journey-1:journey,journey-2:journey", "--no-sdk"]) == 1
