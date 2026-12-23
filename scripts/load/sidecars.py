#!/usr/bin/env python3
"""WHAT RUNS BESIDE THE CONFIRMATIONS (beta Mainnet mandate §11.3.4): the hourly pass (`scripts/machine/markets_facts.py`,
the real script, its own pacing), the minute's render of the common pages (`ui.pages`, `strategy_pages.render` — the
paper unit's rendering, run alone: the paper pilot itself is not replayed) and twenty Builder « Check » sent together to
the strategy editor (`scripts/machine/strategy_editor.py`, the real one) — each its own process, its reads sent to the
fake through the bench's guard, on a synthetic day of `--markets` markets whose capture is now.

    python3 scripts/load/sidecars.py day --root <dir> [--markets 60]
    python3 scripts/load/sidecars.py render --root <dir> --site <dir> [--every 60] [--times 3]

`start(run)` (from `charge.py`) builds the day, starts the three, fires the Checks while the pass runs, and returns a
callable that stops them and gives their measures."""
from __future__ import annotations

import argparse
import http.client
import json
import os
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
NOBODY = "0x" + "0" * 39 + "9"
#: THE BUILDER'S CHECK AS ITS PAGE SENDS IT (`tests/test_ideas_judge.PREVIEW`): a simple long strategy, 4H
CHECK = {"direction": "long", "unit": "4h", "context": [{"reading": "Spot bid", "window": "24h"}],
         "setup": [{"metric": "price_change", "window": "24h", "op": "above", "value": "0"}],
         "n": "20", "entry_pct": "1", "r": "2", "candles": "6"}


def day(root: Path, markets: int) -> None:
    """A synthetic day: `markets` markets captured now, the starting strategies installed and active, the trader no one."""
    sys.path[:0] = [str(REPO / "src")]
    os.environ.setdefault("OI_NETWORK", "testnet")
    from openinterests.account import files as account_files
    from openinterests.market import capture
    from openinterests.ideas import trade_ideas as ideas
    from openinterests.execution import network
    root.mkdir(parents=True, exist_ok=True)
    (root / network.current()).mkdir(parents=True, exist_ok=True)
    (root / network.current() / "state.json").write_text(json.dumps({"account": NOBODY}))
    now = int(time.time() * 1000)
    coins = ["BTC", "ETH", "SOL", "AVAX", "ARB", "BNB", "XRP", "kPEPE"] + [f"C{i:03d}" for i in range(markets)]
    coins = coins[:markets]
    with account_files.account(NOBODY):
        ideas.install(root, now_iso=time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime(now / 1000)))
        for back in (25 * 3_600_000, 3_600_000, 60_000):        # the windows Markets compares (24h, 1h): kept captures
            capture.append(root, {"t_ms": now - back, "prev_day": {c: "1.0" for c in coins},
                                  "ctx": {c: ["100000", "1.0", "1.0", "0.00001", str(10_000_000 + i)]
                                          for i, c in enumerate(coins)}})
        account_files.mine(root).mkdir(parents=True, exist_ok=True)
        (account_files.mine(root) / "markets-states.json").write_text(json.dumps({"words": {}, "hrefs": {}, "plans": {}}))


def render(root: Path, site: Path, every: float, times: int) -> None:
    """The minute's render of the common pages, `times` times, every `every` seconds: each one's duration printed."""
    sys.path[:0] = [str(REPO / "src")]
    os.environ.setdefault("OI_NETWORK", "testnet")
    from openinterests.account import files as account_files
    from openinterests.app import strategy_pages as spages
    from openinterests.app import ui
    from openinterests.market import capture
    from openinterests.market import chart, chart_tools
    from openinterests.app import columns
    for _ in range(times):
        t0 = time.perf_counter()
        now = int(time.time() * 1000)
        cap = capture.latest(root, now_ms=now)
        with account_files.common():
            files = ui.pages([], capture=cap, now_ms=now, held={}, config=columns.default(), common=True)
        files[chart.LIBRARY_FILE], files[chart_tools.TOOLS_FILE] = chart.library(), chart_tools.tools()
        with account_files.account(NOBODY):
            files.update(spages.render(root, now_ms=now))
        for rel, text in files.items():
            (site / rel).parent.mkdir(parents=True, exist_ok=True)
            (site / rel).write_text(text)
        print(json.dumps({"render_s": round(time.perf_counter() - t0, 2), "files": len(files)}), flush=True)
        time.sleep(max(every - (time.perf_counter() - t0), 0))


def _guarded_env(run, unit: str) -> dict:
    """The environment of a sidecar: the bench's guard loaded first (`sitecustomize`), the fake its outside world."""
    g = run.out / "guard"
    g.mkdir(exist_ok=True)
    shutil.copy(HERE / "guard.py", g / "sitecustomize.py")
    (run.out / "side" / "registry").mkdir(parents=True, exist_ok=True)
    return dict(os.environ, PYTHONPATH=f"{g}:{REPO / 'src'}", OI_BENCH_ROOT=str(run.out / "side"),
                OI_BENCH_UNIT=unit, OI_BENCH_FAKE_PORT=str(run.fake_port), OI_MOMENTUM_DIR=str(run.out / "day"),
                OI_NETWORK="testnet")


