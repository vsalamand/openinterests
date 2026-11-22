#!/usr/bin/env python3
"""THE SIMULATED LOAD OF THE BETA (beta Mainnet mandate §11.3 point 4, « Charge simulée »): the service under test
(`serve.py`: the real web desk, sign-in and relay) against the fake Hyperliquid that trades (`hlsim.py`), a hundred
simulated accounts (`clients.py`), the scenes the mandate names, and the measures it asks — all on loopback, no key of
anyone, no real order, nothing beyond this machine (the guard, `guard.py`, refuses any connection past loopback).

    python3 scripts/load/charge.py --out <dir> [--accounts 100] [--crypto real|table] [--disk-mb 0] [--quick]

Scenes, in order (each its rows in `<out>/result.json`, the thresholds judged there, fixed in THRESHOLDS before any run):
  onboard   every account signs in, sets its Profile, enables trading (its wallet approves its signer's key)
  open      a third of the accounts open a position with its stop and Target; a tenth rests a limit
  burst     twenty « Place order » released in the same second, while other accounts close and move their protections,
            two tabs of one account press together, every page reads its view — the hourly pass and twenty Builder
            Checks running beside it when `--sidecars`
  absence   the resting limits fill, then their stops trigger, nobody there; the pages come back afterwards
  paused    a position's stop removed outside the product: its account's next entry refused; an entry prepared, then
            the price past its stop before the signature: refused at the relay
  slow      Hyperliquid answers four seconds late: closes measured
  silent    Hyperliquid answers nothing: no gesture said done on a guess, no page drawn flat; then back, reconciled
  restart   the service killed while an entry's and a close's answers are in flight, started again on the same disk
  disk      (`--disk-mb`) the service's disk filled: gestures refused, nothing sent unwritten; then freed, reconciled
Then the audit: every nonce and cloid once, no second entry on a market, each account's state against the fake's.

On this Mac nothing bounds the service to the VPS's size: its CPU and memory are measured (`processes`, `cpu` per
scene) and compared. On the dev box (`docs/DEVBOX.md`, Linux, root) the VPS's processes run in one slice of one core:

    systemctl set-property --runtime oiload.slice AllowedCPUs=0 MemoryMax=<961 MB less what is not replayed> \
        MemorySwapMax=0
    python3 scripts/load/charge.py --out /root/charge --crypto real --sidecars --disk-mb 256 \
        --wrap "systemd-run --quiet --scope --slice=oiload.slice\""""
from __future__ import annotations

import argparse
import json
import os
import shlex
import shutil
import signal
import subprocess
import sys
import threading
import time
import urllib.request
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path[:0] = [str(HERE), str(REPO / "src")]
import clients  # noqa: E402

#: THE THRESHOLDS (mandate §11.3.4), FIXED BEFORE THE TRIAL — changed only by a commit before a run
THRESHOLDS = {
    "close_protect_p95_ms": 5000,          # no close nor protection refused or delayed beyond 5 s at the 95th centile
    "close_protect_refused": 0,
    "leaks": 0,                            # no answer carrying another account's value
    "second_entry": 0,                     # never two entries on a market
    "nonce_twice": 0, "cloid_twice": 0,    # order numbers never twice, a restart included
    "expired_or_unknown_agent": 0,         # never an action relayed outside its reservation
    "flat_on_unknown": 0,                  # « unknown » never shown as flat
    "state_vs_exchange": 0,                # no state lost: each account's record against what the exchange holds
    "service_rss_mb": 150,                 # the decisions service's MemoryMax (deploy/openinterests-approval.service)
    "vps_weight_per_min": 1200,            # Hyperliquid's per-IP budget, the VPS's one IP
}
MARKETS = {"AVAX": ("10.5", "2000000", "50000000"), "BTC": ("100000", "30000", "3e9")}
LONG = {"AVAX": {"stop": "10.2", "target": "11.5"}, "BTC": {"stop": "98500", "target": "104000"}}


def log(*a) -> None:
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def pct(xs, q) -> "float | None":
    xs = sorted(xs)
    if not xs:
        return None
    k = (len(xs) - 1) * q
    lo = int(k)
    return round(xs[lo] + (xs[min(lo + 1, len(xs) - 1)] - xs[lo]) * (k - lo), 1)


class Sampler(threading.Thread):
    """The service's resident memory and CPU, every half second, by `ps` (no /proc on macOS): peak, last, CPU seconds."""

    def __init__(self):
        super().__init__(daemon=True)
        self.pids, self.rows, self.stop = {}, defaultdict(list), threading.Event()

    def watch(self, name: str, pid: int) -> None:
        self.pids[name] = pid

    @staticmethod
    def _cpu(text: str) -> float:
        parts = [float(x) for x in text.replace("-", ":").split(":")]
        out = 0.0
        for p in parts:
            out = out * 60 + p
        return out

    memory_file = None
    memory = {"maxrss_mb": 0.0, "threads": 0}

    def run(self):
        while not self.stop.is_set():
            for name, pid in list(self.pids.items()):
                try:
                    got = subprocess.run(["ps", "-o", "rss=,time=", "-p", str(pid)], capture_output=True, text=True,
                                         timeout=5).stdout.split()
                except (OSError, subprocess.SubprocessError):
                    got = []
                if len(got) == 2:
                    self.rows[name].append((time.time(), pid, int(got[0]) / 1024, self._cpu(got[1])))
            try:
                m = json.loads(self.memory_file.read_text()) if self.memory_file else {}
                self.memory = {"maxrss_mb": max(self.memory["maxrss_mb"], m.get("maxrss_mb") or 0),
                               "threads": max(self.memory["threads"], m.get("threads") or 0)}
            except (OSError, ValueError):
                pass
            time.sleep(0.5)

    def cpu(self, names=None) -> float:
        """CPU seconds used so far by the processes named (all), each process's own — a restart's two counted."""
        last = {}
        for name, rows in self.rows.items():
            if names is None or name in names:
                for _t, pid, _rss, cpu in rows:
                    last[(name, pid)] = cpu
        return sum(last.values())

    def summary(self) -> dict:
        out = {}
        for name, rows in self.rows.items():
            if rows:
                out[name] = {"rss_peak_mb": round(max(r[2] for r in rows), 1), "rss_last_mb": round(rows[-1][2], 1),
                             "cpu_s": round(self.cpu([name]), 1), "samples": len(rows)}
        out["service_self"] = dict(self.memory)
        return out


