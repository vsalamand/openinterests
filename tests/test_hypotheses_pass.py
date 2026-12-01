"""THE BREAK / BOUNCE ENGINE ON THE MACHINE (`ideas/hypotheses_pass.py`; framing
`openinterests-reviews/81-trading-intelligence/DECISIONS-2026-11-30.md`, « Construction »: the scheduler, the server's
control and the registry; `SPEC-HYPOTHESES.md` §4, « Mémoire minimale »; `O56-O58.md`, O59).

The built series of the engine's own tests (`tests/test_hypotheses.py`: a range broken at candle 176, a Ready at its
close, zone 124 to 126.75 above a stop at 118.49, its position filled in the next 4h block), served through the product's kept series by a fake venue, so
that what the pass writes is compared with what the engine returns for the same candles.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from decimal import Decimal as D
from pathlib import Path

import pytest

from openinterests.ideas import hypotheses as hx
from openinterests.ideas import hypotheses_pass as hp
from openinterests.ideas import registry
from openinterests.market import candles as cd
from openinterests.market import market_reading as mr
from tests.test_hypotheses import (FORBIDDEN, LEAD, ROOM, RULES, T0, _hours, _run, ctx, series, upto)

H, H4, DAY = hx.H, hx.H4, hx.DAY
K4 = series(ROOM)
CONFIRM = T0 + 178 * H4                  # the close of candle 177, the one after the Ready's (176's)


def close_of(i: int) -> int:
    return T0 + i * H4 + H4


def daily_series():
    """Days of range 10 around 100 (the engine's tests' Daily ATR of exactly 10), from long before the series on."""
    first = (T0 - 1_000 * DAY) // DAY * DAY
    return [{"t": first + i * DAY, "o": D(100), "h": D(105), "l": D(95), "c": D(100), "v": D(1)}
            for i in range(1_100)]


class Venue:
    """Hyperliquid's candles for the market TEST as `candles.read` serves them: closed by the request's end."""

    def __init__(self, hourly=(), fail=False):
        self.series = {"4h": K4, "1h": list(hourly), "1d": daily_series()}
        self.fail, self.calls = fail, []

    def __call__(self, coin, interval, start, now, pacer=None, **_k):
        self.calls.append((coin, interval))
        if self.fail or coin != "TEST":
            raise cd.Unavailable(f"candleSnapshot: {coin} not served")
        step = cd.INTERVAL_MS[interval]
        return [dict(x) for x in self.series[interval] if x["t"] >= start // step * step and x["t"] + step <= now]


def capture_now(universe="crypto"):
    return {"t_ms": 0, "ctx": {"TEST": ["1000", "124", "124", "0.00001", "90000000"]}, "sizes": {"TEST": 2},
            "fees": {}, "categories": {"TEST": universe}}


def run_pass(root, closes, venue, *, universe="crypto", now=lambda c: c + H):
    docs = []
    for i in closes:
        docs.append(hp.four_hour_pass(root, close_ms=close_of(i), now_ms=now(close_of(i)), read=venue,
                                      capture_now=capture_now(universe), rules=RULES,
                                      context_of=lambda coin, f, ref: ctx("up", universe=f["type"])))
    return docs


HOURS = _hours(T0 + 177 * H4, 4)


# -- the 4h pass ----------------------------------------------------------------------------------------------------

def test_the_4h_pass_writes_the_engines_lines_once_and_the_views_the_home_reads(tmp_path):
    docs = run_pass(tmp_path, range(160, 178), Venue(HOURS))
    want, _ = _run(K4, range(160, 178), hourly=HOURS, context=ctx("up", universe="Crypto"))
    got = registry.read(tmp_path, hx.SYSTEM)
    assert [x["id"] for x in got] == [x["id"] for x in want]
    assert [dict(x, schema=None) for x in got] == [dict(json.loads(json.dumps(x, default=str)), schema=None)
                                                   for x in want]
    ready = next(x for x in got if x["event"] == hx.CONFIRMED)
    doc = json.loads((tmp_path / hp.VIEWS).read_text())
    #: THE HOME'S CONTRACT (`ideas/home_ideas.py`): the close judged, its publication, one view per market
    assert (doc["system_id"], doc["version"], doc["close_ms"], doc["at_ms"]) == ("break-bounce", 1, CONFIRM,
                                                                              CONFIRM + H)
    [v] = doc["views"]
    assert (v["coin"], v["identity"], v["state"], v["publishable"]) == ("TEST", ready["hypothesis"], hx.READY, True)
    assert (v["plan"]["close"], v["plan"]["worst"], v["execution"]["state"]) == ("124.0000", "126.75", hx.EXECUTABLE)
    assert isinstance(v["level"], str) and isinstance(v["distance_atr_daily"], str)   # Decimals as strings
    assert docs[-1]["judged"] == 1 and docs[-1]["not_read"] == {} and docs[-1]["errors"] == {}
    assert hp.VIEWS == "hypotheses/break-bounce-views.json"


def test_a_close_judged_again_writes_nothing_at_its_first_publication_instant(tmp_path):
    run_pass(tmp_path, range(160, 178), Venue(HOURS))
    before = (tmp_path / "system-registry" / "break-bounce.jsonl").read_bytes()
    doc = run_pass(tmp_path, [177], Venue(HOURS), now=lambda c: c + 3 * H)[0]       # a retry, two hours later
    assert (tmp_path / "system-registry" / "break-bounce.jsonl").read_bytes() == before
    assert doc["at_ms"] == CONFIRM + H


def test_each_closes_selection_is_kept_once_retained_per_market_and_shown_on_the_home(tmp_path):
    """O71 (Vincent, 2026-11-30, night): the hypothesis RETAINED for its market at a close (`hypotheses.view`) and those
    SHOWN ON THE HOME (`hypotheses.home`: every Ready, the first five Watching) are kept apart, one line a close, never
    twice — the views file, rewritten at each close, cannot say them afterwards."""
    run_pass(tmp_path, range(170, 178), Venue(HOURS))
    run_pass(tmp_path, [177], Venue(HOURS), now=lambda c: c + 2 * H)
    kept = hp.selections(tmp_path)
    assert [x["close_ms"] for x in kept] == [close_of(i) for i in range(170, 178)]
    ready = next(x for x in registry.read(tmp_path, hx.SYSTEM) if x["event"] == hx.CONFIRMED)
    assert kept[-1] == {"close_ms": close_of(177), "retained": [["TEST", ready["hypothesis"], hx.READY, True]],
                        "on_home": [ready["hypothesis"]]}


def test_retained_never_implies_shown_on_the_home():
    """O71: a market's retained hypothesis is shown on the Home only when the engine's Home selection takes it — a
    held universe's never, a sixth Watching never."""
    F = hx.FAVORABLE
    views = [{"coin": f"W{i}", "identity": f"W{i}:long:bounce:1", "state": hx.WATCHING, "elements": {"a": F},
              "distance_atr_daily": D(i), "publishable": True} for i in range(7)]
    views += [{"coin": "R", "identity": "R:long:break:1", "state": hx.READY, "elements": {}, "distance_atr_daily": D(9),
               "publishable": True},
              {"coin": "STOCK", "identity": "STOCK:long:break:1", "state": hx.READY, "elements": {},
               "distance_atr_daily": D(0), "publishable": False}]
    line = hp.selection_line(5, views, RULES)
    assert [x[1] for x in line["retained"]] == [v["identity"] for v in views]
    assert line["on_home"] == ["R:long:break:1"] + [f"W{i}:long:bounce:1" for i in range(5)]


