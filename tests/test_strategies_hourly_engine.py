"""THE HOURLY ENGINE, LOT 5a (timeframe mandate §3.2–§3.7, §4; proofs 1 and 4 in part): one pass per hour, each
version judged at the closes of its own units, on a simulated exchange serving the hand-derived scene of
`test_strategies_arming` — the Daily A–B–C (A 8.0, B 12.0, C 9.0) confirmed at 00:00, then 1h candles flat at 11.0
until one closes 11.3 above the high of the six before.

- what a version judges at a close: its configuration's unit, its entry's, or nothing — a version before at the 4h
  close only, as always;
- the configuration armed at its close issues nothing; the first 1h close above the high after it issues ONE
  recommendation, its identity the structure and that close, its configuration recorded;
- one open recommendation at a time per configuration: a second trigger is held while the first is to decide,
  issued again once it is declined; a fill consumes the configuration; a trade running on the market holds it;
- a configuration confirmed before the activation is not armed: nothing is inherited;
- Scan now arms and enters in one request, under the pass's identity."""
from __future__ import annotations

import json
from decimal import Decimal as D

import pytest

from openinterests.research import recommendations as recs
from openinterests.research.momentum_breakout import candles as cd
from openinterests.research.momentum_breakout import record as rec
from openinterests.research.strategies import document as sdoc
from openinterests.research.strategies import engine, momentum, store
from tests.test_strategies_arming import BREAK, CONF, H, _k, b_doc, daily

DAY = engine.DAY


def hours(until: int, ups=(BREAK - H,)) -> list:
    """1h candles flat at 11.0, each opening in `ups` a breakout one step above the last (11.3, 11.6…), and the
    candle opening at `until` forming, far above: never read."""
    out, level = [], D("11.0")
    for t in range(CONF - 300 * H, until + H, H):
        if t in ups:
            level += D("0.3")
            out.append(_k(t, level + D("0.05"), D("10.9"), level, D("11.0")))
        else:
            out.append(_k(t, D("11.1") if level == D("11.0") else level, D("10.9"), D("11.0") if level == D("11.0") else level))
    out[-1] = _k(until, 99, 10, 98)
    return out


def exchange(T, ups=(BREAK - H,)):
    """Hyperliquid, simulated at the hour `T`: the scene's Daily and 1h candles, no 4h one served."""
    def read(coin, interval, start, end, pacer=None):
        if interval == "1d":
            return daily()
        if interval == "1h":
            return hours(T, ups)
        raise cd.Unavailable("4h candles not served")

    def contexts(pacer=None, sizes=False):
        return {"t_ms": T + 60_000, "ctx": {"AVAX": ("1", "11", "11", "0", "1000000000")}, "sizes": {"AVAX": 2}}
    return read, contexts


@pytest.fixture
def root(tmp_path, monkeypatch):
    store.seed(tmp_path)
    (tmp_path / "capital.json").write_text(json.dumps({"reference_usd": "500", "set_at": "2026-09-01T00:00:00.000Z"}))
    store.deactivate(tmp_path, momentum.ID, now="2026-09-01T00:00:00.000Z")
    #: A VERSION ON ITS UNITS' CLOSES is activated once the hourly engine is delivered whole (lot 5): until then, these
    #: scenes put one in service past the Builder's guard
    monkeypatch.setattr(store, "cadence", lambda v: None)
    return tmp_path


def put_in_service(root, ident="pullback", at_ms=CONF - DAY, d=None):
    store.create(root, ident=ident, name=ident.capitalize(), rules=sdoc.rules(d or b_doc()), now=rec.iso(at_ms))
    store.save(root, ident, now=rec.iso(at_ms))
    store.activate(root, ident, now=rec.iso(at_ms))


def pass_at(root, T, ups=(BREAK - H,), approval=None) -> dict:
    read, contexts = exchange(T, ups)
    return engine.pass_close(root, now_ms=T + 120_000, read=read, contexts=contexts, oi_at=lambda c, t: (None, None),
                             approval=approval)


