#!/usr/bin/env python3
"""THE SIMULATED LOAD, LOT L1 (plan A8 rev. 2): the services of `deploy/` replayed on the ephemeral dev machine
(`docs/DEVBOX.md`, « Charge simulée »), on a copy of the code and of the VPS's market data, before the fake Hyperliquid.

On the box, as root:   bench.py prepare --snapshot S.tar --envs a,b --accounts 0 --slice-bytes B
                       bench.py run --minutes M --out result.json        then   bench.py clean
From the Mac, read only on the VPS:   bench.py vps-footprint root@<vps>   ·   bench.py vps-cpu root@<vps> [--hours 48]
Then:   bench.py factor <vps-cpu.json> <result.json>
"""
from __future__ import annotations

import argparse
import io
import json
import os
import re
import shutil
import statistics
import subprocess
import sys
import tarfile
import time
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import fake  # noqa: E402
import snapshot as snap  # noqa: E402
import units as un  # noqa: E402

BENCH, CG, RUN = "/srv/oi-bench", Path("/sys/fs/cgroup/oibench.slice"), Path("/run/systemd/system")
#: WHERE SYSTEMD KEEPS A `Persistent=true` TIMER'S LAST PASS: it outlives the units written under /run
STAMPS = Path("/var/lib/systemd/timers")
PERMANENT = ("approval", "strategy-editor", "dashboard")
#: THE THRESHOLDS (plan §5), committed before the first run; changed only by a commit before a trial
THRESHOLDS = {"cpu": "an hour's units x the pessimistic factor <= 50 % of 3 600 s; a render within its minute",
              "unit_memory": 0.8, "slice_memory": 0.8, "reads_per_minute": 1200, "reads_kept_for_gestures": 5 * 22,
              "isolation": "zero connection beyond loopback, zero unknown request, zero production path"}


def sh(*cmd, **kw):
    return subprocess.run(cmd, check=True, text=True, capture_output=True, **kw).stdout


def refuse_machine(root="/") -> None:
    for p in ("etc/openinterests", "var/lib/openinterests"):
        if (Path(root) / p).exists():
            raise SystemExit(f"bench: refused — this machine holds /{p}: production, never a bench")


def address(i: int) -> str:
    """A simulated account's address, from a counter: never a real one."""
    return "0x" + f"{i:040x}"


def prepare(o) -> None:
    refuse_machine()
    repo, bench, envs = Path(__file__).resolve().parents[2], Path(BENCH), o.envs.split(",")
    #: THE SNAPSHOT CHECKED WHOLE — names, kinds, contents — BEFORE ANYTHING IS CREATED, and these same bytes extracted
    archive = Path(o.snapshot).read_bytes()
    manifest = snap.manifest(archive)
    #: ONE PREPARATION AT A TIME: a former one's processes, cgroups and namespace would mix into this one's measures
    if bench.exists() or list(RUN.glob("oibench*")) or un.NETNS in sh("ip", "netns", "list"):
        raise SystemExit("bench: a preparation exists — `bench.py clean` first")
    (bench / "registry").mkdir(parents=True)
    files = un.units(repo / "deploy", envs=envs, bench=BENCH, slice_bytes=o.slice_bytes, offset_b=o.offset_b)
    files["oibench-fake.service"] = (
        f"[Service]\nNetworkNamespacePath=/run/netns/{un.NETNS}\nAllowedCPUs=1-7\nEnvironment=PYTHONPATH={repo}/src\n"
        f"ExecStart={bench}/venv/bin/python {HERE}/fake.py --fixtures {bench}/fixtures "
        f"--registry {bench}/registry/requests.jsonl --latency {o.latency}\n")
    (bench / "prepared.json").write_text(json.dumps({"units": sorted(files), "partial": True}))
    try:
        _build(o, repo, bench, envs, files, archive, manifest)
    except BaseException:                                #: A FAILED PREPARATION LEAVES NOTHING RUNNING NOR WRITTEN
        clean(o)
        raise


