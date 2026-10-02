"""One scan end to end on synthetic Hyperliquid and CoinGecko answers —
mandate §1–§4, §3bis. Written before the orchestration.

COINA's Daily series is built so that it passes every Daily filter (RSI
74.4, ADX 24.1, +16.4 % over seven days, a clean breakout); LOWV sits
under the liquidity floor; BTC and ETH drift slowly and serve as
comparators. Each case below changes one input and names the expected
exclusion; the reads made are checked, not only the verdicts.
"""
from __future__ import annotations

import json
import math
from decimal import Decimal as D

import pytest

from openinterests.research.momentum_breakout import capture, run

DAY = 86_400_000
T0 = 300 * DAY + 3 * 60_000           # 3 minutes after the 300th UTC midnight


def series(drift, amp, last, jump, n=300):
    cs, c = [], D("1.00")
    for i in range(n - 1 - len(last)):
        m = D(str(round(1 + drift + amp * math.sin(i * 1.7) * math.cos(i * 0.37), 6)))
        o, c = c, (c * m).quantize(D("0.0001"))
        w = D(str(round(0.006 + 0.004 * abs(math.sin(i)), 6)))
        cs.append((o, (max(o, c) * (1 + w)).quantize(D("0.0001")),
                   (min(o, c) * (1 - w)).quantize(D("0.0001")), c, D("100")))
    for m in last:
        o, c = c, (c * D(str(m))).quantize(D("0.0001"))
        cs.append((o, (max(o, c) * D("1.008")).quantize(D("0.0001")),
                   (min(o, c) * D("0.992")).quantize(D("0.0001")), c, D("100")))
    o, c = c, (c * D(str(jump))).quantize(D("0.0001"))
    cs.append((o, (c * D("1.01")).quantize(D("0.0001")), (o * D("0.995")).quantize(D("0.0001")),
               c, D("300")))
    return {i * DAY: k for i, k in enumerate(cs)}


SERIES = {
    "COINA": series(0.003, 0.04, (1.0, 0.97, 1.02, 1.02, 0.98, 1.02, 1.03), 1.12),
    "BTC": series(0.0005, 0.01, (1.0,) * 7, 1.01),
    "ETH": series(0.0005, 0.012, (1.0,) * 7, 1.005),
}


def ctx_row(name, ntl, oi="1061", funding="0.00004"):
    return {"name": name}, {"openInterest": oi, "markPx": "3.0", "oraclePx": "3.0",
                            "funding": funding, "dayNtlVlm": ntl}


class World:
    """Hyperliquid with its first market and, when asked, a deployer's market
    `xyz`. Rules v2: no market cap, no CoinGecko."""

    def __init__(self, *, xyz=False, unreadable=(), **over):
        self.rows = {"first": [ctx_row("COINA", "41200000", **over.get("coina", {})),
                               ctx_row("LOWV", "4000000"),
                               ctx_row("BTC", "2000000000"), ctx_row("ETH", "900000000")]}
        if xyz:
            self.rows["xyz"] = [ctx_row("xyz:COINA", "16000000"), ctx_row("xyz:THIN", "900000")]
        self.unreadable = set(unreadable)
        self.series = dict(SERIES)
        self.reads = []

    def post(self, body):
        if body["type"] == "perpDexs":
            return [None] + [{"name": m} for m in self.rows if m != "first"]
        if body["type"] == "metaAndAssetCtxs":
            market = body.get("dex", "first")
            self.reads.append(("contexts", market))
            if market in self.unreadable:
                raise OSError("down")
            rows = self.rows[market]
            return [{"universe": [dict(u, szDecimals=2) for u, _ in rows]}, [c for _, c in rows]]
        req = body["req"]
        self.reads.append((req["coin"], req["interval"]))
        step = {"1d": DAY, "15m": 900_000, "1m": 60_000}[req["interval"]]
        out = []
        base = req["coin"].split(":")[-1]
        for day, (o, h, l, c, v) in self.series.get(base, {}).items():
            if req["interval"] == "1d":
                spans = [(day, o, h, l, c, v)]
            else:                                       # two intraday candles at the close
                spans = [(day, c, c, c, c, v / 2), (day + step, c, c, c, c, v / 2)]
            for t, o2, h2, l2, c2, v2 in spans:
                if req["startTime"] <= t <= req["endTime"]:
                    out.append({"t": t, "T": t + step - 1, "s": req["coin"], "i": req["interval"],
                                "o": str(o2), "h": str(h2), "l": str(l2), "c": str(c2),
                                "v": str(v2), "n": 1})
        return out