class Run:
    def __init__(self, o):
        self.o, self.out = o, Path(o.out).resolve()
        self.py = sys.executable
        #: WHAT RUNS ON THE VPS — the service, the hourly pass, the editor, the render — under `--wrap` (on the dev box:
        #: one core, the VPS's memory, no swap); the fake and the browsers are not the VPS
        self.vps = shlex.split(o.wrap) + [sys.executable]
        self.fake_port, self.api = o.port, o.port + 1
        self.timings = clients.Timings()
        self.sampler = Sampler()
        self.scenes, self.notes, self.procs = {}, [], {}
        self.data = self.out / "data"
        self.browsers = []

    # -- processes --------------------------------------------------------------------------------------------------
    def market(self) -> Path:
        from openinterests.market import capture
        root = self.out / "market"
        root.mkdir(parents=True, exist_ok=True)
        capture.append(root, {"t_ms": int(time.time() * 1000) - 60_000,
                              "ctx": {c: [oi, px, px, "-0.00001", vlm] for c, (px, oi, vlm) in MARKETS.items()},
                              "prev_day": {c: px for c, (px, _oi, _v) in MARKETS.items()}})
        return root

    def start_fake(self) -> None:
        faults = {"partial_rate": 0.0}
        p = subprocess.Popen([self.py, str(HERE / "hlsim.py"), "--market", str(self.market()), "--port",
                              str(self.fake_port), "--registry", str(self.out / "fake.jsonl"), "--crypto", self.o.crypto,
                              "--faults", json.dumps(faults), "--ip-budget", str(10 ** 9)],
                             stdout=subprocess.PIPE, text=True)
        p.stdout.readline()
        self.procs["fake"] = p

    #: THE SERVICE'S READ BUDGET (`orders.budget`) LIFTED WHILE THE BENCH SETS UP — the accounts onboarded, the positions
    #: opened —, Hyperliquid's real minute from the moment the fake applies it (`real_budget`)
    read_minute = 10 ** 9

    def real_budget(self) -> float:
        """The service started again on its disk with its read budget at Hyperliquid's minute."""
        self.read_minute = 0
        self.procs["service"].terminate()
        self.procs["service"].wait()
        return self.start_service(keep=True)

    def start_service(self, keep=False) -> float:
        t0 = time.perf_counter()
        err = open(self.out / ("service.err" if not keep else f"service-{int(time.time())}.err"), "w")
        p = subprocess.Popen([*self.vps, str(HERE / "serve.py"), "--data", str(self.data), "--api", str(self.api),
                              "--fake", str(self.fake_port), "--crypto", self.o.crypto] + (["--keep"] if keep else [])
                             + (["--read-minute", str(self.read_minute)] if self.read_minute else []),
                             stdout=subprocess.PIPE, stderr=err, text=True)
        line = p.stdout.readline()
        if not line.startswith("ready"):
            raise SystemExit(f"service not started: {(self.out / 'service.err').read_text()[-2000:]}")
        self.procs["service"] = p
        self.sampler.watch("service", p.pid)
        self.sampler.memory_file = self.data / "memory.json"
        return round(time.perf_counter() - t0, 2)

    def faults(self, **k) -> dict:
        return self._sim("/sim/faults", k)

    def _sim(self, path, body=None):
        req = urllib.request.Request(f"http://127.0.0.1:{self.fake_port}{path}",
                                     data=None if body is None else json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=10) as r:
            return json.load(r)

    def tick(self, **px) -> int:
        return self._sim("/sim/tick", px)["acted"]

    def truth(self, b) -> dict:
        return self._sim(f"/sim/truth/{b.address}")

    def state(self, b) -> dict:
        root = Path(json.loads((self.data / "service.json").read_text())["root"])
        p = root / "testnet" / "accounts" / b.address / "trading.json"
        try:
            return json.loads(p.read_text())
        except (OSError, ValueError):
            return {}

    def browser(self, i) -> clients.Browser:
        return clients.Browser(i, api=self.api, origin=f"http://localhost:{self.api}", signer="http://localhost:8785",
                               fake=self.fake_port, crypto=self.o.crypto, timings=self.timings)

    def stop_all(self) -> None:
        self.sampler.stop.set()
        for p in self.procs.values():
            if p.poll() is None:
                p.terminate()
        for p in self.procs.values():
            try:
                p.wait(timeout=10)
            except subprocess.TimeoutExpired:
                p.kill()

    # -- the scenes -------------------------------------------------------------------------------------------------
    def scene(self, name: str, fn) -> None:
        log(f"scene {name}")
        n0, t0, c0, s0 = len(self.timings.gestures), time.time(), self.sampler.cpu(), self.sampler.cpu(["service"])
        try:
            extra = fn() or {}
        except Exception as exc:                                    # noqa: BLE001 — said in the result, never hidden
            extra = {"error": f"{type(exc).__name__}: {exc}"}
            log(f"  {name}: {extra['error']}")
        rows = self.timings.gestures[n0:]
        wall = max(time.time() - t0, 1e-3)
        #: THE CPU THE SCENE ASKED, AGAINST ITS WALL TIME: above 1.0 the VPS's one core could not have kept up
        cpu, svc = self.sampler.cpu() - c0, self.sampler.cpu(["service"]) - s0
        self.scenes[name] = dict(extra, seconds=round(wall, 1), gestures=summary(rows),
                                 cpu={"all_s": round(cpu, 1), "service_s": round(svc, 1),
                                      "all_per_wall": round(cpu / wall, 2), "service_per_wall": round(svc / wall, 2)})
        log(f"  {name}: {json.dumps(self.scenes[name]['gestures'])[:600]}")

    def parallel(self, jobs, workers=None) -> list:
        with ThreadPoolExecutor(max_workers=workers or max(len(jobs), 1)) as ex:
            return list(ex.map(lambda f: f(), jobs))

    def onboard(self, browsers=None):
        def one(b):
            ok = b.sign_in() and b.profile() and b.enable()
            return ok
        t0 = time.perf_counter()
        oks = self.parallel([lambda b=b: one(b) for b in browsers or self.browsers], workers=20)
        return {"accounts": len(oks), "enabled": sum(oks), "approve_p50_ms": pct(
            [x[1] for r in ("/api/orders/agent/approve",) for x in self.timings.routes[r]], .5),
                "wall_s": round(time.perf_counter() - t0, 1)}

    def settle(self) -> None:
        """Under Hyperliquid's own cap, the VPS's minute emptied before a scene: each scene starts with its budget."""
        if self.o.ip_budget <= 1200:
            time.sleep(61)

    def rss(self) -> "float | None":
        time.sleep(1)
        rows = self.sampler.rows.get("service") or []
        return round(rows[-1][2], 1) if rows else None

    def weights(self):
        """WHAT ONE ACCOUNT'S GESTURES COST THE VPS'S BUDGET, alone on the service: the weight the fake answered to the
        VPS's IP for each, and to the page's own IP — the price of a gesture in Hyperliquid's minute."""
        b = self.browsers[-1]
        out = {}

        def measured(name, fn):
            time.sleep(0.5)
            before = self.audit()["weight"]["totals"]
            t0 = time.perf_counter()
            got = fn()
            time.sleep(0.5)
            after = self.audit()["weight"]["totals"]
            out[name] = {k: after.get(k, 0) - before.get(k, 0) for k in ("vps", "browsers")}
            out[name]["ms"] = round((time.perf_counter() - t0) * 1000)
            return got
        q = measured("ticket", lambda: b.ticket("AVAX", {"kind": "market", **LONG["AVAX"]}))
        measured("enter", lambda: b.run("AVAX", "enter", quote=q, label="weights"))
        measured("view", lambda: b.view("AVAX"))
        measured("move_stop", lambda: b.run("AVAX", "move_stop", price="10.3", label="weights"))
        measured("close", lambda: b.run("AVAX", "close", label="weights"))
        return {"by_gesture": out}

    def enter(self, b, coin, *, kind="market", label="", deadline_s=None, **over):
        q = None
        for _ in range(3):                                # a ticket unread (a read refused) is shown again, as a press
            q = b.ticket(coin, {"kind": kind, **LONG[coin], **over})
            if q:
                break
            time.sleep(1)
        if not q:
            self.timings.gesture({"account": b.i, "coin": coin, "gesture": "enter", "label": label,
                                  "outcome": "refused", "say": "no quote", "ms": 0, "steps": 0})
            return None
        return b.run(coin, "enter", quote=q, label=label, deadline_s=deadline_s)

    def open_positions(self):
        n = len(self.browsers)
        self.holders = self.browsers[: n // 3]
        self.resting = self.browsers[n // 3: n // 3 + max(n // 10, 2)]
        self.parallel([lambda b=b: self.enter(b, "AVAX" if b.i % 2 == 0 else "BTC", label="open")
                       for b in self.holders], workers=10)
        self.parallel([lambda b=b: self.enter(b, "AVAX", kind="limit", entry="10.3", stop="10.0", label="rest")
                       for b in self.resting], workers=10)
        held = sum(1 for b in self.holders if self.truth(b)["positions"])
        return {"holders": len(self.holders), "holding": held, "resting": len(self.resting)}

    def burst(self):
        n = len(self.browsers)
        free = [b for b in self.browsers[n // 3 + max(n // 10, 2):]]
        entrants, tabs = free[:20], free[20:25]
        closers, protectors = self.holders[: len(self.holders) // 2], self.holders[len(self.holders) // 2:]
        quotes = {}

        def ready(b):
            quotes[b.i] = b.ticket("AVAX", dict({"kind": "market"}, **LONG["AVAX"]))
        self.parallel([lambda b=b: ready(b) for b in entrants + tabs], workers=10)
        viewing = threading.Event()
        viewers = [b for b in self.browsers if b not in entrants + tabs + closers + protectors]

        def views(b):
            #: A PAGE OPEN ON ITS ASSET: its view and its prices kept warm (`ui.py`: `/api/warm` every 4 s), the server's
            #: reads outside any gesture (Vincent's objection to #1445, O1: they must never eat the exits' reserve)
            while not viewing.is_set():
                b.view("AVAX")
                b.call("GET", "/api/warm?coin=AVAX", route="/api/warm")
                time.sleep(3)
        threads = [threading.Thread(target=views, args=(b,), daemon=True) for b in viewers]
        for t in threads:
            t.start()
        gate = threading.Barrier(len(entrants) + 2 * len(tabs) + len(closers) + len(protectors))
        sidecars = self.sidecars() if self.o.sidecars else None

        def at_once(fn):
            def go():
                gate.wait()
                return fn()
            return go
        jobs = [at_once(lambda b=b: b.run("AVAX", "enter", quote=quotes[b.i], label="burst")) for b in entrants]
        jobs += [at_once(lambda b=b: b.run("AVAX", "enter", quote=quotes[b.i], label="two-tabs")) for b in tabs]
        jobs += [at_once(lambda b=b: b.run("AVAX", "enter", quote=quotes[b.i], label="two-tabs")) for b in tabs]
        coin = lambda b: "AVAX" if b.i % 2 == 0 else "BTC"                              # noqa: E731
        jobs += [at_once(lambda b=b: b.run(coin(b), "close", label="burst")) for b in closers]
        price = {"AVAX": "10.3", "BTC": "99000"}
        jobs += [at_once(lambda b=b: b.run(coin(b), "move_stop", price=price[coin(b)], label="burst"))
                 for b in protectors]
        before = self.audit()["counts"]
        self.parallel(jobs)
        viewing.set()
        after = self.audit()["counts"]
        out = {"entrants": len(entrants), "closers": len(closers), "protectors": len(protectors), "tabs": len(tabs),
               "viewers": len(viewers)}
        if sidecars:
            out["sidecars"] = sidecars()
        #: TWO TABS OF ONE ACCOUNT: one entry at most on its market
        out["two_tabs_positions"] = {b.i: self.truth(b)["positions"] for b in tabs}
        out["exits"] = self.exits(closers, coin)
        out["429"] = {k: after.get(k, 0) - before.get(k, 0) for k in ("429:vps", "429:browser")}
        return out

    #: A REFUSAL OF WHAT IS HELD, never of our budget: nothing to close, a change elsewhere confirmed again (O2)
    STATE_REFUSALS = ("Nothing to close", "No position", "No stop resting", "Position changed - confirm again",
                      "Stop changed - confirm again")

    def exits(self, closers, coin) -> dict:
        """THE BURST'S EXITS, THREE COUNTS (the coordinator's, 2026-11-20): never refused by our code (no « Busy », no
        refusal but one of what is held); finally executed (a close: flat on the exchange; a stop: « Stop updated », read
        back); executed within 5 s."""
        rows = [r for r in self.timings.gestures if r.get("label") == "burst" and r["gesture"] in ("close", "move_stop")]
        flat = {b.i: coin(b) not in self.truth(b)["positions"] for b in closers}
        out = {}
        for g in ("close", "move_stop"):
            mine = [r for r in rows if r["gesture"] == g]
            ours = [r for r in mine if r["outcome"] == "refused" and r.get("say") not in self.STATE_REFUSALS]
            done = [r for r in mine if (flat.get(r["account"]) if g == "close" else r.get("say") == "Stop updated")]
            out[g] = {"n": len(mine), "never_refused_by_us": len(mine) - len(ours), "executed": len(done),
                      "executed_within_5s": sum(1 for r in done if r["ms"] <= 5000),
                      "failed": sum(1 for r in mine if r["outcome"] == "failed"),
                      "outcomes": dict(sorted(Counter(f"{r['outcome']}:{r.get('say')}" for r in mine).items()))}
        return out

    def absence(self):
        before = self.audit()["counts"]
        acted = self.tick(AVAX="10.29")                      # the resting limits fill, nobody there
        time.sleep(2)
        acted += self.tick(AVAX="9.95")                     # then their stops trigger
        time.sleep(1)
        after = self.audit()["counts"]
        flat = sum(1 for b in self.resting if not self.truth(b)["positions"])
        sent = {k: after.get(k, 0) - before.get(k, 0) for k in after if k.startswith("exchange:")}
        self.tick(AVAX="10.5")
        #: THE PAGES COME BACK: each view drawn on what Hyperliquid holds — flat — and what the product recorded
        views = [b.view("AVAX") for b in self.resting]
        drawn = sum(1 for s, _v in views if s == 200)
        #: AND ONE GESTURE ON ITS MARKET (lot L4, B-2): « Cancel » of the limit it rested, the relay reading it fresh
        cancels = Counter(f"{r['outcome']}:{r.get('say')}" for r in
                          (b.run("AVAX", "cancel", label="absence") for b in self.resting))
        return {"acted": acted, "flat_after_stop": flat, "of": len(self.resting), "exchange_sent_meanwhile": sent,
                "views_drawn": drawn, "cancel_after": dict(sorted(cancels.items())),
                "opened_kept_after": sum(1 for b in self.resting if (self.state(b).get("opened") or {}).get("AVAX")),
                "journaled": sum(len(self.state(b).get("journaled") or []) for b in self.resting)}

    def paused(self):
        b = next(x for x in self.browsers if len(self.truth(x)["positions"]) == 1)
        held = next(iter(self.truth(b)["positions"]))
        other = "BTC" if held == "AVAX" else "AVAX"
        removed = self._sim("/sim/strip", {"user": b.address, "coin": held})["removed"]
        got = self.enter(b, other, label="paused")
        out = {"stops_removed": removed, "paused_entry": got and {k: got[k] for k in ("outcome", "say")},
               "paused_entry_position": self.truth(b)["positions"].get(other)}
        #: SET STOP — the account's own protection back
        out["set_stop"] = {k: v for k, v in b.run(held, "stop", price=LONG[held]["stop"], label="paused").items()
                           if k in ("outcome", "say")}
        #: AN ENTRY PREPARED, THEN THE PRICE PAST ITS STOP BEFORE IT IS SIGNED: refused at the relay
        c = next(x for x in self.browsers if not self.truth(x)["positions"] and not (self.state(x).get("sequence")))
        q = c.ticket("AVAX", dict({"kind": "market"}, **LONG["AVAX"]))
        moved = []

        def on_prepared(_b, x):
            if x.get("step") == "entry" and not moved:
                moved.append(self.tick(AVAX="10.1"))
        got = c.run("AVAX", "enter", quote=q, label="past-stop", on_prepared=on_prepared)
        self.tick(AVAX="10.5")
        out["past_stop"] = {"outcome": got["outcome"], "say": got["say"], "position": self.truth(c)["positions"],
                            "price_moved": bool(moved)}
        return out

    def holding(self, n: int) -> list:
        """`n` accounts holding a position, opened now where too few hold one (the scenes before closed theirs)."""
        held = [b for b in self.browsers if self.truth(b)["positions"] and not self.state(b).get("sequence")]
        free = [b for b in self.browsers if not self.truth(b)["positions"] and not self.state(b).get("sequence")]
        missing = free[: max(n - len(held), 0)]
        self.parallel([lambda b=b: self.enter(b, "AVAX", label="reopen") for b in missing], workers=5)
        return [b for b in self.browsers if self.truth(b)["positions"]][:n]

    def slow(self):
        people = self.holding(10)
        self.faults(mode="slow", slow_s=4.0)
        try:
            got = self.parallel([lambda b=b: b.run(next(iter(self.truth(b)["positions"])), "close", label="slow")
                                 for b in people])
        finally:
            self.faults(mode="normal")
        return {"closes": len(people), "left_holding": [b.i for b in people if self.truth(b)["positions"]],
                "result": summary(got)}

    def silent(self):
        people = self.holding(10)
        coins = {b.i: next(iter(self.truth(b)["positions"])) for b in people}
        self.faults(mode="silent", silent_s=12.0)
        flat_claims, drawn = [], 0
        try:
            got = self.parallel([lambda b=b: b.run(coins[b.i], "close", label="silent", deadline_s=40)
                                 for b in people])
            for b, g in zip(people, got):
                if g["outcome"] == "done" and g["say"] in ("Closed", "Nothing to close") and self.truth(b)["positions"]:
                    flat_claims.append(b.i)
            for b in people[:3]:
                s, v = b.view(coins[b.i])
                drawn += s == 200
        finally:
            self.faults(mode="normal")
        held_after_silence = [b.i for b in people if self.truth(b)["positions"]]
        #: BACK: each close asked again — reconciled on what Hyperliquid holds
        again = self.parallel([lambda b=b: b.run(coins[b.i], "close", label="after-silent") for b in people])
        return {"closes": len(people), "while_silent": summary(got), "flat_claims": flat_claims,
                "views_drawn_while_silent": drawn, "held_after_silence": held_after_silence,
                "left_holding": [b.i for b in people if self.truth(b)["positions"]], "after": summary(again)}

    def restart(self):
        holder = self.holding(1)[0]
        free = next(b for b in self.browsers if not self.truth(b)["positions"] and not self.state(b).get("sequence")
                    and b is not holder)
        q = None
        for _ in range(3):
            q = free.ticket("AVAX", {"kind": "market", **LONG["AVAX"]})
            if q:
                break
        self.faults(hold_orders=0)
        results, kills = {}, []
        reg = self.out / "fake.jsonl"
        start = [reg.stat().st_size]

        def watch_and_kill():
            deadline = time.time() + 90
            while time.time() < deadline:
                with reg.open() as f:
                    f.seek(start[0])
                    rows = [json.loads(x) for x in f if x.strip()]
                if any(r.get("status") == "uncertain" and r.get("type") == "exchange:order" for r in rows):
                    self.procs["service"].send_signal(signal.SIGKILL)
                    self.procs["service"].wait()
                    kills.append(time.time())
                    try:
                        kills.append(self.start_service(keep=True))
                    except (SystemExit, OSError) as exc:      # said in the result: the service did not come back
                        kills.append(f"not restarted: {exc}"[:300])
                    return
                time.sleep(0.05)
        killer = threading.Thread(target=watch_and_kill)
        armed = []

        def arm(_b, x):
            if x.get("step") == "entry" and not armed:
                armed.append(self.faults(hold_orders=1, hold_s=8.0))
        killer.start()
        results["entry"] = free.run("AVAX", "enter", quote=q, label="restart", on_prepared=arm)
        killer.join()
        out = {"entry": {k: results["entry"][k] for k in ("outcome", "say", "ms", "steps")}, "killed": bool(kills),
               "restart_s": kills[1] if len(kills) > 1 else None, "entry_position": self.truth(free)["positions"],
               "entry_record": sorted((self.state(free).get("opened") or {}))}
        #: A CLOSE'S ANSWER IN FLIGHT, THE SERVICE KILLED AGAIN
        coin = next(iter(self.truth(holder)["positions"]))
        start[0] = reg.stat().st_size
        kills.clear()
        self.faults(hold_orders=1, hold_s=8.0)
        killer = threading.Thread(target=watch_and_kill)
        killer.start()
        got = holder.run(coin, "close", label="restart")
        killer.join()
        self.faults(hold_orders=0)
        out["close"] = {k: got[k] for k in ("outcome", "say", "ms", "steps")}
        out["close_killed"] = bool(kills)
        out["close_restart_s"] = kills[1] if len(kills) > 1 else None
        out["close_left"] = self.truth(holder)["positions"]
        return out

    def disk(self):
        holders = self.holding(5)
        mount = self.data
        filler = mount / "filler.bin"
        fd = os.open(filler, os.O_WRONLY | os.O_CREAT | os.O_TRUNC)
        try:
            for size in (1 << 20, 1 << 16, 1 << 12, 1 << 8, 1):   # unbuffered: every last byte the disk takes
                block = b"\0" * size
                try:
                    while True:
                        os.write(fd, block)
                except OSError:
                    pass
        finally:
            os.close(fd)
        free_bytes = shutil.disk_usage(mount).free
        before = self.audit()["counts"]
        newcomers = [b for b in self.browsers if not self.truth(b)["positions"]
                     and not self.state(b).get("sequence")][:5]
        got = self.parallel([lambda b=b: b.run(next(iter(self.truth(b)["positions"])), "close", label="disk-full",
                                               deadline_s=30) for b in holders] +
                            [lambda b=b: self.enter(b, "BTC", label="disk-full", deadline_s=30) for b in newcomers])
        during = self.audit()["counts"]
        held_while_full = {b.i: self.truth(b)["positions"] for b in holders + newcomers}
        filler.unlink()
        again = self.parallel([lambda b=b: b.run(next(iter(self.truth(b)["positions"]), "AVAX"), "close",
                                                 label="after-disk") for b in holders + newcomers])
        return {"free_bytes_when_full": free_bytes, "while_full": summary([g for g in got if g]),
                "exchange_sent_while_full": {k: during.get(k, 0) - before.get(k, 0) for k in during
                                             if k.startswith("exchange:")},
                "held_while_full": held_while_full, "after": summary(again),
                "left_holding": [b.i for b in holders + newcomers if self.truth(b)["positions"]]}

    def sidecars(self):
        """THE HOURLY PASS AND TWENTY BUILDER CHECKS, beside the burst (`sidecars.py`): started now, joined by the call
        this returns."""
        import sidecars
        return sidecars.start(self)

    # -- the audit --------------------------------------------------------------------------------------------------
    def audit(self) -> dict:
        return self._sim("/sim/audit")

    def reconcile(self) -> dict:
        """EACH ACCOUNT'S RECORD AGAINST THE EXCHANGE: no sequence left under way; a position the exchange holds with a
        record of what opened it, or said why not; a record without a position named."""
        out = {"sequence_left": [], "held_without_record": [], "record_without_position": [], "limit_record_left": []}
        for b in self.browsers:
            st, tr = self.state(b), self.truth(b)
            if st.get("sequence"):
                out["sequence_left"].append({"account": b.i, "step": st["sequence"].get("step"),
                                             "sent": st["sequence"].get("sent")})
            opened = st.get("opened") or {}
            for coin in tr["positions"]:
                if coin not in opened:
                    out["held_without_record"].append({"account": b.i, "coin": coin})
            for coin in opened:
                if coin not in tr["positions"] and not opened[coin].get("gtc"):
                    out["record_without_position"].append({"account": b.i, "coin": coin})
                #: A LIMIT'S RECORD, ITS POSITION FLAT AND ITS ENTRY NO LONGER RESTING (lot L4, B-2) — counted apart:
                #: `record_without_position` stays the measure of B-1, comparable run to run
                elif coin not in tr["positions"] and opened[coin]["cloids"]["entry"] not in tr["orders"]:
                    out["limit_record_left"].append({"account": b.i, "coin": coin})
        return out


def summary(rows) -> dict:
    """Gestures by kind: count, outcomes, p50/p95 of their time."""
    by = defaultdict(list)
    for r in rows:
        by[r["gesture"]].append(r)
    out = {}
    for g, rs in sorted(by.items()):
        ms = [r["ms"] for r in rs]
        outcomes = defaultdict(int)
        for r in rs:
            outcomes[f"{r['outcome']}:{r.get('say') or ''}"] += 1
        out[g] = {"n": len(rs), "p50_ms": pct(ms, .5), "p95_ms": pct(ms, .95), "max_ms": max(ms) if ms else None,
                  "outcomes": dict(outcomes)}
    return out


def journal(path: Path) -> dict:
    """WHAT THE SERVICE'S OWN TIMING LINES SAY (`Clock`): the wait for the desk's one press lock (`_verrou`) in each
    asset view, the desk's entry checks at the relay, and the exceptions it logged."""
    import re
    try:
        text = path.read_text(errors="replace")
    except OSError:
        return {}
    lock = [int(x) for x in re.findall(r"asset view timing .*?\| lock@\d+\+(\d+)", text)]
    still = [int(x) for x in re.findall(r"desk\.entry_still@\d+\+(\d+)", text)]
    press = [int(x) for x in re.findall(r"desk\.entry_press@\d+\+(\d+)", text)]
    return {"view_lock_wait_ms": {"n": len(lock), "p50": pct(lock, .5), "p95": pct(lock, .95), "max": max(lock or [0])},
            "entry_still_ms": {"n": len(still), "p50": pct(still, .5), "p95": pct(still, .95), "max": max(still or [0])},
            "entry_press_ms": {"n": len(press), "p50": pct(press, .5), "p95": pct(press, .95), "max": max(press or [0])},
            "tracebacks": text.count("Traceback"), "unavailable": text.count(": unavailable (")}


def routes(timings: clients.Timings) -> dict:
    out = {}
    for route, rows in sorted(timings.routes.items()):
        ms = [r[1] for r in rows]
        bad = defaultdict(int)
        for r in rows:
            if r[2] != 200:
                bad[str(r[2])] += 1
        out[route] = {"n": len(rows), "p50_ms": pct(ms, .5), "p95_ms": pct(ms, .95), "max_ms": round(max(ms)),
                      "not_200": dict(bad)}
    return out


def verdict(result: dict) -> dict:
    """Each threshold against what was observed: `ok`, the value, or `not observed`."""
    g = [r for r in result["gesture_rows"] if r["gesture"] in ("close", "move_stop", "move_target", "stop")
         and r.get("label") in ("burst", "open", "paused")]
    #: REFUSED OR NOT DONE — never « Nothing to close » nor « No position »: an account the scene thought holding whose
    #: entry was not placed has nothing to close or protect
    nothing = ("Nothing to close", "No position", "Nothing to protect")
    refused = [r for r in g if r.get("say") not in nothing and (
        r["outcome"] != "done" or "not " in (r.get("say") or "").lower() or (r.get("say") or "").startswith("Unav"))]
    a = result["fake"]["audit_counts"]
    rec = result["reconcile"]
    #: THE SERVICE'S OWN PEAK (`ru_maxrss`, `serve.py`) beside `ps`'s samples: a peak between two samples, or under
    #: macOS's compressor, counts (Codex's review of 165c3e00)
    procs = result["processes"]
    peaks = [p for p in ((procs.get("service") or {}).get("rss_peak_mb"),
                         (procs.get("service_self") or {}).get("maxrss_mb")) if p]
    rss = max(peaks) if peaks else None
    #: A SCENE NOT RUN, OR FAILED, OBSERVES NOTHING — never a zero (Codex's review of 165c3e00)
    silent = result["scenes"].get("silent") or {}
    flat = len(silent["flat_claims"]) if "flat_claims" in silent and "error" not in silent else None
    seen = {
        "close_protect_p95_ms": pct([r["ms"] for r in g], .95),
        "close_protect_refused": len(refused),
        "leaks": len(result["leaks"]),
        "second_entry": a.get("second_entry", 0),
        "nonce_twice": a.get("nonce_twice", 0), "cloid_twice": a.get("cloid_twice", 0),
        "expired_or_unknown_agent": a.get("expired", 0) + a.get("unknown_agent", 0),
        "flat_on_unknown": flat,
        "state_vs_exchange": sum(len(v) for v in rec.values()),
        "service_rss_mb": rss,
        "vps_weight_per_min": result["fake"]["weight"]["vps_max"],
    }
    out = {}
    for k, limit in THRESHOLDS.items():
        v = seen.get(k)
        out[k] = {"limit": limit, "seen": v, "ok": None if v is None else v <= limit}
    return out


def main(argv=None) -> int:
    a = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    a.add_argument("--out", required=True)
    a.add_argument("--accounts", type=int, default=100)
    a.add_argument("--crypto", default="real", choices=("real", "table"))
    a.add_argument("--port", type=int, default=8890)
    a.add_argument("--disk-mb", type=int, default=0, help="the service's data on a disk image of this size, filled")
    a.add_argument("--sidecars", action="store_true", help="the hourly pass and twenty Builder Checks beside the burst")
    a.add_argument("--quick", action="store_true", help="the fast scenes only (onboard, open, burst, restart)")
    a.add_argument("--wrap", default="", help="a command before the VPS's processes, e.g. on the dev box "
                                              "'systemd-run --quiet --scope --slice=oiload.slice'")
    a.add_argument("--faults", default='{"partial_rate": 0.2, "error_rate": 0.01, "uncertain_rate": 0.03}')
    a.add_argument("--cap-after", default="onboard", choices=("onboard", "open"),
                   help="the per-IP minute applied after the onboarding (default) or after the positions are opened")
    a.add_argument("--ip-budget", type=int, default=1200, help="the fake's per-IP minute: Hyperliquid's 1 200; "
                                                                 "lifted, what the rest of the service does past it")
    o = a.parse_args(argv)
    for p in ("/etc/openinterests", "/var/lib/openinterests"):
        if Path(p).exists():
            raise SystemExit(f"charge: refused — this machine holds {p}: production, never a bench")
    r = Run(o)
    if r.out.exists():
        shutil.rmtree(r.out)
    r.out.mkdir(parents=True)
    mounted = None
    if o.disk_mb:
        #: THE SERVICE'S DATA ON A DISK OF ITS OWN, FILLED IN ITS SCENE: a disk image on macOS (no root), a loop file
        #: system on Linux (the dev box, root)
        r.data.mkdir()
        if sys.platform == "darwin":
            img = r.out / "disk.dmg"
            subprocess.run(["hdiutil", "create", "-size", f"{o.disk_mb}m", "-fs", "HFS+", "-volname", "oiload",
                            str(img)], check=True, capture_output=True)
            subprocess.run(["hdiutil", "attach", str(img), "-mountpoint", str(r.data), "-nobrowse"], check=True,
                           capture_output=True)
        else:
            img = r.out / "disk.img"
            subprocess.run(["truncate", "-s", f"{o.disk_mb}M", str(img)], check=True)
            subprocess.run(["mkfs.ext4", "-q", str(img)], check=True)
            subprocess.run(["mount", "-o", "loop", str(img), str(r.data)], check=True)
        mounted = r.data
    t0 = time.time()
    try:
        r.sampler.start()
        r.start_fake()
        r.scenes["service_start_s"] = r.start_service()
        r.browsers = [r.browser(i) for i in range(o.accounts)]
        r.scenes["rss_idle_mb"] = r.rss()
        r.scene("solo", lambda: r.onboard(r.browsers[-1:]))
        r.scene("weights", r.weights)
        r.settle()
        r.scene("onboard", lambda: r.onboard(r.browsers[:-1]))
        r.scenes["rss_after_onboard_mb"] = r.rss()
        #: HYPERLIQUID'S PER-IP MINUTE FROM HERE ON: the accounts' onboarding is spread over days in the beta, never one
        #: minute — it is measured (`weights`, `onboard`), not capped
        #: `--cap-after open`: the positions opened first, then the cap — the burst's closes and protections meet it
        if o.cap_after == "onboard":
            if o.ip_budget <= 1200:
                r.scenes["real_budget_restart_s"] = r.real_budget()
            r._sim("/sim/budget", {"ip_budget": o.ip_budget})
        r.faults(**json.loads(o.faults))
        r.settle()
        r.scene("open", r.open_positions)
        if o.cap_after == "open":
            if o.ip_budget <= 1200:
                r.scenes["real_budget_restart_s"] = r.real_budget()
            r._sim("/sim/budget", {"ip_budget": o.ip_budget})
        r.settle()
        r.scene("burst", r.burst)
        if not o.quick:
            r.scene("absence", r.absence)
            r.scene("paused", r.paused)
            r.scene("slow", r.slow)
            r.scene("silent", r.silent)
        r.faults(partial_rate=0.0, error_rate=0.0, uncertain_rate=0.0)
        r.settle()
        r.scene("restart", r.restart)
        if o.disk_mb:
            r.scene("disk", r.disk)
        time.sleep(30 if not o.quick else 2)              # the last expiries pass: every answer unread decided
        for b in r.browsers:                              # each account's page opened once more: what it reads now
            st = r.state(b)
            if st.get("sequence"):
                b.run(st["sequence"]["coin"], "close", label="final")
        #: EACH ACCOUNT'S PORTFOLIO OPENED ONCE BEFORE THE AUDIT (lot L4, Fable's plan of 2026-11-20, B-1): its journal
        #: reconciled at the visit as the page does — the trades closed while away, their records retired; the journal's
        #: hourly pass does not run in this bench
        for b in r.browsers:
            b.call("GET", "/api/page/account?which=portfolio", route="portfolio")
        result = {"thresholds": THRESHOLDS, "args": vars(o), "seconds": round(time.time() - t0),
                  "scenes": r.scenes, "routes": routes(r.timings), "gesture_rows": r.timings.gestures,
                  "leaks": r.timings.leaks, "fake": r.audit(), "processes": r.sampler.summary(),
                  "reconcile": r.reconcile(), "machine": machine(), "journal": journal(r.data / "service.log")}
        result["verdict"] = verdict(result)
        (r.out / "result.json").write_text(json.dumps(result, indent=1, default=str))
        log("verdict", json.dumps(result["verdict"]))
    finally:
        r.stop_all()
        if mounted:
            #: THE SERVICE'S OWN LOGS, KEPT BEFORE THEIR DISK GOES (2026-11-22, dev box: `service.log` stayed on the
            #: image and went with the machine — four « Not placed » entries could not be read back)
            for kept in sorted(Path(mounted).glob("*.log")):
                try:
                    shutil.copy2(kept, r.out / f"kept-{kept.name}")
                except OSError as exc:
                    log("kept", f"{kept.name}: {exc}")
            subprocess.run(["hdiutil", "detach", str(mounted), "-force"] if sys.platform == "darwin" else
                           ["umount", "-l", str(mounted)], capture_output=True)
    return 0


def machine() -> dict:
    def sysctl(k):
        try:
            return subprocess.run(["sysctl", "-n", k], capture_output=True, text=True).stdout.strip()
        except OSError:
            return None
    return {"platform": sys.platform, "python": sys.version.split()[0], "cpu": sysctl("machdep.cpu.brand_string"),
            "cores": os.cpu_count(), "mem_bytes": sysctl("hw.memsize")}


if __name__ == "__main__":
    raise SystemExit(main())