def _build(o, repo, bench, envs, files, archive, manifest) -> None:
    fixtures = bench / "fixtures"
    with tarfile.open(fileobj=io.BytesIO(archive)) as t:
        t.extractall(fixtures, filter="data")
    sh("uv", "venv", "-q", "--python", "3.12", f"{bench}/venv")
    sh("uv", "pip", "install", "-q", "--python", f"{bench}/venv/bin/python", "-r", str(repo / "deploy/requirements.txt"))
    (bench / "guard").mkdir()
    shutil.copy(HERE / "guard.py", bench / "guard" / "sitecustomize.py")
    for env in envs:
        home = bench / env
        (home / "code").mkdir(parents=True)
        subprocess.run(f"git -C {repo} archive HEAD | tar -x -C {home}/code", shell=True, check=True)
        var = home / "var"
        shutil.copytree(fixtures, var / "momentum-breakout")
        for d in ("paper/site", "approval", "alerts", "spot", "agents"):
            (var / d).mkdir(parents=True, exist_ok=True)
        (home / "etc").mkdir()
        port = 8787 if env == "a" else 8787 + un.OFFSET
        (home / "etc/approval.env").write_text(f"OI_TG_TOKEN_AGENT=000000:bench\nOI_TG_CHAT_AGENT=1\n"
                                               f"OI_APPROVAL_DIR={var}/approval\n")
        (home / "etc/paper.env").write_text(f"OI_PAPER_DIR={var}/paper\nOI_PAPER_ACCOUNT={address(0)}\n"
                                            f"OI_PAPER_DASHBOARD_URL=http://127.0.0.1:{port}\nOI_AGENTS_DIR={var}/agents\n")
        for i in range(1, o.accounts + 1):              # the configured account, then the others (L3)
            net = var / "momentum-breakout/testnet"
            mine = net / "accounts" / address(i) / "strategies"
            mine.mkdir(parents=True)
            ids = sorted(p.parent.name for p in (fixtures / "strategies").glob("*/strategy.json"))
            (mine / "following.json").write_text(json.dumps({"following": ids}))
            if i == 1:
                (net / "state.json").write_text(json.dumps({"account": address(1)}))
    for name, text in files.items():
        (RUN / name).write_text(text)
    sh("ip", "netns", "add", un.NETNS)
    sh("ip", "-n", un.NETNS, "link", "set", "lo", "up")
    loopback_only()
    sh("systemctl", "daemon-reload")
    sh("systemctl", "start", "oibench-fake.service")
    for env in envs:                                     # the paper journal, written under the guard (`seed_paper`)
        home = f"{bench}/{env}"
        #: THE REPLAYED UNITS' SANDBOX: the namespace, the production prefixes inaccessible, nothing written outside
        walls = [x for line in un.sandbox(env, bench) if line.startswith(("Network", "Inaccessible", "Protect",
                                                                            "ReadWrite", "PrivateTmp"))
                 for x in ("-p", line)]
        sh("systemd-run", "--wait", "--collect", "--quiet", *walls,
           "-p", f"EnvironmentFile={home}/etc/approval.env", "-p", f"EnvironmentFile={home}/etc/paper.env",
           "-p", f"WorkingDirectory={home}/code", *[f"--setenv={x}" for x in (
               f"PYTHONPATH={bench}/guard", f"OI_BENCH_ROOT={bench}", f"OI_BENCH_ENV={env}", "OI_BENCH_UNIT=seed",
               "OI_NETWORK=testnet", f"OI_MOMENTUM_DIR={home}/var/momentum-breakout")],
           f"{bench}/venv/bin/python", f"{home}/code/scripts/load/bench.py", "seed-paper", "--lines", str(o.paper_lines))
    (bench / "prepared.json").write_text(json.dumps({
        "sha": sh("git", "-C", str(repo), "rev-parse", "HEAD").strip(), "snapshot": manifest["sha256"],
        "envs": envs, "accounts": o.accounts, "slice_bytes": o.slice_bytes, "latency": o.latency,
        "offset_b_minutes": o.offset_b, "units": sorted(files),
        "paper_lines": o.paper_lines,
        #: WHAT THE BENCH MAKES UP, said with every result
        "synthetic": {"coinbase_trades_per_s": fake.TRADES_PER_S, "spot_store": "empty at start",
                      "paper_journal": f"{o.paper_lines} lines written by the pilot's writer", "preparations": "none",
                      "candles_after_snapshot": "random walk at a fixed seed"}}))


