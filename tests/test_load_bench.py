"""THE SIMULATED LOAD'S BENCH, ITS PURE PARTS (plan A8 rev. 2, L1): the units rewritten without a production path, the
guard in a real process, the fake's weights and answers, the snapshot's closed list. The measures run on the ephemeral
dev machine, never here."""
from __future__ import annotations

import gzip
import io
import json
import os
import subprocess
import sys
import tarfile
import threading
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts" / "load"))
import bench  # noqa: E402
import fake  # noqa: E402
import guard  # noqa: E402
import snapshot  # noqa: E402
import units  # noqa: E402
from openinterests.research.momentum_breakout import candles  # noqa: E402

H = 3_600_000
T0 = 1_794_900_000_000 // H * H


def test_every_unit_of_deploy_is_replayed_or_excluded_with_its_reason():
    seen = {units.short(f) for f in units.classify(REPO / "deploy")}
    assert seen == set(units.REPLAYED) | set(units.EXCLUDED)
    assert not set(units.REPLAYED) & set(units.EXCLUDED)
    assert {"momentum-trader", "momentum-follow", "alert@", "heartbeat"} <= set(units.EXCLUDED)


@pytest.mark.parametrize("env", ["a", "b"])
def test_a_replayed_unit_keeps_its_limits_and_names_no_production_path(env):
    files = units.units(REPO / "deploy", envs=[env], bench="/srv/oi-bench", slice_bytes=500 * 2 ** 20)
    assert "MemoryMax=524288000" in files["oibench.slice"] and "AllowedCPUs=0" in files["oibench.slice"]
    assert "MemorySwapMax=0" in files["oibench.slice"]
    for f, (replayed, _why) in units.classify(REPO / "deploy").items():
        if not replayed:
            assert units.name(f, env) not in files
            continue
        source, text = (REPO / "deploy" / f).read_text(), files[units.name(f, env)]
        kept = [x for x in source.splitlines() if x.startswith(("MemoryMax", "TimeoutStartSec", "Nice", "CPUWeight",
                                                                 "OnCalendar", "AccuracySec"))]
        assert all(x in text.splitlines() for x in kept)
        assert "OnFailure=" not in text
        assert not [x for x in text.splitlines() if not x.startswith("InaccessiblePaths=")
                    and any(p in x for p in units.PREFIXES)]
        if "[Service]" in source:
            for need in (f"Slice=oibench-{env}.slice", "NetworkNamespacePath=/run/netns/oi-bench", "ProtectSystem=strict",
                         "ReadWritePaths=/srv/oi-bench", "PYTHONPATH=/srv/oi-bench/guard",
                         f"OI_MOMENTUM_DIR=/srv/oi-bench/{env}/var/momentum-breakout"):
                assert need in text, (f, need)
            assert all(f"-{p}" in text for p in units.PREFIXES)
    engine = files[units.name("openinterests-strategies-engine.service", env)]
    dashboard = files[units.name("openinterests-dashboard.service", env)]
    if env == "b":
        assert "systemctl start --no-block openinterests-b-momentum-charts.service" in engine
        assert "--port 9787 --api 9789 --strategies 9790" in dashboard
    else:
        assert "systemctl start --no-block openinterests-momentum-charts.service" in engine


def test_a_unit_still_naming_a_production_path_is_refused(tmp_path):
    with pytest.raises(ValueError, match="production path"):
        units.rewrite("[Service]\nExecStart=/bin/cat /run/openinterests-momentum/testnet.env\n", env="a", bench="/b")
    (tmp_path / "openinterests-new.service").write_text("[Service]\n")
    with pytest.raises(ValueError, match="neither replayed nor excluded"):
        units.classify(tmp_path)


def _tar(path: Path, names, body=b"{}") -> Path:
    with tarfile.open(path, "w") as t:
        for n in names:
            data = gzip.compress(body) if n.endswith(".gz") else body
            info = tarfile.TarInfo(n)
            info.size = len(data)
            t.addfile(info, io.BytesIO(data))
    return path


