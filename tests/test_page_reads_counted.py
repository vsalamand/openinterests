"""THE PAGES' READS, COUNTED PER NETWORK, NEVER WAITED FOR (plan A3, lot 4a): every Hyperliquid read made for a page — the
desk's display reads, those `/api/warm` keeps warm, the book's — is counted in its network's own window
(`<root>/reads/<network>/`), never in the one the capture, the engine and the facts spend from (`<root>/reads/`): a page
never waits and never makes them wait. No ceiling yet (lot 4b)."""
from __future__ import annotations

import fcntl
import json
import threading
from collections import Counter

import pytest

from openinterests.research.machine.l4 import service as S
from openinterests.research.momentum_breakout import account_files as af, candles as cd, network, trades
from tests.momentum_testnet_double import ACCOUNT as A


def _ledger(root, net) -> Counter:
    got = Counter()
    for p in sorted((root / "reads" / net).glob("reads-*.jsonl")):
        for line in p.read_text().splitlines():
            got[json.loads(line)["who"]] += json.loads(line)["w"]
    return got


@pytest.mark.parametrize("net", [network.TESTNET, network.MAINNET])
def test_each_page_read_is_counted_in_its_network_s_window_only(tmp_path, monkeypatch, net):
    monkeypatch.setenv(network.ENV, net)
    svc = S.Service.__new__(S.Service)
    svc._reader, svc._momentum, svc._testnet_seen = (lambda body: {}), tmp_path, {}
    svc._now, svc._testnet_info = (lambda: "2026-11-16T10:00:00Z"), svc._read_testnet
    with svc.display_reads():
        svc._display_read({"type": "l2Book", "coin": "BTC"})
        svc._display_read({"type": "l2Book", "coin": "BTC"})         # served again: not read, not counted
    svc.warm_job(body={"type": "metaAndAssetCtxs"})()
    with af.account(A):
        trades.book(tmp_path, A, now_ms=0, post=lambda body: {})     # two DEXes, two reads each: 2 + 20
    assert _ledger(tmp_path, net) == {"display": 2, "warm": 20, "book": 44}
    assert not (tmp_path / "reads" / network.other(net)).exists() and not (tmp_path / "reads" / "window.json").exists()


def test_a_page_read_never_waits_nor_makes_the_capture_wait(tmp_path, monkeypatch):
    monkeypatch.setenv(network.ENV, network.TESTNET)
    (tmp_path / "reads").mkdir()

    def pages(n):
        for _ in range(n):
            cd.page_read(tmp_path, {"type": "metaAndAssetCtxs"}, "warm")
    #: 1 000 units, over any budget, the spenders' window held meanwhile; then one more, the pages' own window held
    for held, n in ((tmp_path / "reads" / "window.lock", 50), (tmp_path / "reads" / "testnet" / "window.lock", 1)):
        with open(held, "a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            t = threading.Thread(target=pages, args=(n,), daemon=True)
            t.start(), t.join(10)
            assert not t.is_alive(), f"a page read waited ({held.parent.name})"

    def waited(s):
        raise AssertionError(f"the capture waited {s} s for the pages")
    cd.pacer_for(tmp_path, "capture", sleep=waited).spend(900)
    assert _ledger(tmp_path, network.TESTNET) == {"warm": 1020}


def test_a_count_that_fails_never_fails_the_read(tmp_path, monkeypatch):
    monkeypatch.setenv(network.ENV, network.TESTNET)
    (tmp_path / "reads").write_text("not a folder")
    cd.page_read(tmp_path, {"type": "l2Book"}, "display")


def test_the_report_gives_units_per_minute_by_source(tmp_path):
    folder = tmp_path / "reads" / "testnet"
    folder.mkdir(parents=True)
    rows = [(0, 20, "warm"), (10, 20, "warm"), (70, 2, "display"), (75, 20, "warm")]
    (folder / "reads-1970-01-01.jsonl").write_text("".join(json.dumps({"t": t, "w": w, "who": who}) + "\n"
                                                            for t, w, who in rows))
    assert cd.page_reads(tmp_path, "testnet", "1970-01-01") == {
        "warm": {"median": 30, "peak": 40, "minutes": 2}, "display": {"median": 2, "peak": 2, "minutes": 1},
        "all": {"median": 31, "peak": 40, "minutes": 2}}