class SeedWriter:
    """THE PILOT'S WRITER, LINEAR, FOR THE SEED ONLY: production's `Writer.append` folds the whole chain before each line
    — its bytes hashed again (#1377): one line a minute there, quadratic for the 157 728 lines of the seed (L1 run:
    46 lines a second at 28 000 before #1377; on #1377's main, 1 315 a second at 10 000 and 154 at 50 000). The same
    lines, chained the same way from the end of the chain folded once here, the lock still the real writer's; the
    pilot's own `run` then appends through production's writer, which folds the whole chain again."""

    def __init__(self, writer):
        from openinterests.research.machine.l4 import registry
        self._registry, self._writer = registry, writer
        state = registry.fold(writer.path)
        if state["verdict"] not in (registry.INTACT, registry.ABSENT):
            raise SystemExit(f"bench: the paper journal is {state['verdict']}: {state['why']}")
        self._seq, self._prev = state["count"], state["last"]
        self._out = open(writer.path, "a", encoding="utf-8")

    def append(self, body: dict) -> dict:
        line = {**body, "seq": self._seq, "prev_sha256": self._prev}
        line["sha"] = self._registry._sha(line)
        self._out.write(json.dumps(line, sort_keys=True, ensure_ascii=False) + "\n")
        self._seq, self._prev = self._seq + 1, line["sha"]
        return line

    def close(self) -> None:
        self._out.close()
        self._writer.close()