def test_what_a_version_judges_at_each_close():
    four_to_1h = b_doc()
    four_to_1h["result"]["composition"]["configuration"]["timeframe"] = "4h"
    daily_alone = b_doc()
    daily_alone["result"]["composition"]["entry"] = {"kind": "confirmation", "max_over": "0.01"}
    for d, at in ((b_doc(), {0: "configuration", 1: "entry", 4: "entry"}),
                  (four_to_1h, {0: "configuration", 1: "entry", 4: "configuration"}),
                  (daily_alone, {0: "configuration", 1: None, 4: None}),
                  (momentum.version(6), {0: "configuration", 1: None, 4: "configuration"})):
        assert {h: engine.due(d, CONF + h * H) for h in at} == at


def test_armed_at_its_close_then_entered_once_on_the_first_1h_close_above_the_high(root):
    put_in_service(root)
    for T in range(CONF, BREAK, H):
        out = pass_at(root, T)
        assert out["status"] == "done" and out["issued"] == 0, T
    assert [s["judged"] for s in pass_at(root, BREAK)["strategies"]] == ["entry"]
    [r] = engine.recommendations(root)
    assert r["id"].startswith("pullback--mbs-AVAX-") and r["id"].endswith(f"-e{BREAK}") and r["close"] == rec.iso(BREAK)
    c = r["configuration"]
    assert (c["kind"], c["timeframe"], c["confirmed_ms"], c["entry_ms"], c["invalidation"]) == (
        "structure", "Daily", CONF, BREAK, [])
    assert (c["structure"]["entry"], c["structure"]["low"]) == ("12.0", "9.0")
    assert (r["entry"]["reference_price"], r["stop"], r["trigger"]["timeframe"]) == ("11.3", "8.9999", "1h")
    assert [c["close_ms"] for c in engine.closes(root)] == list(range(CONF, BREAK + H, H))


def _decline(approval, rid, n):
    """The approval's registers: the recommendation proposed as the attempt `i{n}`, then declined."""
    from openinterests.research.machine.l4 import registry
    for name, body in (("intentions.jsonl", {"event": "proposée", "intention_id": f"i{n}", "strategy_id": "rec:x",
                                             "objective": f"recommendation {rid} · Pullback v1 abc"}),
                       ("decisions.jsonl", {"event": "refusée", "intention_id": f"i{n}"})):
        w = registry.Writer(approval / name)
        try:
            w.append(body)
        finally:
            w.close()


def test_a_close_missed_is_one_a_version_in_service_judges(root):
    """A 1h entry: every hour is judged, so every hour without a pass is missed — never caught up."""
    put_in_service(root)
    pass_at(root, CONF)
    assert pass_at(root, BREAK)["issued"] == 1
    assert [c["status"] for c in engine.closes(root)] == ["done"] + ["missed"] * 4 + ["done"]


def test_one_open_recommendation_per_configuration_then_declined_issued_again(root, tmp_path_factory):
    approval = tmp_path_factory.mktemp("approval")
    put_in_service(root)
    ups = (BREAK - H, BREAK + H)                            # a second breakout, at BREAK + 2h
    pass_at(root, CONF, ups, approval)
    pass_at(root, BREAK, ups, approval)
    out = pass_at(root, BREAK + 2 * H, ups, approval)
    assert out["issued"] == 0
    assert out["not_issued"]["pullback"]["AVAX"] == "a recommendation of this configuration is still open"
    [first] = engine.recommendations(root)
    _decline(approval, first["id"], 1)
    assert recs.outstanding(root, approval, first, now_ms=BREAK + 3 * H) is False
    ups += (BREAK + 2 * H,)
    assert pass_at(root, BREAK + 3 * H, ups, approval)["issued"] == 1
    assert sorted(r["id"][-15:] for r in engine.recommendations(root)) == sorted([f"-e{BREAK}", f"-e{BREAK + 3 * H}"])