def test_stocks_and_indices_are_judged_to_the_registry_and_never_published(tmp_path):
    run_pass(tmp_path, range(160, 178), Venue(HOURS), universe="stocks")
    assert any(x["event"] == hx.CONFIRMED for x in registry.read(tmp_path, hx.SYSTEM))
    [v] = json.loads((tmp_path / hp.VIEWS).read_text())["views"]
    assert v["publishable"] is False and "session rule pending" in v["held"]


def test_a_market_whose_candles_cannot_be_read_is_said_not_read_never_given_a_view(tmp_path):
    doc = run_pass(tmp_path, [177], Venue(fail=True))[0]
    assert doc["views"] == [] and doc["not_read"]["TEST"].startswith("candles not read")
    assert registry.read(tmp_path, hx.SYSTEM) == []


def test_a_market_without_its_size_decimals_has_no_price_grid_and_is_not_judged(tmp_path):
    doc = hp.four_hour_pass(tmp_path, close_ms=close_of(177), now_ms=close_of(177) + H, read=Venue(HOURS),
                            capture_now=dict(capture_now(), sizes={}), rules=RULES,
                            context_of=lambda coin, f, ref: ctx("up", universe=f["type"]))
    assert doc["not_read"] == {"TEST": "size decimals not read in the capture"} and doc["views"] == []


def test_the_judged_markets_are_the_liquid_ones_and_every_market_with_a_living_hypothesis():
    capture = {"ctx": {"BIG": ["1", "1", "1", "0", "6000000"], "SMALL": ["1", "1", "1", "0", "100"],
                       "NONE": ["1", "1", "1", "0", None]}}
    born = {"kind": hx.KIND, "event": hx.BORN, "hypothesis": "OLD:long:break:1", "coin": "OLD"}
    gone = {"kind": hx.KIND, "event": hx.BORN, "hypothesis": "GONE:long:break:1", "coin": "GONE"}
    ended = dict(gone, event=hx.END)
    assert hp.judged(capture, [born, gone, ended]) == ["BIG", "OLD"]
    assert hp.liquidity_ranks(capture) == {"BIG": 1, "SMALL": 2}


def test_the_context_is_the_engines_function_on_lot_1s_reading_of_the_candles_at_the_close(tmp_path):
    """The row given to `hypotheses.context_from` is lot 1's reading at the close: the same trends, the same 4h
    participation and positioning, never a definition of the pass's own."""
    from tests.test_market_reading import AT, BEFORE, capture_line, series as walk_series
    s = walk_series(0.6, 1)
    reading = mr.market_reading("AVAX", at_ms=AT, daily=s["daily"], four_hours=s["four_hours"], hours=s["hours"],
                                capture=capture_line(), oi_before=BEFORE)
    f = hp.row_of(reading, "Crypto")
    got = hx.context_from("AVAX", f, f)
    assert (got["trend_4h"], got["trend_1d"]) == (reading["trend"]["4h"]["value"], reading["trend"]["1D"]["value"])
    assert got["trend_4h"] is not None and got["trend_1d"] is not None
    act, pos = (reading["participation"]["4h"][k]["value"] for k in ("activity", "positioning"))
    assert (got["participation_4h"] is None) == (act is None) and (got["positioning_4h"] is None) == (pos is None)
    assert got["participation_4h"] is not None and got["universe"] == "Crypto" and got["reference"] == "BTC"


# -- the hourly pass ------------------------------------------------------------------------------------------------

LATE_HOURS = HOURS + _hours(CONFIRM, 4, at={1: {"h": "127"}})


def test_the_hourly_pass_ends_a_ready_as_the_4h_pass_would_and_its_market_leaves_the_ready(tmp_path):
    run_pass(tmp_path, range(160, 178), Venue(LATE_HOURS))
    got = hp.hour_pass(tmp_path, now_ms=CONFIRM + 2 * H, read=Venue(LATE_HOURS))
    [end] = got["ended"]
    want, _ = _run(K4, range(160, 179), hourly=LATE_HOURS, context=ctx("up", universe="Crypto"))
    engine = next(x for x in want if x["event"] == hx.END and x.get("state") == hx.READY)
    keys = ("id", "hypothesis", "reason", "ended_ms", "end_hour_ms", "end_hour_known", "state", "side", "scenario")
    assert {k: end[k] for k in keys} == {k: engine[k] for k in keys} and end["reason"] == hx.LATE
    assert end["close_ms"] == CONFIRM + 2 * H                          # written at the hour that saw it
    #: THE MARKET'S NEXT HYPOTHESIS IN VIEW: its living Bounce, born at the same close
    [v] = json.loads((tmp_path / hp.VIEWS).read_text())["views"]
    assert (v["state"], v["scenario"], v["execution"], v["plan"]) == (hx.WATCHING, hx.BOUNCE, None, None)
    #: THE NEXT 4h CLOSE WRITES NO SECOND END, and its view is the hour's
    [doc] = run_pass(tmp_path, [178], Venue(LATE_HOURS))
    lines = registry.read(tmp_path, hx.SYSTEM)
    assert [x["id"] for x in lines].count(end["id"]) == 1
    assert [w["identity"] for w in doc["views"]] == [v["identity"]]


