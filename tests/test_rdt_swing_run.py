"""LOT C5 — RDT SWING RUN AT EACH 4H CLOSE (framing `openinterests-reviews/77-trade-like-a-machine/v2/
17-checkpoint-final.md` §5, lot C5: « Le système tourne à chaque clôture de 4 heures et écrit au registre — réutilise la
collecte existante — critère : aucun module d'ordres importé, aucun compte lu »; `03-specifications-des-moteurs.md`
rev. 5, M1-14: the state of M1 is carried by the registry).

A fake Hyperliquid (`World`) serves candles, contexts and funding from one seeded random walk per market and counts
every request and its weight; the captures are written as the capture service writes them. What is proven: a close
run twice writes once; a market whose candles cannot be read is « not evaluable » alone; the carry of close k is the
prior of close k + 1; the run imports no order, account, execution or page module; every read goes through the read
budget, the cold start spread under its weight."""
from __future__ import annotations

import ast
import gzip
import json
import os
import random
import subprocess
import sys
from decimal import Decimal as D
from pathlib import Path

import pytest

from openinterests.ideas import rdt_swing as rs
from openinterests.ideas import rdt_swing_run as run
from openinterests.ideas import registry, system_rules
from openinterests.market import candles as cd
from openinterests.market import capture
from openinterests.market import kept_candles as kc

ROOT = Path(__file__).resolve().parents[1]
RULES = system_rules.latest("rdt-swing")
H, H4, DAY = 3_600_000, 14_400_000, 86_400_000
#: 2026-07-20T12:00Z, a 4h close; the history starts 260 days before it (over the 200 days of the SMA 200)
T0 = 1_784_548_800_000
START = T0 - 260 * DAY
#: (market, Hyperliquid's type, start price, 24h volume in dollars) — BTC the Crypto reference, xyz:SP500 the Stocks one
MARKETS = (("BTC", None, "60000", "3800000000"), ("ETH", None, "3000", "900000000"), ("DOGE", None, "0.2", "1000000"),
           ("xyz:SP500", "indices", "6000", "40000000"), ("xyz:NVDA", "stocks", "180", "60000000"),
           ("xyz:GOLD", "commodities", "2400", "20000000"))


def _walk(price: str, seed: int, hours: int) -> list:
    rnd, p, out = random.Random(seed), D(price), []
    q = D("0.000001") if p < 1 else D("0.01")
    for i in range(hours):
        o = p
        c = (o * (1 + D(rnd.randint(-120, 125)) / 10_000)).quantize(q)
        h, lo = (max(o, c) * D("1.002")).quantize(q), (min(o, c) * D("0.998")).quantize(q)
        out.append({"t": START + i * H, "o": o, "h": h, "l": lo, "c": c, "v": D(rnd.randint(1, 900))})
        p = c
    return out