def test_a_fill_consumes_the_configuration(root):
    put_in_service(root)
    ups = (BREAK - H, BREAK + H)
    pass_at(root, CONF, ups)
    pass_at(root, BREAK, ups)
    [r] = engine.recommendations(root)
    recs.note(root, r["id"], {"kind": "filled", "intention_id": "i1", "at_ms": BREAK + 600_000})
    recs.note(root, r["id"], {"kind": "exit", "intention_id": "i1", "at_ms": BREAK + H})
    out = pass_at(root, BREAK + 2 * H, ups)
    assert out["issued"] == 0 and out["not_issued"]["pullback"]["AVAX"] == "the configuration was consumed by a fill"


def test_a_trade_running_on_the_market_holds_the_entry(root):
    put_in_service(root)
    other = {"schema": engine.SCHEMA, "id": "other--AVAX-1", "instrument": "AVAX", "status": "open", "valid_until_ms": 0,
             "strategy": {"id": "other", "version": 1}, "issued_at": rec.iso(CONF), "events": []}
    (root / engine.DIR).mkdir(exist_ok=True)
    (root / engine.DIR / "other--AVAX-1.json").write_text(json.dumps(other))
    recs.note(root, other["id"], {"kind": "filled", "intention_id": "i9", "at_ms": CONF})
    pass_at(root, CONF)
    out = pass_at(root, BREAK)
    assert out["issued"] == 0 and out["not_issued"]["pullback"]["AVAX"] == "a trade runs on AVAX"


def test_a_configuration_confirmed_before_the_activation_is_not_armed(root):
    put_in_service(root, at_ms=CONF + H)
    assert pass_at(root, BREAK)["issued"] == 0                              # nothing armed since the activation
    read, contexts = exchange(BREAK)
    out = engine.scan_now(root, "pullback", ["AVAX"], now_ms=BREAK + 60_000, read=read, contexts=contexts,
                          oi_at=lambda c, t: (None, None))
    assert out["issued"] == 0
    assert out["not_issued"]["pullback"]["AVAX"] == (
        f"configuration confirmed {rec.iso(CONF)}, before the strategy's activation")


def test_scan_now_arms_and_enters_in_one_request_under_the_pass_s_identity(root):
    put_in_service(root)
    read, contexts = exchange(BREAK)
    out = engine.scan_now(root, "pullback", ["avax"], now_ms=BREAK + 37 * 60_000, read=read, contexts=contexts,
                          oi_at=lambda c, t: (None, None))
    assert (out["issued"], out["close_ms"]) == (1, BREAK)
    assert pass_at(root, BREAK)["issued"] == 0 and len(engine.recommendations(root)) == 1


def test_outstanding_until_the_last_attempt_ended(root, tmp_path_factory):
    put_in_service(root)
    pass_at(root, CONF)
    pass_at(root, BREAK)
    [r] = engine.recommendations(root)
    approval = tmp_path_factory.mktemp("approval")
    assert recs.outstanding(root, None, r, now_ms=BREAK) is True               # no approval folder: unknown
    assert recs.outstanding(root, approval, r, now_ms=BREAK) is True           # never proposed: to decide
    _decline(approval, r["id"], 1)
    assert recs.outstanding(root, approval, r, now_ms=BREAK) is False


def test_the_rule_after_the_fill_is_on_the_configuration_s_unit_not_the_entry_s(root):
    """Timeframe mandate §1: choosing a 1H entry moves none of the plan's durations — the time exit counts Daily
    candles, as the Builder says it (« 10 × Daily »); the record carried « 10 × 1h »."""
    d = b_doc()
    d["result"]["composition"]["after_fill"] = {"kind": "time_exit", "n": "10"}
    put_in_service(root, d=d)
    pass_at(root, CONF)
    pass_at(root, BREAK)
    [r] = engine.recommendations(root)
    assert r["exit_rule"] == {"kind": "time_exit", "n": 10, "timeframe": "Daily"}