def clock_at(t_ms):
    return lambda: t_ms / 1000


def scan_in(tmp_path, world, *, d3=True, session="london", issue_plans=False):
    if d3:
        d3_capture(tmp_path)
    return run.run_scan(session, root=tmp_path, post=world.post, clock=clock_at(T0),
                        sleep=lambda s: None, wait_daily_s=0, issue_plans=issue_plans)


def d3_capture(tmp_path):
    """The product's capture at t − 72 h: COINA's open interest was 1 000,
    on both markets."""
    row = {"openInterest": "1000", "markPx": "2", "oraclePx": "2", "funding": "0",
           "dayNtlVlm": "1"}

    def post(body):
        if body["type"] == "perpDexs":
            return [None, {"name": "xyz"}]
        name = "xyz:COINA" if body.get("dex") == "xyz" else "COINA"
        return [{"universe": [{"name": name}]}, [dict(row)]]
    capture.append(tmp_path, capture.read(post=post, clock=clock_at(T0 - 3 * DAY + 60_000)))


def test_the_series_passes_every_daily_filter_and_coina_is_ranked_first(tmp_path):
    record = scan_in(tmp_path, World())
    assert [c["coin"] for c in record["candidates"]] == ["COINA"]
    top = record["candidates"][0]
    assert top["state"] == "plan" and top["rank"] == 1
    assert top["score"]["relative_volume_estimate"]["kind"] == "estimate"
    assert record["excluded"]["LOWV"] == "24 h volume ≤ $5 M"
    assert record["plans_issued"] == 0


def test_the_scan_is_recorded_with_its_counts(tmp_path):
    record = scan_in(tmp_path, World())
    saved = json.loads((tmp_path / "scans" / f"scan-{record['scan_id']}.json").read_text())
    assert saved["decision_ms"] == T0
    assert sum(saved["counts"].values()) == len(saved["excluded"])
    assert saved["universe"] == 4


def test_nothing_is_read_for_an_instrument_under_the_liquidity_floor(tmp_path):
    world = World()
    scan_in(tmp_path, world)
    assert not [r for r in world.reads if r[0] == "LOWV"]


def test_intraday_candles_are_read_only_for_instruments_that_passed_everything_else(tmp_path):
    world = World()
    scan_in(tmp_path, world)
    intraday = {r for r in world.reads if r[1] in ("1m", "15m")}
    assert intraday == {("COINA", "1m"), ("COINA", "15m")}


def test_without_a_capture_at_t_minus_72h_the_history_is_missing(tmp_path):
    record = scan_in(tmp_path, World(), d3=False)
    assert record["excluded"]["COINA"] == "Hyperliquid open-interest history missing"


def test_a_contract_of_another_market_is_judged_like_any_other(tmp_path):
    """Rules v2: every Hyperliquid market; the identity keeps its market."""
    record = scan_in(tmp_path, World(xyz=True))
    coins = {c["coin"]: c for c in record["candidates"]}
    assert "xyz:COINA" in coins and coins["xyz:COINA"]["market"] == "xyz"
    assert coins["COINA"]["market"] == "first"
    assert record["excluded"]["xyz:THIN"] == "24 h volume ≤ $5 M"
    assert record["reads"]["markets"] == ["first", "xyz"]


def test_no_market_cap_is_read_and_none_excludes(tmp_path):
    world = World()
    record = scan_in(tmp_path, world)
    assert "COINA" in {c["coin"] for c in record["candidates"]}
    assert not any("market cap" in r or "identity" in r for r in record["excluded"].values())
    assert record["rules_version"] == 2


def test_an_unreadable_market_is_named_and_its_contracts_not_judged(tmp_path):
    record = scan_in(tmp_path, World(xyz=True, unreadable=("xyz",)))
    assert record["reads"]["unread_markets"] == ["xyz"]
    assert "xyz:COINA" not in record["excluded"] and "xyz:COINA" not in {
        c["coin"] for c in record["candidates"]}


def test_funding_extreme_is_named(tmp_path):
    record = scan_in(tmp_path, World(coina={"funding": "0.0002"}))
    assert record["excluded"]["COINA"] == "funding extreme"