def test_the_snapshot_holds_the_closed_list_and_never_an_account(tmp_path):
    ok = ["asset-ctx-2026-11-17.jsonl.gz", "candles-1d/BTC.json.gz", "markets-facts/candles/4h/xyz_GOLD.json.gz",
          "markets-facts.json", "trade-ideas/ideas.json", "strategies/swing/v2.json", "strategies/activations.jsonl"]
    snapshot.check(ok)
    assert len(snapshot.manifest(_tar(tmp_path / "ok.tar", ok))["files"]) == len(ok)
    for bad in ("strategies/following.json", "testnet/accounts/0xabc/profile.json", "reads/reads-2026-11-17.jsonl",
                "plans/mbs-BTC.json", "trade-ideas/notified.json", "strategies/swing/following.json",
                "approval/web-sessions.json", "../etc/openinterests/paper.env", "strategies/swing/preview.json"):
        with pytest.raises(ValueError):
            snapshot.check([bad])
        with pytest.raises(ValueError):
            snapshot.manifest(_tar(tmp_path / "bad.tar", ok + [bad]))
    for body in (b'{"user": "0x' + b"ab" * 20 + b'"}', b'{"capital_line": "Preview capital: the allocated capital"}'):
        with pytest.raises(ValueError, match="names an account"):
            snapshot.manifest(_tar(tmp_path / "named.tar", ["strategies/swing/v1.json"], body))
    cmd = snapshot.command(3, __import__("datetime").date(2026, 11, 17))
    assert "--exclude=following.json" in cmd and "accounts" not in cmd and "reads" not in cmd


def _fixtures(root: Path) -> Path:
    ctx = {"BTC": ["10", "81000.0", "81010.0", "0.0000125", "1e9"], "ETH": ["20", "1800.0", "1801.0", "0.00001", "1e8"],
           "xyz:GOLD": ["5", "4000.0", "4001.0", "0.00001", "1e7"]}
    line = {"t_ms": T0, "source": "metaAndAssetCtxs", "ctx": ctx, "prev_day": {}, "categories": {"BTC": "crypto"}}
    (root / "asset-ctx-2026-11-17.jsonl.gz").write_bytes(gzip.compress((json.dumps(line) + "\n").encode()))
    d = root / "markets-facts" / "candles" / "1h"
    d.mkdir(parents=True)
    rows = [{"t": T0 - k * H, "o": "1", "h": "2", "l": "0.5", "c": "1.5", "v": "3"} for k in range(10, 0, -1)]
    (d / "BTC.json.gz").write_bytes(gzip.compress(json.dumps({"rows": rows}).encode()))
    return root


def test_the_fake_weighs_as_hyperliquid_and_the_candles_as_the_code():
    assert fake.weight("candleSnapshot", 301) == candles.weight(301)
    assert fake.weight("allMids", 0) == fake.weight("clearinghouseState", 0) == 2
    assert fake.weight("userRole", 0) == 60 and fake.weight("meta", 0) == 20
    assert fake.weight("userFills", 41) == 23 and fake.weight("frontendOpenOrders", 0) == 20


def test_the_fake_answers_what_the_code_reads_and_refuses_the_unknown(tmp_path):
    from openinterests.market import capture
    m = fake.Market(_fixtures(tmp_path))
    got = capture.read(post=lambda body: fake.info(m, body)[0])
    assert set(got["ctx"]) == {"BTC", "ETH", "xyz:GOLD"} and got["categories"] == {"BTC": "crypto"}
    body = {"type": "candleSnapshot", "req": {"coin": "BTC", "interval": "1h", "startTime": T0 - 5 * H, "endTime": T0 + 3 * H}}
    rows, n, account = fake.info(m, body)
    assert n == 9 and not account and rows[0]["c"] == "1.5" and rows[-1]["t"] == T0 + 3 * H
    assert fake.info(fake.Market(tmp_path), body)[0] == rows                  # the walk is the same at a fixed seed
    assert fake.info(m, {"type": "clearinghouseState", "user": bench.address(1)})[2] is True
    page = fake.trades(m, "BTC-USD", 0, T0)
    assert len(page) == 1000 and page[0]["trade_id"] == T0 // 1000 and page[0]["price"] == "81000.0"
    assert fake.trades(m, "BTC-USD", page[-1]["trade_id"], T0)[0]["trade_id"] == page[-1]["trade_id"] - 1
    for unknown in ({"type": "exchange"}, {"type": "vaultDetails"}):
        with pytest.raises(KeyError):
            fake.info(m, unknown)