def start(run, *, markets: int = 60, checks: int = 20):
    """Start the three beside the burst; returns `join()` -> their measures."""
    root = run.out / "day"
    subprocess.run([run.py, str(HERE / "sidecars.py"), "day", "--root", str(root), "--markets", str(markets)],
                   check=True, capture_output=True, env=dict(os.environ, PYTHONPATH=str(REPO / "src")))
    #: ONE MACHINE, ONE MINUTE (`orders.budget`): the pass spends from the service's own read window, as on the VPS where
    #: both read one data folder
    served = Path(json.loads((run.data / "service.json").read_text())["root"]) / "reads"
    served.mkdir(parents=True, exist_ok=True)
    if not (root / "reads").exists():
        (root / "reads").symlink_to(served, target_is_directory=True)
    port = run.api + 10
    procs = {}
    procs["hourly-pass"] = subprocess.Popen([*run.vps, str(REPO / "scripts/machine/markets_facts.py")],
                                            env=_guarded_env(run, "markets-facts"), stdout=subprocess.DEVNULL,
                                            stderr=open(run.out / "hourly-pass.err", "w"))
    procs["editor"] = subprocess.Popen([*run.vps, str(REPO / "scripts/machine/strategy_editor.py"), "--port", str(port)],
                                       env=_guarded_env(run, "strategy-editor"), stdout=subprocess.DEVNULL,
                                       stderr=open(run.out / "editor.err", "w"))
    procs["minute-render"] = subprocess.Popen(
        [*run.vps, str(HERE / "sidecars.py"), "render", "--root", str(root), "--site", str(run.out / "site"),
         "--every", "60", "--times", "3"], env=_guarded_env(run, "paper"), stdout=subprocess.PIPE, text=True,
        stderr=open(run.out / "render.err", "w"))
    t_started = time.time()
    for name, p in procs.items():
        run.sampler.watch(name, p.pid)
    checked = []

    def one():
        t0 = time.perf_counter()
        status = 0
        try:
            c = http.client.HTTPConnection("127.0.0.1", port, timeout=120)
            c.request("POST", "/api/strategies/ideas-preview", body=json.dumps({"fields": CHECK}),
                      headers={"Content-Type": "application/json", "X-OI-Decide": "1"})
            r = c.getresponse()
            status = r.status
            r.read()
        except OSError:
            status = 0
        checked.append((round((time.perf_counter() - t0) * 1000), status))

    def fire():
        time.sleep(3)                                            # the editor up, the pass under way
        threads = [threading.Thread(target=one) for _ in range(checks)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
    firing = threading.Thread(target=fire)
    firing.start()

    def join(limit_s: float = 240) -> dict:
        firing.join()
        try:
            code = procs["hourly-pass"].wait(timeout=max(limit_s - (time.time() - t_started), 1))
        except subprocess.TimeoutExpired:
            code = None                                          # still running: stopped, said
        took = round(time.time() - t_started, 1)
        for p in procs.values():
            if p.poll() is None:
                p.terminate()
        renders = [json.loads(x) for x in (procs["minute-render"].communicate(timeout=30)[0] or "").splitlines()
                   if x.startswith("{")]
        weight = {}
        reg = run.out / "fake.jsonl"
        for line in reg.read_text().splitlines():
            row = json.loads(line)
            if row.get("unit") in ("markets-facts", "strategy-editor", "paper") and row.get("status") == 200:
                weight[row["unit"]] = weight.get(row["unit"], 0) + (row.get("weight") or 0)
        ms = sorted(m for m, _s in checked)
        return {"hourly_pass": {"exit": code, "seconds": took if code is not None else f">{took}",
                                "log_tail": (run.out / "hourly-pass.err").read_text()[-600:]},
                "checks": {"n": len(checked), "ok": sum(1 for _m, s in checked if s == 200), "statuses": sorted(s for _m, s in checked),
                           "p50_ms": ms[len(ms) // 2] if ms else None, "max_ms": ms[-1] if ms else None},
                "renders": renders, "weight_by_unit": weight}
    return join


def main(argv=None) -> int:
    a = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = a.add_subparsers(dest="verb", required=True)
    d = sub.add_parser("day")
    d.add_argument("--root", required=True)
    d.add_argument("--markets", type=int, default=60)
    r = sub.add_parser("render")
    r.add_argument("--root", required=True)
    r.add_argument("--site", required=True)
    r.add_argument("--every", type=float, default=60)
    r.add_argument("--times", type=int, default=3)
    o = a.parse_args(argv)
    if o.verb == "day":
        day(Path(o.root), o.markets)
    else:
        render(Path(o.root), Path(o.site), o.every, o.times)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