def test_a_missing_daily_candle_is_not_served(tmp_path):
    world = World()
    last = max(world.series["COINA"])
    world.series["COINA"] = {t: k for t, k in world.series["COINA"].items() if t != last}
    record = scan_in(tmp_path, world)
    assert record["excluded"]["COINA"] == "daily candle not served"


# The entry point.

import importlib.util  # noqa: E402
from pathlib import Path  # noqa: E402

_SPEC = importlib.util.spec_from_file_location(
    "momentum_scan_script",
    Path(__file__).resolve().parents[1] / "scripts" / "machine" / "momentum_scan.py")
script = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(script)


def test_the_entry_point_refuses_an_unknown_session(tmp_path):
    env = {"OI_MOMENTUM_DIR": str(tmp_path)}
    assert script.main(["tokyo"], env) == 2


def test_the_entry_point_needs_no_key_and_runs_next_to_none(tmp_path):
    for key in ("HL_PRIVATE_KEY", "COINGECKO_API_KEY"):
        assert script.main(["london"], {"OI_MOMENTUM_DIR": str(tmp_path), key: "x"}) == 2


def test_the_entry_point_records_a_scan_and_never_prints_the_key(tmp_path, capsys):
    world = World()
    env = {"OI_MOMENTUM_DIR": str(tmp_path)}
    rc = script.main(["london"], env, post=world.post,
                     clock=clock_at(T0), sleep=lambda s: None)
    out = capsys.readouterr()
    assert rc == 0 and "candidate(s) of 4" in out.out
    assert "secret-demo-key" not in out.out + out.err
    assert list((tmp_path / "scans").glob("scan-london-*.json"))


def test_after_a_scan_the_pages_are_rendered_into_the_site(tmp_path):
    world, site = World(), tmp_path / "site"
    env = {"OI_MOMENTUM_DIR": str(tmp_path), "OI_PAPER_SITE": str(site)}
    assert script.main(["london"], env, post=world.post,
                       clock=clock_at(T0), sleep=lambda s: None) == 0
    assert "COINA" in (site / "screener.html").read_text()
    assert (site / "strategy.html").exists()


def test_render_only_needs_no_key_and_reads_nothing(tmp_path):
    site = tmp_path / "site"
    env = {"OI_MOMENTUM_DIR": str(tmp_path), "OI_PAPER_SITE": str(site)}
    assert script.main(["--render"], env, clock=clock_at(T0)) == 0
    assert "No scan yet" in (site / "screener.html").read_text()



# Plans, only when switched on (mandate §11: none before the follow works).

def last_close(coin):
    return str(SERIES[coin][max(SERIES[coin])][3])


def near_low(coin):
    """A mark 5 % above the breakout candle's low: the stop fits within 10 %.
    (At the close of a +12 % candle it would not: the plan is rejected.)"""
    return str((SERIES[coin][max(SERIES[coin])][2] * D("1.05")).quantize(D("0.0001")))


def test_no_plan_is_issued_unless_switched_on(tmp_path):
    from openinterests.research.momentum_breakout import record as rec
    rec.write_capital(tmp_path, "10000", at_ms=T0 - DAY)
    record = scan_in(tmp_path, World())
    assert record["plans_issued"] == 0 and rec.Store(tmp_path).all() == []


def follow_alive(tmp_path):
    from openinterests.research.momentum_breakout import record as rec
    rec.write_heartbeat(tmp_path, at_ms=T0 - 2_000, connected=True, followed=0)


def test_switched_on_without_a_running_follow_no_plan_can_be_issued(tmp_path):
    from openinterests.research.momentum_breakout import record as rec
    rec.write_capital(tmp_path, "10000", at_ms=T0 - DAY)
    world = World()
    world.rows["first"][0][1]["markPx"] = near_low("COINA")
    record = scan_in(tmp_path, world, issue_plans=True)
    assert record["withheld"] == {"COINA": "reference follow not running"}
    assert record["plans_issued"] == 0 and rec.Store(tmp_path).all() == []
    assert not [r for r in world.reads if r == ("meta",)]


