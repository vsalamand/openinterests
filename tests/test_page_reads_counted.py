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

from openinterests.execution.l4 import service as S
from openinterests.account import files as af
from openinterests.market import candles as cd
from openinterests.execution import network
from openinterests.app import trades
from tests.momentum_testnet_double import ACCOUNT as A
from tests.test_account_routes import desk_scene  # noqa: F401 — the desk over a Testnet double
from tests.test_wiring_frontier import sdk_types  # noqa: F401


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
    with svc.page_reads("page"):
        svc._read_testnet({"type": "meta"})                          # a request's read outside the display: a page's
        with svc.press_reads():
            svc._read_testnet({"type": "meta"})                      # a press's: never a page's
            svc._display_read({"type": "frontendOpenOrders"})        # its status read after the trader answered: neither
    svc._read_testnet({"type": "meta"})                              # no request (Telegram, the trader): not a page's
    assert _ledger(tmp_path, net) == {"display": 2, "warm": 20, "book": 44, "page": 20}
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
    #: THE CAPTURE'S WHOLE ROOM, the background's ceiling at rest (framing 67) — never the pages' 1 020
    cd.pacer_for(tmp_path, "capture", sleep=waited).spend(cd.BACKGROUND_SHARE[network.TESTNET][0])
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


def test_a_desk_request_s_reads_are_counted_the_pane_s_as_the_display_s(desk_scene):
    """Codex adversarial review of aca5969a: `/api/asset/pane` read Testnet's listing (`_traded_here`) uncounted. Since
    a visitor's column is served (Codex adversarial review of befc375f), its reads are the pages' shared ones — counted
    as the display's, once."""
    from tests.test_account_routes import _call
    from openinterests.market import capture
    from openinterests.app import web_decide as W
    root = desk_scene.tn.sc.root
    capture.append(root, {"t_ms": desk_scene.tn.sc.t * 1000 - 30_000, "prev_day": {"COINA": "3"},
                          "ctx": {"COINA": ["2000000", "3.45", "3.45", "-0.00001", "50000000"]}})
    before = _ledger(root, network.current())
    status, text = _call(desk_scene.port, "GET", f"{W.PANE_PATH}?coin=coina", cookie=desk_scene.cookies["A"])
    assert status == 200 and json.loads(text)["html"]
    after = _ledger(root, network.current())
    assert after["display"] == before["display"] + 20 and after["page"] == before["page"]   # the listing, once


def test_a_day_without_page_reads_reports_none_never_a_crash(tmp_path):
    """On the VPS, Mainnet's window had no ledger yet: the report crashed instead of saying nothing was read."""
    from openinterests.market import candles
    assert candles.page_reads(tmp_path, "mainnet", "2026-11-17") == {}


def test_the_report_runs_like_every_other_machine_script(tmp_path):
    """The VPS's venv does not install the package: the script finds `src/` itself, as its siblings do."""
    import subprocess
    import sys
    from pathlib import Path
    script = Path(__file__).resolve().parents[1] / "scripts" / "machine" / "page_reads.py"
    out = subprocess.run([sys.executable, "-I", str(script), str(tmp_path), "testnet", "2026-11-17"],
                         capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr
    assert out.stdout.strip() == "{}"
