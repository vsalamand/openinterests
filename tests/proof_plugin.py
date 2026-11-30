"""THE PROOF SPREAD OVER SEVERAL GITHUB MACHINES (discovery 79, 2026-11-30), loaded by the proof alone
(`-p tests.proof_plugin`): no other run changes. `--shard i/k` keeps the tests whose node id hashes to `i` of `k` —
every test in exactly one part, the same on every run and every machine —; `--outcomes` writes each test played and its
outcome, which `scripts/proof_coverage.py` holds against the tests collected."""
from __future__ import annotations

import pytest


def pytest_addoption(parser):
    parser.addoption("--shard", default=None, help="i/k: this part of k, by a stable hash of each test's node id")
    parser.addoption("--outcomes", default=None, help="write `<node id>\t<outcome>` for every test played to this file")


def _shard_of(config):
    raw = config.getoption("--shard", default=None)
    if not raw:
        return None
    i, k = (int(x) for x in raw.split("/"))
    if not 1 <= i <= k:
        raise pytest.UsageError(f"--shard {raw}: i must be within 1..k")
    return i, k


def _keep_shard(config, items) -> None:
    import zlib
    part = _shard_of(config)
    if part is None:
        return
    i, k = part
    kept = [it for it in items if zlib.crc32(it.nodeid.encode()) % k == i - 1]
    dropped = [it for it in items if zlib.crc32(it.nodeid.encode()) % k != i - 1]
    if dropped:
        config.hook.pytest_deselected(items=dropped)
    items[:] = kept


#: THE OUTCOMES, WRITTEN BY THE PROCESS THAT RECEIVES EVERY REPORT (under xdist the controller, never a worker): the worst
#: of a test's phases — an error in its setup or teardown, a failure, a skip, an expected failure, a pass
_RANK = {"passed": 0, "xfailed": 1, "skipped": 2, "failed": 3, "error": 4}
_OUTCOMES: dict = {}


def pytest_runtest_logreport(report):
    if report.when == "call":
        got = "xfailed" if getattr(report, "wasxfail", None) is not None and report.skipped else report.outcome
    elif report.failed:
        got = "error"
    elif report.skipped:
        got = "xfailed" if getattr(report, "wasxfail", None) is not None else "skipped"
    else:
        return
    now = _OUTCOMES.get(report.nodeid)
    if now is None or _RANK[got] > _RANK[now]:
        _OUTCOMES[report.nodeid] = got


def pytest_sessionfinish(session, exitstatus):
    path = session.config.getoption("--outcomes", default=None)
    if not path or hasattr(session.config, "workerinput"):
        return
    with open(path, "w", encoding="utf-8") as f:
        for nodeid, got in sorted(_OUTCOMES.items()):
            f.write(f"{nodeid}\t{got}\n")


@pytest.hookimpl(trylast=True)
def pytest_collection_modifyitems(config, items):
    _keep_shard(config, items)