def test_the_hourly_pass_says_a_living_readys_state_on_the_last_closed_hour(tmp_path):
    back = HOURS + _hours(CONFIRM, 2, low="123", high="124.2", at={1: {"c": "123.5"}})
    run_pass(tmp_path, range(160, 178), Venue(back))
    got = hp.hour_pass(tmp_path, now_ms=CONFIRM + 2 * H, read=Venue(back))
    assert got["ended"] == []
    [v] = got["views"]["views"]
    assert v["execution"] == {"state": hx.OUT_OF_ZONE, "toward": "stop"} and v["state"] == hx.READY
    #: an hour not read: never « executable »
    gap = hp.hour_pass(tmp_path, now_ms=CONFIRM + 3 * H, read=Venue(back))
    assert gap["views"]["views"][0]["execution"]["state"] == hx.NOT_READ


def test_a_replayed_hour_writes_nothing(tmp_path):
    run_pass(tmp_path, range(160, 178), Venue(LATE_HOURS))
    hp.hour_pass(tmp_path, now_ms=CONFIRM + 2 * H, read=Venue(LATE_HOURS))
    before = (tmp_path / "system-registry" / "break-bounce.jsonl").read_bytes()
    assert hp.hour_pass(tmp_path, now_ms=CONFIRM + 2 * H, read=Venue(LATE_HOURS))["ended"] == []
    assert (tmp_path / "system-registry" / "break-bounce.jsonl").read_bytes() == before


# -- the server's pre-send control (O59) ----------------------------------------------------------------------------

def _reader(hourly, fours=None, fail=False):
    def read(coin, interval, now_ms):
        if fail:
            raise cd.Unavailable("not served")
        return list(hourly) if interval == "1h" else list(fours if fours is not None else upto(K4, 177))
    return read


def test_the_pre_send_control_reads_the_registry_the_candles_and_the_servers_price(tmp_path):
    run_pass(tmp_path, range(160, 178), Venue(HOURS))
    ident = next(x for x in registry.read(tmp_path, hx.SYSTEM) if x["event"] == hx.CONFIRMED)["hypothesis"]
    check = lambda price, **kw: hp.pre_send(tmp_path, "TEST", ident, price, **dict(
        dict(now_ms=CONFIRM, candles=_reader(HOURS)), **kw))
    assert check(D(125))["allowed"] is True
    assert check(D("123.9"))["why"] == "out of zone, toward the stop"
    assert check(D(127))["why"] == "out of zone, toward the target"
    assert check(None)["why"] == "not read: no live price"
    #: AN END SINCE THE LAST PASS, NOT YET IN THE REGISTRY: the candles decide
    late = check(D(125), now_ms=CONFIRM + 2 * H, candles=_reader(LATE_HOURS))
    assert (late["allowed"], late["ended"]) == (False, hx.LATE)
    assert check(D(125), candles=_reader(HOURS, fail=True))["why"].startswith("not read: candles")
    assert hp.pre_send(tmp_path, "TEST", "TEST:long:break:0", D(125), now_ms=CONFIRM,
                       candles=_reader(HOURS))["allowed"] is False
    with pytest.raises(TypeError):
        hp.pre_send(tmp_path, "TEST", ident, D(125))                   # noqa: no default instant nor reader


def test_the_pre_send_control_refuses_an_idea_ended_in_the_registry_whatever_the_price(tmp_path):
    run_pass(tmp_path, range(160, 178), Venue(LATE_HOURS))
    hp.hour_pass(tmp_path, now_ms=CONFIRM + 2 * H, read=Venue(LATE_HOURS))
    ident = next(x for x in registry.read(tmp_path, hx.SYSTEM) if x["event"] == hx.CONFIRMED)["hypothesis"]
    got = hp.pre_send(tmp_path, "TEST", ident, D(125), now_ms=CONFIRM + 2 * H, candles=_reader(LATE_HOURS))
    assert (got["allowed"], got["why"]) == (False, "the idea ended: late")


# -- the module -----------------------------------------------------------------------------------------------------

def test_the_pass_loads_no_order_account_execution_or_page_module_and_prepares_no_order():
    code = "import sys, openinterests.ideas.hypotheses_pass; print('\\n'.join(sorted(sys.modules)))"
    env = {**os.environ, "PYTHONPATH": os.pathsep.join(p for p in sys.path if p)}
    loaded = set(subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env=env,
                                check=True).stdout.split())
    assert sorted(m for m in loaded if m.startswith("openinterests.orders")) == [
        "openinterests.orders", "openinterests.orders.record"]               # the engine's own, for `targets`
    assert sorted(m for m in loaded if m.startswith(FORBIDDEN) or "journal" in m or "portfolio" in m) == []
    import ast
    tree = ast.parse(Path(hp.__file__).read_text(encoding="utf-8"))
    called = {getattr(n.func, "attr", getattr(n.func, "id", None)) for n in ast.walk(tree) if isinstance(n, ast.Call)}
    assert not {c for c in called if c and any(w in c.lower() for w in ("order", "ticket", "sign"))}


# -- the machine's run and its units ---------------------------------------------------------------------------------

ROOT = Path(__file__).resolve().parents[1]