def seed_paper(o) -> None:
    """THE MINUTE'S RENDER NEEDS A PAPER JOURNAL: a fresh one retires its driver before any market read, and the render
    then fails on its absent market (found by L1). The VPS's journal names the operator's account and decisions —
    outside the closed list —, so the bench writes its own with the pilot's own writer: `--lines` lines of runs and
    checkpoints, as many as the VPS's, then one run that reads the market (from the fake). Run under the guard."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts/machine"))
    import paper
    p = paper.pilote(paper.configuration(os.environ))
    p._open()
    p._writer = SeedWriter(p._writer)
    start = int(time.time()) - o.lines * 30
    for i in range(o.lines // 2):
        p._ran, p._now = False, start + 60 * i
        p._checkpoint()
    p._writer.close()
    p._retire_ema, p._clock = False, lambda: time.time() // 3600 * 3600 + 120
    p.run()


def _read(p: Path) -> int:
    try:
        return int(p.read_text().split()[0])
    except (OSError, ValueError, IndexError):
        return 0


def _stat(p: Path) -> dict:
    try:
        return {k: int(v) for k, v in (x.split() for x in p.read_text().splitlines())}
    except OSError:
        return {}


def loopback_only() -> list:
    """THE NAMESPACE HAS ONE INTERFACE, ITS LOOPBACK, AND NO ROUTE BEYOND IT — checked, never assumed."""
    links = [x.split(":")[1].strip() for x in sh("ip", "-n", un.NETNS, "-o", "link").splitlines()]
    routes = [r for r in (sh("ip", "-n", un.NETNS, "route") + sh("ip", "-n", un.NETNS, "-6", "route")).splitlines()
              if " dev lo " not in f"{r} "]
    if links != ["lo"] or routes:
        raise SystemExit(f"bench: the namespace reaches beyond loopback ({links}, {routes!r})")
    return links


def _bench_units() -> list:
    """THE BENCH'S OWN UNITS, as `prepare` recorded them before creating any — the only ones `run` and `clean` stop,
    on a bench only."""
    refuse_machine()
    return json.loads(Path(BENCH, "prepared.json").read_text())["units"]


def run(o) -> None:
    ours = _bench_units()
    prep = json.loads(Path(BENCH, "prepared.json").read_text())
    if prep.get("partial"):
        raise SystemExit("bench: the preparation did not finish — `bench.py clean`, then prepare again")
    if Path(BENCH, "ran").exists():                      # a slice's peak is a run's: one run per preparation
        raise SystemExit("bench: already run — prepare again")
    Path(BENCH, "ran").touch()
    netns = loopback_only()
    t0 = time.time()
    sh("systemctl", "start", "oibench-fake.service")
    for env in prep["envs"]:
        for u in un.STARTED:
            sh("systemctl", "start", un.name(f"openinterests-{u}", env))
    peaks, anon = defaultdict(int), defaultdict(int)
    timers = [un.name(f"openinterests-{u}", e) for e in prep["envs"] for u in un.STARTED if u.endswith(".timer")]
    #: EVERY WORKLOAD DRAINS, the pictures the engine starts on its own included; the permanent services stay up
    permanent = {un.name(f"openinterests-{u}.service", e) for e in prep["envs"] for u in PERMANENT}
    work = [u for u in ours if u.startswith("openinterests-") and u.endswith(".service") and u not in permanent]
    drain, busy = None, []
    #: ONE WINDOW FOR EVERY MEASURE: the minutes asked, then the drain — the timers stopped, the passes under way end
    #: on their own — sampled the same way; the live counters and the slices' peaks are read at its end
    while True:
        for p in [CG, *CG.glob("oibench-*.slice"), *CG.glob("oibench-*.slice/*.service")]:
            key, current = p.name, _read(p / "memory.current")
            peaks[key] = max(peaks[key], current)
            #: WITHOUT THE PAGE CACHE, which the kernel reclaims before it stops anything: said beside the peak
            anon[key] = max(anon[key], current - _stat(p / "memory.stat").get("file", 0))
        if drain is None and time.time() >= t0 + o.minutes * 60:
            subprocess.run(["systemctl", "stop", *timers])
            drain = time.time()
        if drain is not None:
            states = subprocess.run(["systemctl", "is-active", *work], text=True, capture_output=True).stdout.split()
            busy = [u for u, st in zip(work, states) if st in ("active", "activating", "deactivating", "reloading")]
            if not busy or time.time() > drain + o.drain * 60:
                break
        time.sleep(1)
    live = {}
    for env in prep["envs"]:
        for u in PERMANENT:
            unit = un.name(f"openinterests-{u}.service", env)
            pid = sh("systemctl", "show", "-p", "MainPID", "--value", unit).strip()
            io = dict(x.split(": ") for x in Path(f"/proc/{pid}/io").read_text().splitlines()) if pid != "0" else {}
            cg = CG / f"oibench-{env}.slice" / unit
            #: THEY STARTED WITH THE WINDOW: their cgroup's CPU is the window's (systemd says it only at their stop)
            live[unit] = {"io": {k: int(v) for k, v in io.items()}, "peak": _read(cg / "memory.peak"),
                          "cpu_s": _stat(cg / "cpu.stat").get("usage_usec", 0) / 1e6}
    slices = {p.name: {"peak": _read(p / "memory.peak"), "events": _stat(p / "memory.events")}
              for p in [CG, *CG.glob("oibench-*.slice")]}
    t1 = time.time()
    subprocess.run(["systemctl", "stop", *ours])
    journal = sh("journalctl", "-o", "json", "--no-pager", f"--since=@{int(t0)}", f"--until=@{int(t1) + 1}",
                 *[x for u in ours if u.startswith("openinterests-") for x in ("-u", u)])
    result = collect(prep, journal, Path(BENCH, "registry"), t0=t0, t1=t1, peaks=peaks, anon=anon, live=live, slices=slices)
    result.update(drain_s=t1 - drain, unfinished=busy)
    result["isolation"]["production_dirs_after"] = [p for p in ("/etc/openinterests", "/var/lib/openinterests")
                                                    if Path(p).exists()]
    result["isolation"]["netns_links"] = netns
    #: CHROMIUM RAN ONLY IF A PICTURE WAS DRAWN — said, never assumed: on the VPS of 2026-11-17 the engine is paused
    #: and the pictures' unit drew none in seven days (its journal), so L1 measures that; L2 seeds recommendations
    result["chromium_exercised"] = any(v.get("pictures") for u, v in result["units"].items() if "charts" in u)
    result["invalid"] = verdict(result)
    Path(o.out).write_text(json.dumps(result, indent=1))
    print(json.dumps({k: result[k] for k in ("memory", "isolation")}, indent=1))


#: THE WORKLOADS A RUN MUST HAVE MEASURED, in each environment: the hourly passes at :02 and :20 included
REQUIRED = ("paper", "markets-facts", "strategies-engine", "recommendations-notify", "momentum-capture", "spot-trades")


def verdict(result: dict) -> list:
    """WHY THE RUN DOES NOT MEASURE WHAT IT SAYS — empty when it does. Fail closed: a pass cut by the drain, a unit
    failed, a connection refused, a request unknown, a process without its guard, a production directory, a stop for
    memory, a workload never run, a permanent service down."""
    iso, units = result["isolation"], result["units"]
    why = [f"unfinished: {u}" for u in result.get("unfinished", [])]
    why += [f"failed: {u}" for u in iso["failed"]] + [f"guard missing: {u}" for u in iso["guard_missing"]]
    why += ["connection refused"] * bool(iso["refused"]) + ["request unknown"] * bool(iso["unknown"])
    why += [f"production directory: {p}" for p in iso.get("production_dirs_after", [])]
    why += ["namespace beyond loopback"] * (iso.get("netns_links", ["lo"]) != ["lo"])
    why += [f"stopped for memory: {s}" for s, v in result["memory"]["slices"].items()
            if v.get("events", {}).get("oom_kill")]
    for env in result["prepared"]["envs"]:
        for u in REQUIRED:
            name = un.name(f"openinterests-{u}.service", env)
            why += [f"never run: {name}"] * (not units.get(name, {}).get("runs"))
        for u in PERMANENT:
            name = un.name(f"openinterests-{u}.service", env)
            why += [f"down: {name}"] * (not units.get(name, {}).get("live"))
    return why


def cpu_seconds(text: str) -> float:
    """systemd's « Consumed 1min 2.345s CPU time » in seconds."""
    m = re.search(r"Consumed (.+?) CPU time", text)
    scale = {"h": 3600, "min": 60, "s": 1, "ms": 0.001, "us": 1e-6}
    return sum(float(n) * scale[u] for n, u in re.findall(r"([\d.]+)(h|min|ms|us|s)\b", m.group(1))) if m else None