def test_the_guard_refuses_the_network_and_sends_every_read_to_the_fake(tmp_path):
    (tmp_path / "fixtures").mkdir()
    fixtures = _fixtures(tmp_path / "fixtures")
    (tmp_path / "registry").mkdir()
    (tmp_path / "guard").mkdir()
    (tmp_path / "guard" / "sitecustomize.py").write_text((REPO / "scripts/load/guard.py").read_text())
    srv = fake.server(fake.Market(fixtures), tmp_path / "registry" / "requests.jsonl", port=0, latency=0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    probe = """
import http.client, json, socket, urllib.error, urllib.request
try:
    socket.create_connection(("192.0.2.1", 443), timeout=1); print("LEAK")
except OSError:
    print("refused")
req = urllib.request.Request("https://api.hyperliquid.xyz/info", json.dumps({"type": "allMids"}).encode())
print(sorted(json.load(urllib.request.urlopen(req))))
c = http.client.HTTPSConnection("api.hyperliquid-testnet.xyz", 443, timeout=5)
c.request("POST", "/info", body=json.dumps({"type": "candleSnapshot", "req": {"coin": "BTC", "interval": "1h",
          "startTime": %d, "endTime": %d}}))
print(len(json.loads(c.getresponse().read())))
try:
    urllib.request.urlopen("https://example.org/x")
except urllib.error.HTTPError as e:
    print(e.code)
""" % (T0 - 5 * H, T0)
    env = {**os.environ, "PYTHONPATH": str(tmp_path / "guard"), "OI_BENCH_ROOT": str(tmp_path), "OI_BENCH_UNIT": "probe",
           "OI_BENCH_FAKE_PORT": str(srv.server_address[1])}
    out = subprocess.run([sys.executable, "-c", probe], env=env, capture_output=True, text=True, timeout=60)
    srv.shutdown()
    assert out.stdout.split("\n")[:4] == ["refused", "['BTC', 'ETH']", "6", "599"], out.stderr
    procs = [json.loads(x) for p in (tmp_path / "registry").glob("proc-a-probe-*.jsonl") for x in p.read_text().splitlines()]
    assert [p["kind"] for p in procs] == ["start", "refused", "exit"]
    assert "192.0.2.1" in procs[1]["address"]
    assert procs[2]["io"].get("rchar", 0) > 0 or sys.platform != "linux"     # /proc/<pid>/io is Linux's
    reqs = [json.loads(x) for x in (tmp_path / "registry" / "requests.jsonl").read_text().splitlines()]
    assert [(r["host"], r.get("type"), r.get("weight")) for r in reqs[:2]] == [
        ("api.hyperliquid.xyz", "allMids", 2), ("api.hyperliquid-testnet.xyz", "candleSnapshot", candles.weight(6))]
    assert reqs[2]["host"] == "example.org" and reqs[2]["unknown"]


def test_the_second_environment_starts_its_own_units(monkeypatch):
    seen = []
    monkeypatch.setattr(guard, "ENV", "b")
    guard._renamed(lambda self, args, *a, **kw: seen.append(args))(None, ["systemctl", "start", "--no-block",
                                                                        "openinterests-momentum-charts.service"])
    assert seen == [["systemctl", "start", "--no-block", "openinterests-b-momentum-charts.service"]]


def test_the_bench_refuses_a_production_machine(tmp_path):
    bench.refuse_machine(tmp_path)
    (tmp_path / "etc" / "openinterests").mkdir(parents=True)
    with pytest.raises(SystemExit, match="production"):
        bench.refuse_machine(tmp_path)


def test_the_memory_not_replayed_and_the_cpu_systemd_writes():
    text = ("T 100\nSUnreclaim: 1000 kB\nKernelStack: 24 kB\nC system.slice 500000 50\nC user.slice 30000 5\n"
            "C init.scope 1000 1\nC system.slice/openinterests-paper.service 100000 10\n"
            "C system.slice/openinterests-momentum-trader.service 200000 20\n")
    top = bench.footprint(text)["max"]
    assert top["not_replayed"] == 500000 - 100000 + 30000 + 1000 + 1024 * 1024
    assert top["not_replayed_file"] == 50 - 10 + 5 + 1
    assert bench.cpu_seconds("openinterests-paper.service: Consumed 1min 2.5s CPU time.") == 62.5
    assert bench.cpu_seconds("Consumed 345ms CPU time, 12.3M memory peak.") == pytest.approx(0.345)
    assert bench.memory_peaks("Consumed 8.9s CPU time, 200.0M memory peak, 62.2M memory swap peak.") == {
        "memory_peak": 200 * 2 ** 20, "memory_swap_peak": int(62.2 * 2 ** 20)}
    rows = "\n".join(json.dumps({"UNIT": "openinterests-markets-facts.service", "__REALTIME_TIMESTAMP": "1",
                                  "MESSAGE": m}) for m in ("Consumed 30s CPU time.", "Failed with result 'exit-code'.",
                                                           "Consumed 2s CPU time.", "Consumed 31s CPU time."))
    facts = bench.by_unit(rows)["openinterests-markets-facts.service"]
    assert facts["cpu"] == [30.0, 31.0] and facts["cpu_failed"] == [2.0]
    row = json.dumps({"UNIT": "openinterests-momentum-charts.service", "__REALTIME_TIMESTAMP": "1",
                      "MESSAGE": "momentum charts: rendered 2, kept 0, removed 0, skipped 0, failed 0"})
    assert bench.by_unit(row)["openinterests-momentum-charts.service"]["pictures"] == 2


def test_a_run_that_did_not_measure_what_it_says_is_invalid():
    def result(**iso):
        units = {f"openinterests-{u}.service": {"runs": 3} for u in bench.REQUIRED}
        units.update({f"openinterests-{u}.service": {"runs": 0, "live": True} for u in bench.PERMANENT})
        return {"prepared": {"envs": ["a"]}, "units": units, "unfinished": [],
                "memory": {"slices": {"oibench.slice": {"events": {"oom_kill": 0}}}},
                "isolation": {"failed": {}, "guard_missing": [], "refused": [], "unknown": [], **iso}}
    assert bench.verdict(result()) == []
    assert bench.verdict(result(refused=[{"address": "('1.2.3.4', 443)"}])) == ["connection refused"]
    assert bench.verdict(result(failed={"openinterests-paper.service": ["Failed"]})) == [
        "failed: openinterests-paper.service"]
    skipped = result()
    skipped["units"]["openinterests-strategies-engine.service"]["runs"] = 0
    skipped["memory"]["slices"]["oibench.slice"]["events"]["oom_kill"] = 1
    skipped["units"]["openinterests-approval.service"]["live"] = False
    assert bench.verdict(skipped) == ["stopped for memory: oibench.slice",
                                      "never run: openinterests-strategies-engine.service",
                                      "down: openinterests-approval.service"]


def test_no_factor_from_an_invalid_run():
    vps = {"openinterests-markets-facts.service": {"cpu": [33.0, 35.0, 37.0, 49.0]},
           "openinterests-spot-trades.service": {"cpu": [3.0, 3.0, 3.0]}}
    good = {"invalid": [], "units": {"openinterests-markets-facts.service": {"cpu": [20.0]},
                                     "openinterests-spot-trades.service": {"cpu": [1.0]}}}
    got = bench.factor(vps, good)
    assert got["openinterests-markets-facts.service"]["median"] == 36.0 / 20.0
    assert "openinterests-spot-trades.service" not in got and "synthetic" in got["not_comparable"][
        "openinterests-spot-trades.service"]
    for bad in ({**good, "invalid": ["failed: x"]}, {"units": good["units"]}):
        with pytest.raises(SystemExit, match="invalid"):
            bench.factor(vps, bad)


def test_the_worst_minute_rolls_and_the_snapshot_id_covers_every_file(tmp_path):
    rows = [{"t": 59.5, "weight": 800}, {"t": 60.5, "weight": 800}, {"t": 130.0, "weight": 100}]
    assert bench.rolling_worst(rows) == 1600 and bench.rolling_worst([]) == 0
    names = ["markets-facts.json", "trade-ideas/ideas.json"]
    one = snapshot.manifest(_tar(tmp_path / "1.tar", names, b'{"a": 1}'))["sha256"]
    with tarfile.open(tmp_path / "2.tar", "w") as t:
        for n, body in ((names[0], b'{"a": 2}'), (names[1], b'{"a": 1}')):
            info = tarfile.TarInfo(n)
            info.size = len(body)
            t.addfile(info, io.BytesIO(body))
    assert snapshot.manifest(tmp_path / "2.tar")["sha256"] != one


def test_the_spot_collector_sums_the_fakes_trades(tmp_path):
    from urllib.parse import parse_qs, urlsplit
    from openinterests.market.spot import coinbase_trades as cb
    m = fake.Market(_fixtures(tmp_path))
    clock = {"now": T0 + 30_000}

    def get(url):
        u = urlsplit(url)
        return fake.trades(m, u.path.split("/")[2], int(parse_qs(u.query).get("after", ["0"])[0]), clock["now"])
    first = cb.poll(tmp_path / "spot", "BTC-USD", now_ms=clock["now"], get=get, sleep=lambda _s: None)
    clock["now"] += 2 * H
    later = cb.poll(tmp_path / "spot", "BTC-USD", now_ms=clock["now"], get=get, sleep=lambda _s: None)
    assert first["records"] == [] and later["error"] is None and later["records"]
    assert later["records"][0]["trades"] == 3600


def test_the_paper_journal_seed_folds_its_chain_once_and_writes_the_pilots_bytes(tmp_path, monkeypatch):
    """FOUND BY THE L1 RUN (2026-11-17), STILL TRUE AFTER #1377: the pilot's writer folds the whole chain before each
    line — its bytes hashed again; one line a minute in production, quadratic for the 157 728 lines the bench seeds
    (measured on #1377's main: 1 315 lines a second at 10 000, 154 at 50 000). The seed's writer chains the same lines
    to the same bytes from where the journal stands, the chain folded once."""
    from openinterests.research.machine.l4 import registry
    bodies = [{"event": "run", "t": 60 * i} if i % 2 == 0 else {"event": "checkpoint", "signals": 0} for i in range(300)]
    pilots = registry.Writer(tmp_path / "pilot" / "paper.jsonl")
    for b in bodies[:7]:
        pilots.append(b)
    pilots.close()
    (tmp_path / "seed").mkdir()
    (tmp_path / "seed/paper.jsonl").write_bytes((tmp_path / "pilot/paper.jsonl").read_bytes())
    pilots = registry.Writer(tmp_path / "pilot" / "paper.jsonl")
    for b in bodies[7:]:
        pilots.append(b)
    pilots.close()
    folds, real = [], registry.fold
    monkeypatch.setattr(registry, "fold", lambda p, *a: folds.append(p) or real(p, *a))
    seed = bench.SeedWriter(registry.Writer(tmp_path / "seed" / "paper.jsonl"))
    assert [seed.append(b) for b in bodies[7:]][-1]["seq"] == 299
    seed.close()
    assert len(folds) == 1
    assert (tmp_path / "seed/paper.jsonl").read_bytes() == (tmp_path / "pilot/paper.jsonl").read_bytes()
    monkeypatch.undo()
    assert registry.read(tmp_path / "seed/paper.jsonl")["verdict"] == registry.INTACT
    (tmp_path / "broken.jsonl").write_text('{"seq": 3}\n')
    with pytest.raises(SystemExit, match="paper journal"):
        bench.SeedWriter(registry.Writer(tmp_path / "broken.jsonl"))


def _row(unit, msg, invocation=None, own=False):
    e = {"__REALTIME_TIMESTAMP": "1", "MESSAGE": msg}
    if own:
        e.update(_SYSTEMD_UNIT=unit, _SYSTEMD_INVOCATION_ID=invocation)
    else:
        e.update(UNIT=unit, **({"INVOCATION_ID": invocation} if invocation else {}))
    return json.dumps(e)


def test_a_unit_that_ran_is_counted_by_its_invocations_not_by_systemds_cpu_line():
    """FOUND BY THE L1 RUN (2026-11-17): systemd writes « Consumed … CPU time » at the info level only above a second of
    CPU (below it, at the debug level, not stored): the engine, the notifier, the captures and most spot passes ran
    and were said « never run ». A run is one invocation of the unit, as systemd numbers it on every line about it."""
    u = "openinterests-recommendations-notify.service"
    rows = [_row(u, f"Starting {u}...", "i1"), _row(u, "notify: no account", "i1", own=True),
            _row(u, f"{u}: Deactivated successfully.", "i1"),
            _row(u, f"Starting {u}...", "i2"), _row(u, f"{u}: Deactivated successfully.", "i2"),
            _row(u, f"Finished {u}.", "i2"), _row(u, "a line without an invocation")]
    got = bench.by_unit("\n".join(rows))[u]
    assert got["runs"] == 2 and got["cpu"] == []
    facts = "openinterests-markets-facts.service"
    rows = [_row(facts, "Starting …", "f1"), _row(facts, "Consumed 25.2s CPU time, 44.0M memory peak.", "f1"),
            _row(facts, "Starting …", "f2"), _row(facts, "Failed with result 'oom-kill'.", "f2"),
            _row(facts, "Consumed 2s CPU time.", "f2")]
    got = bench.by_unit("\n".join(rows))[facts]
    assert got["runs"] == 2 and got["cpu"] == [25.2] and got["cpu_failed"] == [2.0] and len(got["failed"]) == 1


def test_a_run_whose_short_units_wrote_no_cpu_line_is_valid(tmp_path):
    rows = []
    for u in bench.REQUIRED:
        name = f"openinterests-{u}.service"
        rows += [_row(name, f"Starting {name}...", f"{u}-1"), _row(name, f"{name}: Deactivated successfully.", f"{u}-1")]
        timer = name.replace(".service", ".timer")              # a timer has its invocation too: never a process
        rows += [_row(timer, f"Started {timer}.", f"{u}-t")]
    (tmp_path / "requests.jsonl").write_text("")
    for u in (*bench.REQUIRED, *bench.PERMANENT):
        (tmp_path / f"proc-a-openinterests-{u}-1.jsonl").write_text(json.dumps(
            {"kind": "start", "t": 5, "unit": f"openinterests-{u}"}) + "\n")
    live = {f"openinterests-{u}.service": {"io": {"read_bytes": 1}, "peak": 1, "cpu_s": 0.1} for u in bench.PERMANENT}
    got = bench.collect({"envs": ["a"], "slice_bytes": 1}, "\n".join(rows), tmp_path, t0=0, t1=10, peaks={}, anon={},
                        live=live, slices={"oibench.slice": {"peak": 1, "events": {"oom_kill": 0}}})
    got.update(unfinished=[])
    got["isolation"].update(production_dirs_after=[], netns_links=["lo"])
    assert bench.verdict(got) == []
    assert all(got["units"][f"openinterests-{u}.service"]["runs"] == 1 for u in bench.REQUIRED)
    (tmp_path / "proc-a-openinterests-paper-1.jsonl").unlink()
    got = bench.collect({"envs": ["a"], "slice_bytes": 1}, "\n".join(rows), tmp_path, t0=0, t1=10, peaks={}, anon={},
                        live=live, slices={"oibench.slice": {"peak": 1, "events": {"oom_kill": 0}}})
    assert got["isolation"]["guard_missing"] == ["openinterests-paper.service"]


def test_the_second_environments_hourly_passes_can_be_offset_on_the_bench_only():
    """THE READS' STAGGER (L1 run, 2026-11-17: the worst rolling minute, 1 456 units, was both environments' hourly
    passes at once on one address): `--offset-b` moves the second environment's hourly passes by that many minutes,
    on the bench's copies only — the rhythms of every minute and every five minutes kept, the first environment and
    `deploy/` untouched."""
    deploy = REPO / "deploy"
    before = {p.name: p.read_text() for p in deploy.glob("openinterests-*")}
    files = units.units(deploy, envs=["a", "b"], bench="/srv/oi-bench", slice_bytes=1, offset_b=30)
    assert {p.name: p.read_text() for p in deploy.glob("openinterests-*")} == before
    cal = {n: [x for x in t.splitlines() if x.startswith("OnCalendar=")] for n, t in files.items()}
    assert cal["openinterests-markets-facts.timer"] == ["OnCalendar=*-*-* *:20:00 UTC"]
    assert cal["openinterests-b-markets-facts.timer"] == ["OnCalendar=*-*-* *:50:00 UTC"]
    assert cal["openinterests-b-strategies-engine.timer"] == ["OnCalendar=*-*-* *:32:00 UTC"]
    for every in ("paper", "momentum-capture", "spot-trades", "recommendations-notify"):
        assert cal[f"openinterests-b-{every}.timer"] == cal[f"openinterests-{every}.timer"]
    assert units.units(deploy, envs=["a", "b"], bench="/b", slice_bytes=1) == units.units(
        deploy, envs=["a", "b"], bench="/b", slice_bytes=1, offset_b=0)
    assert units.offset("OnCalendar=*-*-* *:50:00 UTC", 30) == "OnCalendar=*-*-* *:20:00 UTC"
    with pytest.raises(ValueError):
        units.units(deploy, envs=["a"], bench="/b", slice_bytes=1, offset_b=30)


def test_clean_forgets_the_bench_timers_last_passes(tmp_path, monkeypatch):
    """FOUND BY THE SECOND L1 RUN (2026-11-17): the hourly facts timer is `Persistent=true`; its stamp, kept by systemd
    under /var/lib/systemd/timers, outlived `clean`, and the next preparation's timer caught up its « missed » pass at
    the start of the run — the second environment's pass ran at 12:59, not at :20. A cleaned bench forgets them."""
    stamps, run, root = tmp_path / "timers", tmp_path / "run", tmp_path / "bench"
    for d in (stamps, run, root):
        d.mkdir()
    for name in ("stamp-openinterests-markets-facts.timer", "stamp-openinterests-b-markets-facts.timer",
                 "stamp-apt-daily.timer"):
        (stamps / name).touch()
    (root / "prepared.json").write_text(json.dumps({"units": ["openinterests-markets-facts.timer"]}))
    monkeypatch.setattr(bench, "STAMPS", stamps)
    monkeypatch.setattr(bench, "RUN", run)
    monkeypatch.setattr(bench, "BENCH", str(root))
    monkeypatch.setattr(bench.subprocess, "run", lambda *a, **kw: None)
    bench.clean(None)
    assert sorted(p.name for p in stamps.iterdir()) == ["stamp-apt-daily.timer"]
    assert not root.exists()