def _script():
    import importlib.util
    spec = importlib.util.spec_from_file_location("hypotheses_pass_script",
                                                  ROOT / "scripts" / "machine" / "hypotheses_pass.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class _Pacer:
    total = 0

    def spend(self, w):
        self.total += w


def test_the_run_judges_the_4h_close_at_a_4h_hour_and_the_ends_at_any_other(tmp_path):
    s = _script()
    env = {"OI_MOMENTUM_DIR": str(tmp_path)}
    venue = Venue(LATE_HOURS)
    seams = dict(read=venue, pacer=_Pacer(), capture_read=lambda **k: capture_now(), post=None)
    #: the series' earlier closes, judged by the pass (the context of built series is given, `run_pass`)
    run_pass(tmp_path, range(160, 177), venue)
    assert s.main([], env, clock=lambda: (CONFIRM + 3 * 60_000) / 1000, **seams) == 0
    doc = json.loads((tmp_path / hp.VIEWS).read_text())
    assert doc["close_ms"] == CONFIRM and doc["at_ms"] == CONFIRM + 3 * 60_000
    assert s.main([], env, clock=lambda: (CONFIRM + 2 * H + 3 * 60_000) / 1000, **seams) == 0
    assert json.loads((tmp_path / hp.VIEWS).read_text())["hour_ms"] == CONFIRM + 2 * H
    assert s.main([], dict(env, OI_PRIVATE_KEY="x"), **seams) == 2         # never next to a key
    assert s.main(["--now"], env, **seams) == 2


def test_the_unit_runs_hourly_three_minutes_after_the_close_and_says_its_failure():
    timer = (ROOT / "deploy" / "openinterests-hypotheses.timer").read_text()
    unit = (ROOT / "deploy" / "openinterests-hypotheses.service").read_text()
    assert "OnCalendar=*-*-* *:03:00 UTC" in timer and "Unit=openinterests-hypotheses.service" in timer
    for line in ("OnFailure=openinterests-alert@%n.service", "Type=oneshot", "Restart=on-failure",
                 "ExecStart=/root/openinterests/.venv/bin/python /root/openinterests/scripts/machine/hypotheses_pass.py"):
        assert line in unit
    assert "EnvironmentFile" not in unit                                      # no key, no token
    install = (ROOT / "deploy" / "install-hypotheses.sh").read_text()
    assert "systemctl enable --now openinterests-hypotheses.timer" in install
    #: ITS READS IN THE BACKGROUND'S ONE CEILING, never beside it
    assert "hypotheses" in cd.BACKGROUND


# -- the registry read back (A1) ------------------------------------------------------------------------------------

def test_the_registry_reads_back_each_hypothesis_its_state_its_end_its_position_and_its_selection(tmp_path):
    from openinterests.ideas import hypothesis_registry as hr
    run_pass(tmp_path, range(160, 178), Venue(LATE_HOURS))
    hyps = hr.hypotheses(tmp_path)
    ready = next(h for h in hyps.values() if "ready" in h)
    assert (ready["state"], ready["execution"]["state"], ready["position"]["status"]) == (
        hx.READY, hx.EXECUTABLE, "open")
    assert ready["version"] == 1
    assert hr.counts(hyps, since_ms=0)["ready_in_zone"] == 1
    hp.hour_pass(tmp_path, now_ms=CONFIRM + 2 * H, read=Venue(LATE_HOURS))
    again = hr.hypotheses(tmp_path)[ready["id"]]
    assert (again["state"], again["ended"]["reason"]) == (hx.ENDED, hx.LATE)
    #: O71, ITS HISTORY: the closes it was retained for its market and shown on the Home — Watching from its birth
    #: (166's close) to the Ready's (176's), Ready at 177's — and both at the last 4h close it was alive at
    closes = [close_of(i) for i in range(165, 178)]
    assert (again["retained_closes"], again["on_home_closes"]) == (closes, closes)
    assert (again["retained_at_last_close"], again["on_home_at_last_close"]) == (True, True)
    assert again["last_alive_close"] == CONFIRM
    assert [h["id"] for h in hr.explorer(hr.hypotheses(tmp_path))][0] == ready["id"]   # its line the latest
    #: A LIVING READY NO VIEW CARRIES: « not read », never executable
    (tmp_path / hp.VIEWS).unlink()
    run_pass(tmp_path / "other", range(160, 178), Venue(HOURS))
    (tmp_path / "other" / hp.VIEWS).unlink()
    alone = next(h for h in hr.hypotheses(tmp_path / "other").values() if h["state"] == hx.READY)
    assert alone["execution"]["state"] == hx.NOT_READ


def test_a_held_universes_hypothesis_is_retained_and_never_shown_on_the_home(tmp_path):
    from openinterests.ideas import hypothesis_registry as hr
    run_pass(tmp_path, range(160, 178), Venue(HOURS), universe="stocks")
    h = next(h for h in hr.hypotheses(tmp_path).values() if "ready" in h)
    assert h["retained_closes"] and h["retained_at_last_close"] is True
    assert (h["on_home_closes"], h["on_home_at_last_close"]) == ([], False)


# -- after the correctness review of acaaaf41 -----------------------------------------------------------------------

def test_a_retry_of_a_close_judges_on_the_capture_its_first_attempt_froze(tmp_path):
    """Review of acaaaf41, finding 1: a retry read a new capture, the market's liquidity rank moved (15 → 16), its
    slippage and its fill price with it — the registry refused the line written first, the market lost its view."""
    def bigger(n):
        c = capture_now()
        c["ctx"].update({f"BIG{i}": ["1", "1", "1", "0", str(10 ** 9 + i)] for i in range(n)})
        return c
    ctx_of = lambda coin, f, ref: ctx("up", universe=f["type"])
    for i in range(160, 178):
        hp.four_hour_pass(tmp_path, close_ms=close_of(i), now_ms=close_of(i) + H, read=Venue(HOURS + _hours(
            CONFIRM, 4)), capture_now=bigger(14), rules=RULES, context_of=ctx_of)
    assert any(x["event"] == "filled" for x in registry.read(tmp_path, hx.SYSTEM))
    before = (tmp_path / "system-registry" / "break-bounce.jsonl").read_bytes()
    doc = hp.four_hour_pass(tmp_path, close_ms=close_of(177), now_ms=close_of(177) + 2 * H,
                            read=Venue(HOURS + _hours(CONFIRM, 4)), capture_now=bigger(15), rules=RULES,
                            context_of=ctx_of)
    assert doc["errors"] == {} and [v["coin"] for v in doc["views"]] == ["TEST"]
    assert (tmp_path / "system-registry" / "break-bounce.jsonl").read_bytes() == before


def test_a_market_list_the_capture_could_not_read_is_said_never_silent(tmp_path):
    """Review of acaaaf41, finding 2: the liquid markets of a market list not read were neither judged nor said."""
    c = dict(capture_now(), unread=["xyz"])
    doc = hp.four_hour_pass(tmp_path, close_ms=close_of(177), now_ms=close_of(177) + H, read=Venue(HOURS),
                            capture_now=c, rules=RULES, context_of=lambda coin, f, ref: ctx("up", universe=f["type"]))
    assert doc["not_read"]["market list xyz"].startswith("not read in the capture")


def test_a_4h_close_not_judged_in_its_hour_is_judged_by_the_next_hourly_run_of_its_block(tmp_path):
    """Review of acaaaf41, finding 3b: a retry past the hour judged the next hour only, the 4h close left partial."""
    s = _script()
    env = {"OI_MOMENTUM_DIR": str(tmp_path)}
    seams = dict(read=Venue(HOURS), pacer=_Pacer(), capture_read=lambda **k: capture_now(), post=None)
    assert s.main([], env, clock=lambda: (CONFIRM + H + 5 * 60_000) / 1000, **seams) == 0
    doc = json.loads((tmp_path / hp.VIEWS).read_text())
    assert (doc["close_ms"], doc["hour_ms"]) == (CONFIRM, CONFIRM + H)
    #: never the close of an earlier block
    other = tmp_path / "b"
    assert s.main([], {"OI_MOMENTUM_DIR": str(other)}, clock=lambda: (CONFIRM + H4 + H + 60_000) / 1000, **seams) == 0
    assert json.loads((other / hp.VIEWS).read_text())["close_ms"] == CONFIRM + H4


def test_the_units_start_limit_never_counts_the_next_hours_start():
    """Review of acaaaf41, finding 3a: three starts in 3 600 s — the 4h close's and its two retries — refused the next
    hour's pass."""
    unit = (ROOT / "deploy" / "openinterests-hypotheses.service").read_text()
    import re
    assert int(re.search(r"^StartLimitIntervalSec=(\d+)$", unit, re.M).group(1)) < 3600 - 15 * 60


def test_without_a_capture_a_close_is_judged_only_on_what_its_first_attempt_froze(tmp_path):
    """No capture never freezes an empty universe: refused, said; a retry with a frozen close goes on without one."""
    with pytest.raises(hp.NotRead):
        hp.four_hour_pass(tmp_path, close_ms=close_of(177), now_ms=close_of(177) + H, read=Venue(HOURS),
                          capture_now={}, rules=RULES)
    assert not (tmp_path / hp.CLOSE).exists()
    first = run_pass(tmp_path, [177], Venue(HOURS))[0]
    again = hp.four_hour_pass(tmp_path, close_ms=close_of(177), now_ms=close_of(177) + 2 * H, read=Venue(HOURS),
                              capture_now={}, rules=RULES,
                              context_of=lambda coin, f, ref: ctx("up", universe=f["type"]))
    assert (again["judged"], again["at_ms"]) == (first["judged"], first["at_ms"]) == (1, close_of(177) + H)


# -- after the second correctness pass (e8519e43) -------------------------------------------------------------------

def _flaky_judge(monkeypatch, times=1):
    real, calls = hx.judge, {"n": 0}

    def judge(*a, **k):
        calls["n"] += 1
        if calls["n"] <= times:
            raise OSError("registry not written")
        return real(*a, **k)
    monkeypatch.setattr(hx, "judge", judge)


def test_an_attempt_that_failed_never_writes_the_close_selection_line_its_retry_does(tmp_path, monkeypatch):
    """Second pass, finding 1: the first, failed attempt's selection line stood forever."""
    run_pass(tmp_path, range(160, 177), Venue(HOURS))
    _flaky_judge(monkeypatch)
    first = run_pass(tmp_path, [177], Venue(HOURS))[0]
    assert first["errors"] and first["complete"] is False
    assert [x["close_ms"] for x in hp.selections(tmp_path)][-1] != close_of(177)
    again = run_pass(tmp_path, [177], Venue(HOURS))[0]
    assert again["complete"] is True
    assert hp.selections(tmp_path)[-1] == hp.selection_line(close_of(177), again["views"], RULES)


def test_a_close_left_incomplete_is_judged_again_by_the_next_run_of_its_block(tmp_path, monkeypatch):
    """Second pass, finding 2: a catch-up that failed was never retried on its close."""
    s = _script()
    env = {"OI_MOMENTUM_DIR": str(tmp_path)}
    seams = dict(read=Venue(HOURS), pacer=_Pacer(), capture_read=lambda **k: capture_now(), post=None)
    _flaky_judge(monkeypatch)
    assert s.main([], env, clock=lambda: (CONFIRM + H + 5 * 60_000) / 1000, **seams) == 1
    assert s.main([], env, clock=lambda: (CONFIRM + H + 7 * 60_000) / 1000, **seams) == 0
    doc = json.loads((tmp_path / hp.VIEWS).read_text())
    assert doc["close_ms"] == CONFIRM and doc["complete"] is True and doc["judged"] == 1


def test_a_market_list_not_read_is_never_frozen_a_later_attempt_reads_it(tmp_path):
    """Second pass, finding 3: the freeze kept a capture without its first market list for the whole block."""
    s = _script()
    env = {"OI_MOMENTUM_DIR": str(tmp_path)}
    partial = dict(capture_now(), ctx={"xyz:OTHER": ["1", "1", "1", "0", "1"]}, unread=[""])
    caps = iter([partial, capture_now()])
    seams = dict(read=Venue(HOURS), pacer=_Pacer(), capture_read=lambda **k: next(caps), post=None)
    assert s.main([], env, clock=lambda: (CONFIRM + 3 * 60_000) / 1000, **seams) == 1          # incomplete: said
    assert s.main([], env, clock=lambda: (CONFIRM + 5 * 60_000) / 1000, **seams) == 0
    doc = json.loads((tmp_path / hp.VIEWS).read_text())
    assert doc["complete"] is True and doc["judged"] == 1 and doc["at_ms"] == CONFIRM + 3 * 60_000


# -- a series broken by a split (Vincent, 2026-12-01, « ok »: Markets' cut, #1617, in the engine) ---------------------

SPLIT_CLOSE = 1_796_097_600_000                      # 2026-12-01 04:00 UTC, a 4h close
SPLIT_AT = SPLIT_CLOSE - 10 * DAY - 4 * H            # 2026-11-21 00:00 UTC, a Daily open


class SplitVenue:
    """xyz:SNDK AS HYPERLIQUID SERVES IT (read on the candles 2026-12-01: opened at 92.583 on 2026-11-20 after a close of
    753.69, a split by 8, never adjusted): 200 days near 750, then the split at a Daily open, then 10 days near 93 —
    each interval's candles, closed by the request's end."""

    def __init__(self, coin="xyz:SNDK"):
        self.coin = coin

    def candle(self, t, step):
        new = t >= SPLIT_AT
        base = D("92.583") if new else D("750")
        p = base + (base / 100) * ((t // step) % 5)              # a market that moves, a little
        o = D("92.583") if t == SPLIT_AT else (D("753.69") if t + step == SPLIT_AT else p)
        c = D("753.69") if t + step == SPLIT_AT else p
        return {"t": t, "o": o, "h": max(o, c) * D("1.01"), "l": min(o, c) * D("0.99"), "c": c, "v": D("1000")}

    def serve(self, interval, start, now):
        step = cd.INTERVAL_MS[interval]
        first = max(start // step * step, SPLIT_CLOSE - 200 * DAY)
        return [self.candle(t, step) for t in range(first, now // step * step + step, step) if t + step <= now]

    def __call__(self, coin, interval, start, now, pacer=None, **_k):
        if coin != self.coin:
            raise cd.Unavailable(f"candleSnapshot: {coin} not served")
        return self.serve(interval, start, now)


def test_a_series_broken_by_a_split_gives_no_trend_nor_atr_across_its_break(tmp_path):
    """CAUSE (#1617's agent, read on Testnet, 2026-12-01): the engine's context (`market_reading.market_reading`) and
    its Daily ATR read xyz:SNDK's series across its split — a false Daily trend, a Daily ATR swollen by a change of scale;
    two Watching SNDK were born so. Each series is now read from after its last break, as Markets reads it
    (`series_break`, one rule): what needs a longer history is not read, never computed across two scales."""
    from openinterests.ideas import indicators
    venue = SplitVenue()
    #: AS SERVED, ACROSS THE BREAK: a Daily trend read, a Daily ATR swollen by the 750 → 93 candle
    raw = {"daily": venue.serve("1d", 0, SPLIT_CLOSE), "four_hours": venue.serve("4h", 0, SPLIT_CLOSE)}
    assert mr.trend(raw["daily"], raw["four_hours"], at_ms=SPLIT_CLOSE)["1D"]["why"] is None
    assert indicators.atr_last(raw["daily"][-indicators.WINDOW:], 14) > 30           # 93's own ATR is about 3
    #: AS THE ENGINE READS IT: every series from after its break, at 93's scale only
    k = hp.candles_at(tmp_path, "xyz:SNDK", now_ms=SPLIT_CLOSE, read=venue)
    for unit, cs in k.items():
        assert cs and cs[0]["t"] >= SPLIT_AT and max(D(str(x["h"])) for x in cs) < 200, unit
    trend = mr.trend(k["daily"], k["four_hours"], at_ms=SPLIT_CLOSE)
    assert trend["1D"]["value"] is None and trend["1D"]["why"] == "daily history too short"
    with pytest.raises(indicators.TooShort):
        indicators.atr_last(k["daily"][-indicators.WINDOW:], 14)
    #: AND THE PASS: the market said not read at this close, no view, no hypothesis — never a failure of the pass
    cap = {"t_ms": 0, "ctx": {"xyz:SNDK": ["1000", "93", "93", "0.00001", "90000000"]}, "sizes": {"xyz:SNDK": 2},
           "fees": {}, "categories": {"xyz:SNDK": "stocks"}}
    doc = hp.four_hour_pass(tmp_path, close_ms=SPLIT_CLOSE, now_ms=SPLIT_CLOSE + H, read=venue, capture_now=cap,
                            rules=RULES)
    assert "xyz:SNDK" in doc["not_read"] and not doc["errors"], doc
    assert not [v for v in doc["views"] if v["coin"] == "xyz:SNDK"]
    assert not [x for x in registry.read(tmp_path, hp.SYSTEM) if x.get("coin") == "xyz:SNDK"]
    #: A WHOLE SERIES IS READ WHOLE: the cut takes nothing from a market without a break
    assert hp.since_break("BTC", raw["daily"][:150]) == (raw["daily"][:150], None)


# -- O68: the published perimeter -----------------------------------------------------------------------------------

def test_the_published_universes_are_one_named_list_and_nothing_outside_it_is_published_or_sendable(tmp_path):
    """O68 (Vincent, 2026-11-30, night): the universes published in V1 written once, `PUBLISHED_UNIVERSES`; a universe
    outside it (here Hyperliquid's « rates ») is judged to the registry, never published, never sendable — even where
    the rules file holds nothing back."""
    assert hp.PUBLISHED_UNIVERSES == ("Crypto", "Commodities", "FX")
    assert not {"Stocks", "Indices"} & set(hp.PUBLISHED_UNIVERSES)
    assert hp.publishable(RULES, "Rates") == (False, "Rates: outside the V1 published perimeter (O68)")
    assert hp.publishable(RULES, "Stocks")[0] is False and hp.publishable(RULES, "FX") == (True, None)
    run_pass(tmp_path, range(160, 178), Venue(HOURS), universe="rates")
    [v] = json.loads((tmp_path / hp.VIEWS).read_text())["views"]
    assert v["publishable"] is False and "O68" in v["held"]
    assert hp.selections(tmp_path)[-1]["on_home"] == []
    ident = v["identity"]
    got = hp.pre_send(tmp_path, "TEST", ident, D(125), now_ms=CONFIRM, candles=_reader(HOURS))
    assert got["allowed"] is False and "O68" in got["why"]
    from openinterests.ideas import hypothesis_registry as hr
    ready = hr.hypotheses(tmp_path)[ident]["ready"]
    assert ready["publishable"] is False and "O68" in ready["held"]


# -- after the review of efd2bb49 -----------------------------------------------------------------------------------

def test_a_close_without_its_selection_line_is_unknown_never_not_retained(tmp_path, monkeypatch):
    """Review of efd2bb49, finding 1: a close left incomplete has no selection line; « not recorded » was read as
    « neither retained nor shown » (UNKNOWN is never FLAT)."""
    from openinterests.ideas import hypothesis_registry as hr
    real = hx.judge

    def judge(coin, **k):
        if k["close_ms"] == CONFIRM:
            raise OSError("registry not written")
        return real(coin, **k)
    run_pass(tmp_path, range(160, 177), Venue(LATE_HOURS))
    monkeypatch.setattr(hx, "judge", judge)
    assert run_pass(tmp_path, [177], Venue(LATE_HOURS))[0]["complete"] is False
    hp.hour_pass(tmp_path, now_ms=CONFIRM + 2 * H, read=Venue(LATE_HOURS))
    h = next(h for h in hr.hypotheses(tmp_path).values() if "ready" in h)
    assert (h["state"], h["last_alive_close"]) == (hx.ENDED, CONFIRM)
    assert (h["retained_at_last_close"], h["on_home_at_last_close"]) == (None, None)
    assert h["retained_closes"][-1] == close_of(176)
    #: A LIVING ONE BORN AFTER THE LAST LINE KEPT: its last close unknown, never a close before its birth
    born_late = next(h for h in hr.hypotheses(tmp_path).values() if h["state"] == hx.WATCHING)
    assert born_late["born"] == close_of(176) and born_late["last_alive_close"] == close_of(176)


def test_a_ready_without_its_signal_line_is_never_sendable(tmp_path):
    """Review of efd2bb49, finding 2: without the signal line that names its universe, the perimeter was skipped."""
    run_pass(tmp_path, range(160, 178), Venue(HOURS))
    p = tmp_path / "system-registry" / "break-bounce.jsonl"
    p.write_text("".join(x + "\n" for x in p.read_text().splitlines() if '"kind":"signal"' not in x))
    ident = next(x for x in registry.read(tmp_path, hx.SYSTEM) if x["event"] == hx.CONFIRMED)["hypothesis"]
    got = hp.pre_send(tmp_path, "TEST", ident, D(125), now_ms=CONFIRM, candles=_reader(HOURS))
    assert got["allowed"] is False and "O68" in got["why"]


def test_the_hourly_pass_never_keeps_on_the_home_a_ready_the_registry_says_ended(tmp_path):
    """Review of efd2bb49, outside its diff: a retry of the 4h close after an hourly end wrote the ended Ready back into
    the views; the hourly pass only replaced the views of its own new ends."""
    run_pass(tmp_path, range(160, 178), Venue(LATE_HOURS))
    end = hp.hour_pass(tmp_path, now_ms=CONFIRM + 2 * H, read=Venue(LATE_HOURS))["ended"][0]
    hp.four_hour_pass(tmp_path, close_ms=CONFIRM, now_ms=CONFIRM + 2 * H + 60_000, read=Venue(LATE_HOURS),
                      capture_now=capture_now(), rules=RULES,
                      context_of=lambda coin, f, ref: ctx("up", universe=f["type"]))
    assert end["hypothesis"] in [v["identity"] for v in hp.views_doc(tmp_path)["views"]]   # the retry's views
    hp.hour_pass(tmp_path, now_ms=CONFIRM + 3 * H, read=Venue(LATE_HOURS))
    assert end["hypothesis"] not in [v["identity"] for v in hp.views_doc(tmp_path)["views"]]


# -- the pass's time on Testnet (2026-12-01: the 4h pass killed at 15 minutes, warm cache included) ---------------------

def test_a_warm_close_reads_only_each_markets_1h_tail_its_4h_and_daily_composed_from_it(tmp_path):
    """Cause, read on Testnet's read ledger (2026-12-01): the background's one ceiling (200 a minute) shared with
    Markets' pass left this pass about 87 a minute, a read every 14 s; each market read its 1h tail AND its 4h tail (and
    its Daily's at a day's close). Warm, one read a market: the 4h and Daily tails composed from the hours kept
    (`kept_candles.composing`, Markets' own)."""
    hours = _hours(T0 + 170 * H4, 8 * 4 + 4)
    venue = Venue(hours)
    run_pass(tmp_path, range(170, 177), venue)
    venue.calls.clear()
    run_pass(tmp_path, [177], venue)
    assert [c for c in venue.calls if c[0] == "TEST"] == [("TEST", "1h")]      # the references: not served here


def test_markets_pass_yields_to_the_hypotheses_pass_as_to_the_engine(tmp_path):
    """The engine's priority over Markets' pass (`markets_facts.engine_reading`, review of 2026-11-02): the Break /
    Bounce pass is the engine now — Markets' pass stands aside while it reads."""
    from openinterests.market import markets_facts as mf
    now = 1_796_097_780.0
    reads = tmp_path / "reads"
    reads.mkdir()
    import time as _t
    (reads / f"reads-{_t.strftime('%Y-%m-%d', _t.gmtime(now))}.jsonl").write_text(
        json.dumps({"t": now - 5, "w": 21, "who": "hypotheses"}) + "\n")
    assert mf.engine_reading(tmp_path, now_s=now)
    assert not mf.engine_reading(tmp_path, now_s=now + 61)


def test_the_run_says_its_progress_what_it_read_waited_judged_and_wrote(tmp_path, caplog):
    import logging
    s = _script()
    seams = dict(read=Venue(HOURS), pacer=_Pacer(), capture_read=lambda **k: capture_now(), post=None)
    with caplog.at_level(logging.INFO):
        assert s.main([], {"OI_MOMENTUM_DIR": str(tmp_path)}, clock=lambda: (CONFIRM + 3 * 60_000) / 1000,
                      **seams) == 0
    text = "\n".join(r.getMessage() for r in caplog.records)
    for word in ("capture", "read", "waited", "judged", "written"):
        assert word in text, word


def test_a_cold_close_has_the_hour_never_the_quarter():
    """Cold (a day's close, the series renewed), the pass reads every series whole: it stays within its hour."""
    import re
    unit = (ROOT / "deploy" / "openinterests-hypotheses.service").read_text()
    assert 2700 <= int(re.search(r"^TimeoutStartSec=(\d+)$", unit, re.M).group(1)) < 3600


class Consistent(Venue):
    """A venue whose 4h and Daily candles are its hours composed, as Hyperliquid's are (`candles.compose`)."""

    def __init__(self, hourly, missing=()):
        super().__init__(hourly)
        self.series["1h"] = [x for x in hourly if x["t"] not in set(missing)]
        for interval, step in (("4h", H4), ("1d", DAY)):
            blocks = sorted({x["t"] // step * step for x in hourly})
            self.series[interval] = [cd.compose([y for y in hourly if y["t"] // step * step == t], t) for t in blocks]


def _walk_hours(start, n):
    """`n` hours of a seeded walk from `start`: distinct candles, so that a composition gone wrong shows."""
    import random
    rnd, out, c = random.Random(7), [], D(100)
    for i in range(n):
        o, c = c, (c * (1 + D(str(round(rnd.uniform(-0.5, 0.5), 3))) / 100)).quantize(D("0.001"))
        out.append({"t": start + i * H, "o": o, "h": max(o, c) + D("0.1"), "l": min(o, c) - D("0.1"), "c": c,
                    "v": D(rnd.randint(1, 9))})
    return out


@pytest.mark.parametrize("at", [T0 + 30 * DAY + 8 * H, T0 + 31 * DAY], ids=["4h close", "a day's close"])
def test_the_candles_composed_from_the_hours_are_the_venues_own(tmp_path, at):
    """Review of the fix, finding 1: the engine is given the same candles as before — the 4h and Daily tails composed
    from the hours kept equal the venue's, at an ordinary 4h close and at a day's; one REST read a market, warm."""
    hours = _walk_hours(T0, 40 * 24)
    venue = Consistent(hours)
    hp.candles_at(tmp_path, "TEST", now_ms=at - 2 * H4, read=venue)                  # warm: the series kept
    venue.calls.clear()
    got = hp.candles_at(tmp_path, "TEST", now_ms=at, read=venue)
    warm = list(venue.calls)
    plain = hp.candles_at(tmp_path / "rest", "TEST", now_ms=at, read=venue)          # read whole, never composed
    #: the series kept warm hold more history than a whole read (`kept_candles.KEEP_OF`): their common tails are equal
    assert got["four_hours"][-150:] == plain["four_hours"][-150:] and len(got["four_hours"]) >= 150
    assert got["daily"][-30:] == plain["daily"][-30:] and got["daily"][-1]["t"] + DAY <= at
    assert got["hourly"][-300:] == plain["hourly"][-300:]
    assert warm == [("TEST", "1h")]


def test_a_missing_hour_is_never_composed_short_the_venue_answers(tmp_path):
    hours = _walk_hours(T0, 40 * 24)
    at = T0 + 30 * DAY + 8 * H
    gap = at - 3 * H
    venue = Consistent(hours, missing=[gap])
    hp.candles_at(tmp_path, "TEST", now_ms=at - 2 * H4, read=venue)
    venue.calls.clear()
    got = hp.candles_at(tmp_path, "TEST", now_ms=at, read=venue)
    assert ("TEST", "4h") in venue.calls                                               # REST, never a short candle
    assert got["four_hours"][-1] == next(x for x in venue.series["4h"] if x["t"] == at - H4)


def test_a_pass_killed_at_its_limit_never_restarts_in_the_first_minutes_of_an_hour():
    """Review of the fix, finding 2: started at :03, killed at its limit, restarted after RestartSec — never before
    the venue has closed the hour's candles (the timer's three minutes)."""
    import re
    unit = (ROOT / "deploy" / "openinterests-hypotheses.service").read_text()
    limit = int(re.search(r"^TimeoutStartSec=(\d+)$", unit, re.M).group(1))
    again = int(re.search(r"^RestartSec=(\d+)$", unit, re.M).group(1))
    assert (3 * 60 + limit + again) % 3600 >= 3 * 60


# -- the pass's own capture (2026-12-01: about a minute of the budget at each close) -----------------------------------

def _stored(t_ms, coins=("TEST",)):
    """A capture as the 5-minute captures store it: no size decimals, no fees."""
    return {"t_ms": t_ms, "ctx": {c: ["1000", "124", "124", "0.00001", "90000000"] for c in coins},
            "categories": {c: "crypto" for c in coins}, "unread": [], "markets": [""]}


def test_a_close_reuses_the_size_decimals_and_fees_the_last_close_froze_and_reads_no_capture():
    last = {"close_ms": CONFIRM - H4, "sizes": {"TEST": 2}, "fees": {"TEST": None}}
    got = hp.capture_for_close(CONFIRM, stored=_stored(CONFIRM - 3 * 60_000), last_frozen=last)
    assert got["sizes"] == {"TEST": 2} and got["fees"] == {"TEST": None} and got["ctx"]["TEST"][4] == "90000000"


def test_a_capture_is_read_whole_at_the_days_close_for_a_market_without_its_sizes_or_without_a_recent_capture():
    last = {"close_ms": CONFIRM - H4, "sizes": {"TEST": 2}, "fees": {"TEST": None}}
    day = CONFIRM // DAY * DAY + DAY
    assert hp.capture_for_close(day, stored=_stored(day - 60_000), last_frozen=dict(last, close_ms=day - H4)) is None
    assert hp.capture_for_close(CONFIRM, stored=_stored(CONFIRM - 60_000, ("TEST", "NEW")), last_frozen=last) is None
    assert hp.capture_for_close(CONFIRM, stored=_stored(CONFIRM - 20 * 60_000), last_frozen=last) is None
    assert hp.capture_for_close(CONFIRM, stored=_stored(CONFIRM - 60_000), last_frozen=None) is None
    assert hp.capture_for_close(CONFIRM, stored=dict(_stored(CONFIRM - 60_000), unread=["xyz"]), last_frozen=last) is None
    assert hp.capture_for_close(CONFIRM, stored=_stored(CONFIRM - 60_000),
                                last_frozen=dict(last, close_ms=CONFIRM - 2 * H4)) is None
    #: review of the change, finding 1: a stored capture whose universes were not read never serves
    assert hp.capture_for_close(CONFIRM, stored=dict(_stored(CONFIRM - 60_000), categories={}),
                                last_frozen=last) is None
    #: finding 2: a market with a living hypothesis, liquid or not, must have its size decimals frozen
    thin = _stored(CONFIRM - 60_000, ("TEST", "LIVE"))
    thin["ctx"]["LIVE"][4] = "100"
    assert hp.capture_for_close(CONFIRM, stored=thin, last_frozen=last) is not None
    assert hp.capture_for_close(CONFIRM, stored=thin, last_frozen=last, living={"LIVE"}) is None


def test_the_run_reads_no_capture_when_the_last_close_froze_what_it_needs(tmp_path, monkeypatch):
    from openinterests.market import capture as cap
    s = _script()
    env = {"OI_MOMENTUM_DIR": str(tmp_path)}
    run_pass(tmp_path, range(170, 176), Venue(HOURS))                       # the close before froze TEST's sizes
    monkeypatch.setattr(cap, "latest", lambda root, now_ms: _stored(now_ms - 60_000))

    def never(**_k):
        raise AssertionError("a capture read whole")
    seams = dict(read=Venue(HOURS), pacer=_Pacer(), capture_read=never, post=None)
    assert s.main([], env, clock=lambda: (close_of(176) + 3 * 60_000) / 1000, **seams) == 0
    doc = json.loads((tmp_path / hp.VIEWS).read_text())
    assert (doc["close_ms"], doc["judged"], doc["not_read"]) == (close_of(176), 1, {})   # the decimals reused served