def memory_peaks(text: str) -> dict:
    """systemd's « …, 200.0M memory peak, 47.4M memory swap peak » in bytes, when it says them."""
    scale = {"B": 1, "K": 2 ** 10, "M": 2 ** 20, "G": 2 ** 30}
    return {k.replace(" ", "_"): int(float(n) * scale[u])
            for n, u, k in re.findall(r"([\d.]+)([BKMG]) (memory peak|memory swap peak)", text)}


def journal_rows(journal: str):
    """(unit, instant, message, invocation) of each journal line: the invocation is the run systemd numbers, on its own
    lines about the unit (`INVOCATION_ID`) as on the unit's output (`_SYSTEMD_INVOCATION_ID`)."""
    for line in journal.splitlines():
        e = json.loads(line)
        msg = e.get("MESSAGE")
        if isinstance(msg, str):
            yield (e.get("UNIT") or e.get("_SYSTEMD_UNIT"), float(e["__REALTIME_TIMESTAMP"]) / 1e6, msg,
                   e.get("INVOCATION_ID") or e.get("_SYSTEMD_INVOCATION_ID"))


def _blank() -> dict:
    return {"cpu": [], "cpu_failed": [], "renders": [], "facts": [], "failed": [], "runs": 0}


def by_unit(journal: str) -> dict:
    """WHAT THE JOURNAL SAYS OF EACH UNIT. ITS RUNS ARE ITS INVOCATIONS, never its « Consumed … CPU time » lines: systemd
    writes those at the info level only above a second of CPU — below, at the debug level, not stored (L1 run,
    2026-11-17: the short units were said « never run »). `cpu` holds the passes that wrote one."""
    out, failing, runs = defaultdict(_blank), set(), defaultdict(set)
    for unit, t, msg, invocation in journal_rows(journal):
        if not unit:
            continue
        u = out[unit]
        if invocation:
            runs[unit].add(invocation)
            u["runs"] = len(runs[unit])
        if (s := cpu_seconds(msg)) is not None:
            #: A FAILED INVOCATION'S CPU IS NOT A PASS'S: systemd says the failure before the consumption
            u["cpu_failed" if unit in failing else "cpu"].append(s)
            failing.discard(unit)
            for k, v in memory_peaks(msg).items():
                u.setdefault(k, []).append(v)
        elif msg.startswith("render cpu:"):
            u["renders"].append(msg)
        elif msg.startswith("momentum charts: rendered "):
            u["pictures"] = u.get("pictures", 0) + int(msg.split()[3].rstrip(","))
        elif "weight " in msg and "valued" in msg:
            u["facts"].append(msg)
        elif "Failed with result" in msg or "Main process exited, code=killed" in msg:
            u["failed"].append(msg)
            failing.add(unit)
    return dict(out)