def test_switched_on_the_best_candidate_becomes_a_conforming_fiche(tmp_path):
    from openinterests.research.momentum_breakout import record as rec
    rec.write_capital(tmp_path, "10000", at_ms=T0 - DAY)
    follow_alive(tmp_path)
    world = World()
    world.rows["first"][0][1]["markPx"] = near_low("COINA")
    d3_capture(tmp_path)
    record = run.run_scan("london", root=tmp_path,
                          post=world.post, clock=clock_at(T0),
                          sleep=lambda s: None, wait_daily_s=0, issue_plans=True)
    [fiche] = rec.Store(tmp_path).all()
    assert record["plans"] == [fiche["plan_id"]] and rec.validate(fiche) == []
    assert fiche["entry"]["price"] == near_low("COINA")
    assert fiche["identity"] == {"market": "first", "contract": "COINA"}
    assert fiche["version"] == 2
    # indicative levels from the contract's whole Daily history (Vincent, 2026-10-01)
    levels = fiche["levels"]
    assert levels["source"] == "Hyperliquid Daily candles" and levels["history_days"] > 50
    assert any(x["kind"] == "Hyperliquid all-time high" for x in levels["observed"])


def test_at_the_close_of_a_twelve_percent_candle_the_stop_is_beyond_ten_percent(tmp_path):
    from openinterests.research.momentum_breakout import record as rec
    rec.write_capital(tmp_path, "10000", at_ms=T0 - DAY)
    follow_alive(tmp_path)
    world = World()
    world.rows["first"][0][1]["markPx"] = last_close("COINA")
    record = scan_in(tmp_path, world, issue_plans=True)
    assert record["withheld"] == {"COINA": "stop beyond 10 %"}


def test_switched_on_without_capital_the_plan_is_withheld_with_its_reason(tmp_path):
    follow_alive(tmp_path)
    world = World()
    world.rows["first"][0][1]["markPx"] = near_low("COINA")
    record = scan_in(tmp_path, world, issue_plans=True)
    assert record["withheld"] == {"COINA": "no reference capital"}


def d1_capture(tmp_path, *, oi="1200"):
    """The product's capture at t − 24 h: COINA's open interest then."""
    row = {"openInterest": oi, "markPx": "2", "oraclePx": "2", "funding": "0",
           "dayNtlVlm": "1"}

    def post(body):
        if body["type"] == "perpDexs":
            return [None]
        return [{"universe": [{"name": "COINA"}]}, [dict(row)]]
    capture.append(tmp_path, capture.read(post=post, clock=clock_at(T0 - DAY + 60_000)))


def test_the_24_hour_open_interest_is_recorded_for_display_only(tmp_path):
    """Vincent, 2026-10-01: Δ OI 24 h read from the captures, recorded on each
    candidate; the score and the ranking do not see it."""
    without = scan_in(tmp_path / "a", World())["candidates"][0]
    assert without["oi_d1"] is None
    d1_capture(tmp_path / "b")
    top = scan_in(tmp_path / "b", World())["candidates"][0]
    assert top["oi_d1"] == D("1200")
    assert top["oi_d1_at_ms"] == T0 - DAY + 60_000
    assert top["score"] == without["score"] and top["rank"] == without["rank"]


def test_the_outperformance_gaps_over_the_retained_comparator_are_recorded(tmp_path):
    top = scan_in(tmp_path, World())["candidates"][0]
    g24, g7 = top["outperformance"]
    assert g24 > 0 and g7 > 0


def test_a_long_scan_judges_the_follow_when_it_issues_not_when_it_started(tmp_path):
    """The detection's defect of 2026-10-02 (VPS, 14:22 UTC), in the scan: the
    follow is judged when the plans are issued, not at the first read."""
    from openinterests.research.momentum_breakout import record as rec
    rec.write_capital(tmp_path, "10000", at_ms=T0 - DAY)
    now = [T0]
    world = World()
    world.rows["first"][0][1]["markPx"] = near_low("COINA")
    post0 = world.post

    def post(body):
        if body["type"] == "candleSnapshot":
            now[0] = T0 + 140_000
        return post0(body)

    d3_capture(tmp_path)
    rec.write_heartbeat(tmp_path, at_ms=T0 + 140_000, connected=True, followed=0)
    record = run.run_scan("london", root=tmp_path, post=post, clock=lambda: now[0] / 1000,
                          sleep=lambda s: None, wait_daily_s=0, issue_plans=True)
    assert record["withheld"] == {} and record["plans_issued"] == 1