class World:
    """Hyperliquid's info endpoint, faked: candles (at most 5 000 an answer, the latest), contexts, funding; every
    request counted with its weight (`candles.weight` for a snapshot, 20 for an info read, 20 + 1 per 20 rows of
    funding). `broken`: markets whose candles are answered with garbage."""

    def __init__(self, hours: int = (T0 + 3 * DAY - START) // H, broken=()):
        self.hours = {m: _walk(p, i, hours) for i, (m, _t, p, _v) in enumerate(MARKETS)}
        self.series = {}
        for m, rows in self.hours.items():
            self.series[(m, "1h")] = rows
            for iv, step in (("4h", H4), ("1d", DAY)):
                groups = {}
                for k in rows:
                    groups.setdefault(k["t"] // step * step, []).append(k)
                self.series[(m, iv)] = [cd.compose(g, t) for t, g in sorted(groups.items()) if len(g) == step // H]
        self.broken, self.calls, self.weight = set(broken), [], 0

    def __call__(self, body: dict):
        self.calls.append(body)
        kind = body.get("type")
        if kind == "candleSnapshot":
            q = body["req"]
            step = cd.INTERVAL_MS[q["interval"]]
            self.weight += cd.weight(max(0, (q["endTime"] - q["startTime"]) // step + 1))
            if q["coin"] in self.broken:
                return {"error": "garbage"}
            rows = [k for k in self.series.get((q["coin"], q["interval"]), [])
                    if k["t"] + step > q["startTime"] and k["t"] <= q["endTime"]][-5000:]
            return [{"t": k["t"], "T": k["t"] + step - 1, "s": q["coin"], "i": q["interval"],
                     **{f: str(k[f]) for f in "ohlcv"}, "n": 1} for k in rows]
        if kind == "fundingHistory":
            hours = [t for t in range(body["startTime"] // H * H + H, body["endTime"] + 1, H)][:500]
            self.weight += 20 + -(-len(hours) // 20)
            return [{"coin": body["coin"], "time": t, "fundingRate": "0.0000125", "premium": "0"} for t in hours]
        self.weight += capture.INFO_WEIGHT
        if kind == "metaAndAssetCtxs":
            dex = body.get("dex")
            names = [m for m, *_ in MARKETS if (m.split(":")[0] if ":" in m else None) == dex]
            return [{"universe": [{"name": m, "szDecimals": 2 if ":" in m else 4} for m in names]},
                    [_ctx(m) for m in names]]
        if kind == "perpDexs":
            return [None, {"name": "xyz"}]
        if kind == "perpCategories":
            return [[m, t] for m, t, *_ in MARKETS if t]
        raise AssertionError(f"an unexpected request: {body}")


def _ctx(m: str) -> dict:
    p, v = next((p, v) for x, _t, p, v in MARKETS if x == m)
    return {"openInterest": "1000", "markPx": p, "oraclePx": p, "funding": "0.0000125", "dayNtlVlm": v,
            "prevDayPx": p}


def _capture(root, t_ms: int, missing=(), unread=(), invalid=(), categories=True) -> None:
    """One capture as the capture service writes it (`capture.append`): a DEX `unread` lists none of its markets, an
    `invalid` market is named there, `categories` False is a `perpCategories` read that failed."""
    gone = set(missing) | set(invalid) | {m for m, *_ in MARKETS if capture.market_of(m) in unread}
    ctx = {m: [_ctx(m)[f] for f in capture.FIELDS] for m, *_ in MARKETS if m not in gone}
    capture.append(root, {"t_ms": t_ms, "source": capture.SOURCE, "ctx": ctx, "invalid": sorted(invalid),
                          "markets": ["first", "xyz"], "unread": list(unread), "prev_day": {},
                          "categories": {m: t for m, t, *_ in MARKETS if t} if categories else {}, "known_ms": t_ms})


class Counting(cd.Pacer):
    """The read budget, faked: every spend counted, never a wait."""

    def __init__(self):
        super().__init__(10 ** 9, clock=lambda: 0.0, sleep=lambda s: None)
        self.spent = []

    def spend(self, w):
        self.spent.append(w)
        super().spend(w)


def _run(root, world, t, **kw):
    shape = {k: kw.pop(k) for k in ("missing", "unread", "invalid", "categories") if k in kw}
    for at in {t, t // DAY * DAY}:
        if capture.at(root, at) is None:
            _capture(root, at + 2 * 60_000, **shape)
    pacer = kw.pop("pacer", None) or Counting()
    return run.run_close(root, t, post=world, pacer=pacer, clock=lambda: (t + 5 * 60_000) / 1000, **kw)


def _lines(root, kind=None, close=None):
    return [x for x in registry.read(root, "rdt-swing") if (kind is None or x["kind"] == kind)
            and (close is None or x["close_ms"] == close)]


@pytest.fixture(scope="module")
def world():
    return World()


# -- written once ------------------------------------------------------------------------------------------------------

def test_a_close_run_twice_writes_once(tmp_path, world):
    first = _run(tmp_path, world, T0)
    assert first["status"] == "written" and first["lines"] > 0
    before = run.aggregate_path(tmp_path, RULES)
    on_disk = registry.path(tmp_path, "rdt-swing").read_bytes()
    assert before.exists()
    again = _run(tmp_path, world, T0)
    assert again["status"] == "already_written" and again["lines"] == 0 and again["reads"] == 0
    assert registry.path(tmp_path, "rdt-swing").read_bytes() == on_disk
    # every reference judged once at this close, the market lines last (a write cut short leaves the close unwritten)
    lines = _lines(tmp_path)
    refs = [(x["reference"], x["mode"]) for x in lines if x["kind"] == "market"]
    assert sorted(refs) == sorted([("BTC", rs.RS), ("xyz:SP500", rs.RS),                  # Crypto's, Stocks'
                                   ("BTC", rs.AT), ("xyz:SP500", rs.AT), ("xyz:GOLD", rs.AT)])   # each its own
    assert all(x["kind"] == "market" for x in lines[-len(refs):])
    # a close older than one written is never run
    assert _run(tmp_path, world, T0 - H4)["status"] == "behind"
    assert registry.path(tmp_path, "rdt-swing").read_bytes() == on_disk


def test_every_line_carries_its_universe_and_identity(tmp_path, world):
    _run(tmp_path, world, T0)
    for x in _lines(tmp_path):
        assert (x["system_id"], x["version"], x["sha256"]) == (RULES["id"], RULES["version"], RULES["sha256"])
        assert x["universe"] in ("Crypto", "Stocks", "Indices", "Commodities")


# -- a missing series: that market alone -------------------------------------------------------------------------------

def test_a_market_whose_candles_cannot_be_read_is_not_evaluable_alone(tmp_path):
    broken = World(broken=("xyz:GOLD",))
    out = _run(tmp_path, broken, T0)
    assert out["status"] == "written"
    got = {(x["reference"], x["mode"]): x for x in _lines(tmp_path, "market")}
    gold = got[("xyz:GOLD", rs.AT)]
    assert gold["state"] == rs.NOT_EVALUABLE and "not read" in gold["reason"]
    assert "xyz:GOLD:absolute-trend" in out["not_evaluable"]
    others = [x for k, x in got.items() if k[0] != "xyz:GOLD"]
    assert others and all(x["state"] != rs.NOT_EVALUABLE for x in others), [(x["reference"], x["reason"]) for x in others]


def test_no_capture_at_the_close_writes_nothing(tmp_path, world):
    out = run.run_close(tmp_path, T0, post=world, pacer=Counting(), clock=lambda: T0 / 1000)
    assert out["status"] == "no_capture" and not registry.path(tmp_path, "rdt-swing").exists()


def test_a_market_gone_from_the_capture_cancels_its_armed_plan(tmp_path):
    r = rs.Rules(RULES)
    plan = dict(r.identity(mode=rs.RS, kind="plan", instant_ms=T0 - H4, setup_id="compression"), coin="ETH",
                side="long", s=1, status="planned", N="100", E="101", P="97", C="110", I="97.01", universe="Crypto")
    registry.append(tmp_path, [plan])
    assert run._armed(registry.read(tmp_path, "rdt-swing"), T0) == {"ETH": registry.read(tmp_path, "rdt-swing")[0]}
    _run(tmp_path, World(), T0, missing=("ETH",))
    cancel = _lines(tmp_path, "cancel", T0)
    assert [(x["coin"], x["reason"], x["setup_id"]) for x in cancel] == [("ETH", "market_unavailable", "compression")]
    assert run._armed(registry.read(tmp_path, "rdt-swing"), T0 + H4) == {}


def test_an_armed_plan_stays_armed_through_lines_that_could_not_verify_it():
    r = rs.Rules(RULES)

    def line(t, status, kind="plan"):
        return dict(r.identity(mode=rs.RS, kind=kind, instant_ms=t, setup_id="compression"), coin="ETH",
                    status=status)
    planned = line(T0 - 3 * H4, "planned")
    assert run._armed([planned, line(T0 - 2 * H4, "not_verified"), line(T0 - H4, rs.NOT_EVALUABLE)], T0) == \
        {"ETH": planned}
    assert run._armed([planned, line(T0 - H4, "cancelled", "cancel")], T0) == {}
    assert run._armed([planned, line(T0 - H4, "refused")], T0) == {}
    assert run._armed([planned], T0 - 3 * H4) == {}                  # never a line of this close or after


# -- M1's state, carried by the registry (rev. 5, M1-14) ---------------------------------------------------------------

def test_the_carry_of_close_k_is_the_prior_of_close_k_plus_1(tmp_path, world, monkeypatch):
    first = _run(tmp_path, world, T0)
    assert sorted(first["cold"]) == sorted(["BTC:relative-strength", "xyz:SP500:relative-strength",
                                            "BTC:absolute-trend", "xyz:SP500:absolute-trend",
                                            "xyz:GOLD:absolute-trend"])
    k = {(x["reference"], x["mode"]): x for x in _lines(tmp_path, "market", T0)}
    seen = {}
    real = rs.market

    def spy(daily, four_h, rules, instant_ms, *, mode, reference, prior=None):
        seen[(reference, mode)] = prior
        return real(daily, four_h, rules, instant_ms, mode=mode, reference=reference, prior=prior)
    monkeypatch.setattr(rs, "market", spy)
    second = _run(tmp_path, world, T0 + H4)
    assert second["status"] == "written" and second["cold"] == [] and second["history_weight"] == 0
    assert seen == k                                          # each reference from its own line of the close before
    for key, x in {(x["reference"], x["mode"]): x for x in _lines(tmp_path, "market", T0 + H4)}.items():
        if x["carry"] is not None:
            assert x["carry"]["close_ms"] == T0 + H4
        # the state continued from close k: only the closes after it were replayed
        assert all(e["at_ms"] > T0 for e in x["events"]), key


# -- the read budget -----------------------------------------------------------------------------------------------------

def test_every_read_goes_through_the_read_budget(tmp_path, world):
    world.calls.clear()
    world.weight = 0
    pacer = Counting()
    out = _run(tmp_path, world, T0, pacer=pacer)
    assert world.calls and sum(pacer.spent) == world.weight == out["weight"]
    assert out["reads"] == len(world.calls)


def test_the_cold_start_is_spread_under_its_weight_and_resumed(tmp_path):
    world = World()
    one = cd.weight(run.FOUR_H_SERVED + 1)
    first = _run(tmp_path, world, T0, cold_weight=2 * one)
    assert first["history_weight"] <= 2 * one and len(first["cold"]) == 2
    pending = {x for x in first["pending"]}
    assert pending
    nev = [x for x in _lines(tmp_path, "market", T0) if x["state"] == rs.NOT_EVALUABLE or
           not x["countermove_evaluable"]]
    assert nev and all(run.NOT_READ in (x["reason"] or "") for x in nev)
    second = _run(tmp_path, world, T0 + H4, cold_weight=2 * one)
    assert second["history_weight"] <= 2 * one and second["cold"]
    third = _run(tmp_path, world, T0 + 2 * H4, cold_weight=2 * one)
    fourth = _run(tmp_path, world, T0 + 3 * H4, cold_weight=2 * one)
    assert fourth["pending"] == [] and fourth["history_weight"] == 0, (third, fourth)
    # in its steady state, a close reads tails only: no series of more than a few candles
    snaps = [c["req"] for c in world.calls[-fourth["reads"]:] if c["type"] == "candleSnapshot"]
    assert all((q["endTime"] - q["startTime"]) // cd.INTERVAL_MS[q["interval"]] <= 8 for q in snaps), snaps


def test_the_run_reads_within_the_background_ceiling():
    assert "rdt-swing" in cd.BACKGROUND
    assert "rdt-swing" in (ROOT / "scripts/machine/rdt_swing.py").read_text()


def test_the_ceiling_is_learnt_without_the_execution_package(tmp_path):
    code = ("import sys, openinterests.market.candles as cd; "
            f"assert cd.background_share({str(tmp_path)!r}, 0.0) == cd.BACKGROUND_SHARE['mainnet'][0]; "
            "print(sorted(m for m in sys.modules if m.startswith('openinterests.execution')))")
    env = dict(os.environ, PYTHONPATH=str(ROOT / "src"), OI_NETWORK="mainnet")
    got = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env=env, check=True).stdout
    assert got.strip() == "[]"


def test_the_daily_history_is_the_facts_pass_longest():
    from openinterests.market import markets_facts as mf
    assert run.DAILY_DAYS == mf.LONG_DAYS


# -- no order, no account --------------------------------------------------------------------------------------------

FORBIDDEN = ("openinterests.orders", "openinterests.account", "openinterests.execution", "openinterests.app",
             "openinterests.notify")


def test_a_whole_run_loads_no_order_account_execution_or_page_module(tmp_path):
    """The service's script, run on a close with a fake Hyperliquid, in its own process: what it has loaded at the end."""
    code = f"""
import json, sys
sys.path.insert(0, {str(ROOT)!r})
from tests.test_rdt_swing_run import World, _capture, Counting, T0
sys.argv = ["rdt_swing.py", "--close", str(T0)]
_capture({str(tmp_path)!r}, T0 + 120000)
import importlib.util
spec = importlib.util.spec_from_file_location("rdt_swing_script", {str(ROOT / 'scripts/machine/rdt_swing.py')!r})
mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
code = mod.main(environ={{"OI_MOMENTUM_DIR": {str(tmp_path)!r}}}, post=World(), pacer=Counting(),
                clock=lambda: (T0 + 300000) / 1000)
print(json.dumps({{"code": code, "modules": sorted(sys.modules)}}))
"""
    env = dict(os.environ, PYTHONPATH=str(ROOT / "src"))
    got = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env=env, check=True)
    out = json.loads(got.stdout.strip().splitlines()[-1])
    assert out["code"] == 0
    assert [m for m in out["modules"] if m.startswith(FORBIDDEN) or "journal" in m or "portfolio" in m] == []
    assert _lines(tmp_path, "market", T0)


def test_the_service_reaches_no_order_account_execution_or_page_module():
    """Statically too: every module its script's imports can reach, inside functions included (`service_modules`)."""
    pinned = json.loads((ROOT / "tests/service_modules.json").read_text())["openinterests-rdt-swing.service"]
    assert pinned["scripts"] == ["scripts/machine/rdt_swing.py"]
    bad = [m for m in pinned["modules"] if m.split("/")[0] in ("orders", "account", "execution", "app", "notify")]
    assert bad == []


def test_the_run_reads_no_account_file(tmp_path, world, monkeypatch):
    """Nothing under an account's folder, a journal, a portfolio or the approval's registers is opened."""
    opened = []
    real = Path.open

    def spy(self, *a, **k):
        opened.append(str(self))
        return real(self, *a, **k)
    monkeypatch.setattr(Path, "open", spy)
    real_gz = gzip.open
    monkeypatch.setattr(gzip, "open", lambda p, *a, **k: (opened.append(str(p)), real_gz(p, *a, **k))[1])
    _run(tmp_path, world, T0)
    assert opened and not [p for p in opened if any(w in p for w in ("accounts", "journal", "portfolio", "approval",
                                                                     "testnet/", "mainnet/"))]


# -- the effective publication -----------------------------------------------------------------------------------------

def test_an_admitted_signal_is_published_once_after_its_line_is_written(tmp_path):
    from tests.test_rdt_swing_measure import _candidate, _markets
    lines = rs.measure_close("Crypto", [], [_candidate()], _markets(), RULES, T0, replay=False)
    sig = [x for x in lines if x["kind"] == "signal"]
    assert sig and sig[0]["published_from"] == "awaited"
    registry.append(tmp_path, lines)
    after = T0 + 7 * 60_000
    assert run._publish(tmp_path, RULES, lines, registry.read(tmp_path, "rdt-swing"), lambda: after / 1000) == 1
    pub = [x for x in registry.read(tmp_path, "rdt-swing") if x.get("event") == "published"]
    assert [x["published_ms"] for x in pub] == [after]
    assert run._publish(tmp_path, RULES, lines, registry.read(tmp_path, "rdt-swing"), lambda: after / 1000 + 60) == 0


# -- the units -----------------------------------------------------------------------------------------------------------

def test_the_unit_runs_after_each_4h_close_holds_no_key_and_alerts():
    unit = (ROOT / "deploy/openinterests-rdt-swing.service").read_text()
    timer = (ROOT / "deploy/openinterests-rdt-swing.timer").read_text()
    assert "OnCalendar=*-*-* 00/4:05:00 UTC" in timer and "Persistent=false" in timer
    assert "ExecStart=/root/openinterests/.venv/bin/python /root/openinterests/scripts/machine/rdt_swing.py" in unit
    assert "EnvironmentFile" not in unit and "OnFailure=openinterests-alert@%n.service" in unit
    assert "Environment=OI_NETWORK=testnet" in unit
    from deploy.mainnet import units  # the Mainnet rendering classifies it: Testnet first
    assert "openinterests-rdt-swing.service" in units.LEFT_OUT and "openinterests-rdt-swing.timer" in units.LEFT_OUT
    installer = (ROOT / "deploy/install-strategies-engine.sh").read_text()
    assert "openinterests-rdt-swing.timer" in installer


# -- the kept series, two writers ----------------------------------------------------------------------------------------

def test_two_writers_of_a_kept_series_never_share_a_temporary_file(tmp_path, monkeypatch):
    names = []
    real = gzip.open
    monkeypatch.setattr(kc.gzip, "open", lambda p, *a, **k: (names.append(Path(p).name), real(p, *a, **k))[1])
    row = {"t": T0, "o": D(1), "h": D(1), "l": D(1), "c": D(1), "v": D(1)}
    for pid in (101, 202):
        monkeypatch.setattr(kc.os, "getpid", lambda pid=pid: pid)
        kc._save(tmp_path, "BTC", "1h", [row], T0)
    assert len(set(names)) == 2 and all(n.endswith(".tmp") for n in names)
    assert kc._load(tmp_path, "BTC", "1h")["rows"] == [row]


# -- the assets, when their reference allows plans ---------------------------------------------------------------------

def test_when_plans_are_allowed_each_asset_is_judged_and_an_illiquid_one_reads_no_candle(tmp_path, monkeypatch):
    """Every reference forced « up », its countermove alive: each asset of its universe gets its selection line; one
    under the liquidity floor (DOGE, 1 M$) is left out at its first box without one of its candles read."""
    real = rs.market

    def up(daily, four_h, rules, instant_ms, *, mode, reference, prior=None):
        m = real(daily, four_h, rules, instant_ms, mode=mode, reference=reference, prior=prior)
        m.update(state=rs.UP, countermove_evaluable=True, plans_allowed=True,
                 countermove={"kind": "pullback", "s": 1, "start_ms": instant_ms - 4 * H4,
                              "start_candle_ms": instant_ms - 10 * H4, "turn_ms": None, "ended_ms": None})
        return m
    monkeypatch.setattr(rs, "market", up)
    world = World()
    out = _run(tmp_path, world, T0)
    sel = {x["coin"]: x for x in _lines(tmp_path, "selection", T0)}
    assert set(sel) == {"BTC", "ETH", "DOGE", "xyz:SP500", "xyz:NVDA", "xyz:GOLD"}, out
    doge = sel["DOGE"]
    assert (doge["status"], doge["box"]) == (rs.LEFT_OUT, "liquid") and doge["universe"] == "Crypto"
    assert not [c for c in world.calls if c["type"] == "candleSnapshot" and c["req"]["coin"] == "DOGE"]
    eth = sel["ETH"]
    judged = eth.get("levelled", {}).get("selection", eth)["boxes"]
    assert [b["box"] for b in judged][:2] == ["liquid", "history"] and judged[0]["result"] == rs.PASS
    assert out["status"] == "written"


# -- the fresh review's findings (each a test before its fix) ---------------------------------------------------------

def test_an_armed_plan_closed_beyond_I_is_cancelled_when_its_reference_is_not_evaluable(tmp_path):
    """rev. 5, M5-5: each reason judged with what it reads — the reference's market missing suspends the reasons that
    read it, never « closed beyond I », which reads the asset's own 4h close."""
    r = rs.Rules(RULES)
    plan = dict(r.identity(mode=rs.RS, kind="plan", instant_ms=T0 - H4, setup_id="compression"), coin="ETH",
                side="long", s=1, status="planned", N="100", E="101", P="97", C="110", I="1000000", universe="Crypto")
    registry.append(tmp_path, [plan])
    _run(tmp_path, World(broken=("BTC",)), T0)
    btc = [x for x in _lines(tmp_path, "market", T0) if x["reference"] == "BTC" and x["mode"] == rs.RS]
    assert btc and btc[0]["state"] == rs.NOT_EVALUABLE
    got = [(x["kind"], x["status"], x["reason"]) for x in _lines(tmp_path, close=T0)
           if x.get("coin") == "ETH" and x["kind"] in ("plan", "cancel")]
    assert got == [("cancel", "cancelled", "closed_beyond_invalidation")]


def test_a_signal_is_judged_on_the_plan_of_the_close_before_only():
    """03 M3: N(t) judges the close t + 1 « et elle seule »; M6: « N calculé à la clôture précédente ». A plan armed
    two closes ago, through a close that could not verify it, arms no signal now — it still holds its frozen I."""
    r = rs.Rules(RULES)
    now = dict(r.identity(mode=rs.RS, kind="plan", instant_ms=T0, setup_id="compression"), coin="ETH", status="planned")
    fresh = dict(now, close_ms=T0 - H4, N="100", E="101")
    stale = dict(now, close_ms=T0 - 2 * H4, N="100", E="101")
    assert run._signal_plan(fresh, now, T0) is fresh
    assert run._signal_plan(stale, now, T0)["status"] == "not_armed"
    assert run._signal_plan(None, now, T0)["status"] == "not_armed"


@pytest.mark.parametrize("shape", [{"unread": ("xyz",)}, {"invalid": ("xyz:NVDA",)}, {"categories": False}])
def test_a_market_the_capture_could_not_read_is_never_taken_for_gone(tmp_path, shape):
    """A DEX unread, a context invalid, the types unread: missing data, never « market unavailable » — the armed plan
    is not cancelled for it (03 « Donnée manquante »)."""
    r = rs.Rules(RULES)
    plan = dict(r.identity(mode=rs.RS, kind="plan", instant_ms=T0 - H4, setup_id="compression"), coin="xyz:NVDA",
                side="long", s=1, status="planned", N="100", E="101", P="97", C="110", I="97.01", universe="Stocks")
    registry.append(tmp_path, [plan])
    out = _run(tmp_path, World(), T0, **shape)
    assert out["status"] == "written"
    assert [x for x in _lines(tmp_path, "cancel", T0) if x["reason"] == "market_unavailable"] == []
    assert run._armed(registry.read(tmp_path, "rdt-swing"), T0 + H4).get("xyz:NVDA") is not None


def test_a_gone_market_s_trade_is_followed_on_its_hours_kept_never_read_again(tmp_path):
    """A market gone from the capture (its DEX read, it absent): its last hours kept serve its trade's end — never a
    read that would answer nothing and empty them."""
    from tests.test_rdt_swing_measure import _candidate, _markets
    registry.append(tmp_path, rs.measure_close("Crypto", [], [_candidate(coin="SOL", t=T0 - H4)], _markets(),
                                               RULES, T0 - H4, replay=True))
    assert [x["coin"] for x in _lines(tmp_path, "signal")] == ["SOL"]
    #: VERSION 1 NAMES ITS COSTS (re-pinned): the signal's fee and slippage are figures, never « not evaluable »
    costs = _lines(tmp_path, "signal")[0]["costs"]
    assert costs["fee_rate"] is not None and costs["entry_slip"] is not None and costs["reason"] is None
    hours = [dict(k, t=T0 - 8 * H + i * H) for i, k in enumerate(_markets()["SOL"]["hourly"])]
    kc._save(tmp_path, "SOL", "1h", hours, T0)
    world = World()
    _run(tmp_path, world, T0)
    assert not [c for c in world.calls if (c.get("req") or {}).get("coin") == "SOL"]          # its funding, history, is read
    assert len(kc._load(tmp_path, "SOL", "1h")["rows"]) == len(hours)
    ends = [x for x in _lines(tmp_path, close=T0) if x.get("coin") == "SOL" and x["kind"] in ("unfilled", "end", "step")]
    assert ends, "the gone market's trade is followed"