def collect(prep, journal, registry: Path, *, t0, t1, peaks, anon, live, slices) -> dict:
    units = by_unit(journal)
    #: WHAT THE RUN DID ONLY: the paper journal's seed, written before it, is not measured
    procs = [r for p in registry.glob("proc-*.jsonl") for x in p.read_text().splitlines()
             if t0 <= (r := json.loads(x))["t"] <= t1]
    reqs = [r for x in (registry / "requests.jsonl").read_text().splitlines() if t0 <= (r := json.loads(x))["t"] <= t1] \
        if (registry / "requests.jsonl").exists() else []
    started = {p["unit"] for p in procs if p["kind"] == "start"}
    for p in procs:
        if p["kind"] == "exit":
            u = units.setdefault(f"{p['unit']}.service", _blank())
            for k in ("read_bytes", "write_bytes", "rchar", "wchar"):
                u[k] = u.get(k, 0) + p["io"][k]
            u["peak"] = max(u.get("peak") or 0, p.get("cgroup_peak") or 0, (p.get("vmhwm_kb") or 0) * 1024)
            for name, (n, s, longest) in p.get("ideas", {}).items():
                acc = u.setdefault("ideas", {}).setdefault(name, [0, 0.0, 0.0])
                acc[0], acc[1], acc[2] = acc[0] + n, acc[1] + s, max(acc[2], longest)
    for unit, v in live.items():
        u = units.setdefault(unit, _blank())
        u.update({k: v["io"].get(k, 0) for k in ("read_bytes", "write_bytes", "rchar", "wchar")}, live=bool(v["io"]),
                 window_cpu_s=v["cpu_s"])
        u["peak"] = max(v["peak"], peaks.get(unit, 0))
    for unit, u in units.items():
        u["guard_loaded"] = unit.removesuffix(".service") in started
        u["memory_max"] = _memory_max(Path(RUN, unit))
    minutes = defaultdict(lambda: defaultdict(int))
    for r in reqs:
        minutes[int(r["t"] // 60 * 60)]["account" if r.get("account") else "market"] += r.get("weight", 0)
    #: THE WORST ROLLING MINUTE, as Hyperliquid and the code's pacer count it: both environments share one address
    worst = rolling_worst(reqs)
    return {"prepared": prep, "t0": t0, "t1": t1, "thresholds": THRESHOLDS, "units": units,
            "memory": {"slice_bytes": prep["slice_bytes"], "slices": slices, "sampled_peak": dict(peaks),
                       "sampled_peak_without_cache": dict(anon)},
            "reads": {"minutes": {k: dict(v) for k, v in sorted(minutes.items())}, "worst_minute": worst,
                      "requests": len(reqs), "by_type": _count(reqs, "type")},
            "isolation": {"refused": [p for p in procs if p["kind"] == "refused"],
                          "unknown": [r for r in reqs if r.get("unknown")],
                          "telegram_sent": sum(1 for r in reqs if r.get("telegram")),
                          "guard_missing": sorted(u for u, v in units.items()
                                                 if u.endswith(".service") and v["runs"] and not v["guard_loaded"]),
                          "failed": {u: v["failed"] for u, v in units.items() if v["failed"]}}}


def rolling_worst(rows) -> int:
    """The highest weight of any 60 seconds — not of a calendar minute, which cuts a burst in two."""
    rows, top, total, i = sorted((r["t"], r.get("weight", 0)) for r in rows), 0, 0, 0
    for t, w in rows:
        total += w
        while rows[i][0] <= t - 60:
            total -= rows[i][1]
            i += 1
        top = max(top, total)
    return top


def _count(rows, key) -> dict:
    out = defaultdict(lambda: [0, 0])
    for r in rows:
        out[str(r.get(key))][0] += 1
        out[str(r.get(key))][1] += r.get("weight", 0)
    return dict(out)


def _memory_max(p: Path):
    m = re.search(r"^MemoryMax=(\d+)M", p.read_text(), re.M) if p.exists() else None
    return int(m.group(1)) * 2 ** 20 if m else None


def clean(_o) -> None:
    refuse_machine()                                     # production's timers keep stamps of the same names
    ours =_bench_units() if Path(BENCH, "prepared.json").exists() else []
    subprocess.run(["systemctl", "stop", *ours])
    for u in ours:
        Path(RUN, u).unlink(missing_ok=True)
    subprocess.run(["systemctl", "daemon-reload"])
    subprocess.run(["ip", "netns", "del", un.NETNS])
    #: THE TIMERS' LAST PASSES FORGOTTEN (second L1 run): the facts timer is `Persistent=true`, and a stamp kept from a
    #: former preparation made the next one catch up a « missed » pass at the start of its run
    for stamp in STAMPS.glob("stamp-openinterests-*"):
        stamp.unlink(missing_ok=True)
    shutil.rmtree(BENCH, ignore_errors=True)


#: THE MEMORY NOT REPLAYED, READ ON THE VPS (plan §4): every second for a minute, the kernel's own (unreclaimable slab,
#: stacks, page tables, per-CPU) and every cgroup but the replayed units — read only
FOOTPRINT = ("cd /sys/fs/cgroup && for i in $(seq 60); do echo T $(date +%s); grep -E '^(SUnreclaim|KernelStack|PageTables|Percpu):' "
             "/proc/meminfo; for c in system.slice user.slice init.scope system.slice/openinterests-*.service; do "
             "echo C $c $(cat $c/memory.current) $(grep '^file ' $c/memory.stat | cut -d' ' -f2); done; sleep 1; done")


def footprint(text: str) -> dict:
    samples, cur = [], None
    for line in text.splitlines():
        w = line.split()
        if w[0] == "T":
            cur = {"t": int(w[1]), "kernel": 0, "cg": {}, "file": {}}
            samples.append(cur)
        elif w[0] == "C" and len(w) == 4:
            cur["cg"][w[1]], cur["file"][w[1]] = int(w[2]), int(w[3])
        elif w[0].endswith(":"):
            cur["kernel"] += int(w[1]) * 1024
    for s in samples:
        for k in ("cg", "file"):                         # the page cache apart: reclaimable, said beside
            rep = sum(v for c, v in s[k].items() if c.startswith("system.slice/") and un.short(c[13:]) in un.REPLAYED)
            s["replayed" if k == "cg" else "replayed_file"] = rep
            s["not_replayed" if k == "cg" else "not_replayed_file"] = (
                s[k]["system.slice"] - rep + s[k].get("user.slice", 0) + s[k].get("init.scope", 0))
        s["not_replayed"] += s["kernel"]
    top = max(samples, key=lambda s: s["not_replayed"])
    return {"samples": len(samples), "max": top, "min_not_replayed": min(s["not_replayed"] for s in samples),
            "max_replayed": max(samples, key=lambda s: s["replayed"])}


def vps_cpu_command(hours: int) -> str:
    us = " ".join(f"-u openinterests-{u}.service" for u in ("paper", "markets-facts", "strategies-engine",
                                                            "recommendations-notify", "momentum-capture", "spot-trades"))
    return f"journalctl -o json --no-pager --since -{hours}h {us} | grep -E 'Consumed|render cpu|weight |Failed with result|code=killed'"


#: THE UNITS WHOSE WORK IS THE VPS'S, so that their CPU ratio is the machines' and nothing else: the hourly pass judges
#: the same markets on the same candles (its verdict and weight said beside, to compare). Not the others: the minute's
#: render draws no preparation on the bench (they are account data), the spot collector reads synthetic trades
CALIBRATION = ("openinterests-markets-facts.service",)
NOT_COMPARABLE = {"openinterests-paper.service": "no preparation on the bench: its momentum part does not run",
                  "openinterests-spot-trades.service": "synthetic trades, one a second per product (fake.py)"}


def factor(vps: dict, bench: dict) -> dict:
    """CPU AT THE VPS / CPU AT THE BENCH, per comparable unit: the VPS's 10th, 50th and 90th centiles over the bench's
    median, with both verdicts to compare; the others named with why they are not."""
    if bench.get("invalid") is None or bench["invalid"]:
        raise SystemExit(f"bench: no factor from an invalid run: {bench.get('invalid')}")
    out = {"not_comparable": NOT_COMPARABLE}
    for unit, v in vps.items():
        if unit not in CALIBRATION:
            continue
        b = bench["units"].get(unit, {}).get("cpu") or []
        if len(v["cpu"]) < 3 or not b:                   # never from fewer than 3 VPS passes, nor without a bench one
            out[unit] = {"insufficient": {"vps_passes": len(v["cpu"]), "bench_passes": len(b)}}
        else:
            q = statistics.quantiles(v["cpu"], n=10)
            m = statistics.median(b)
            out[unit] = {"vps_runs": len(v["cpu"]), "bench_runs": len(b), "bench_median_s": m,
                         "p10": q[0] / m, "median": statistics.median(v["cpu"]) / m, "p90": q[-1] / m,
                         "vps_verdicts": v.get("facts", [])[-3:],
                         "bench_verdicts": bench["units"][unit].get("facts", [])[-3:]}
    return out


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    s = a.add_subparsers(dest="cmd", required=True)
    p = s.add_parser("prepare")
    p.add_argument("--snapshot", required=True)
    p.add_argument("--envs", default="a,b")
    p.add_argument("--accounts", type=int, default=0)
    p.add_argument("--slice-bytes", type=int, required=True)
    p.add_argument("--latency", type=float, default=0.3)
    #: THE READS' STAGGER, MEASURED ON THE BENCH ONLY: the second environment's hourly passes this many minutes later
    p.add_argument("--offset-b", type=int, default=0)
    #: THE VPS'S PAPER JOURNAL, 157 728 lines on 2026-11-17 (read only): the render reads it whole each minute
    p.add_argument("--paper-lines", type=int, default=157_728)
    r = s.add_parser("run")
    r.add_argument("--minutes", type=float, required=True)
    r.add_argument("--drain", type=float, default=20)
    r.add_argument("--out", required=True)
    s.add_parser("clean")
    s.add_parser("seed-paper").add_argument("--lines", type=int, required=True)
    for c in ("vps-footprint", "vps-cpu"):
        v = s.add_parser(c)
        v.add_argument("vps")
        v.add_argument("--hours", type=int, default=48)
    f = s.add_parser("factor")
    f.add_argument("vps_cpu")
    f.add_argument("result")
    o = a.parse_args()
    if o.cmd in ("vps-footprint", "vps-cpu"):
        cmd = FOOTPRINT if o.cmd == "vps-footprint" else vps_cpu_command(o.hours)
        text = sh("ssh", "-o", "BatchMode=yes", o.vps, cmd)
        print(json.dumps(footprint(text) if o.cmd == "vps-footprint" else by_unit(text), indent=1))
    elif o.cmd == "factor":
        print(json.dumps(factor(json.loads(Path(o.vps_cpu).read_text()),
                                json.loads(Path(o.result).read_text())), indent=1))
    else:
        {"prepare": prepare, "run": run, "clean": clean, "seed-paper": seed_paper}[o.cmd](o)
