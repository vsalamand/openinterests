"""CLOSE POSITION ON A SHORT (bug found 2026-10-14 while building lot 6b): `Trader._close` re-protects what is left
of the position, but called `_protect` without the side — a Short's remainder was judged as a Long's. Its stop was
rounded the long way (UP, one tick above the level the rules set, instead of DOWN), the « fits » comparison read a
lower trigger as worse (so a correct stop was replaced every cycle), and with no protection held the « stop
crossed » check read the mark the long way (a Short safely UNDER its stop read as crossed, and closed for that
reason). The main management path passes `short=tn.is_short(plan)`; the close path now does too."""
from __future__ import annotations

from decimal import Decimal as D

from openinterests.research.momentum_breakout.web_decide import Desk, Sessions
from tests import test_recommendations_trader as rtt
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam

#: a stop the price grid cannot hold (5 significant figures): a Short's buy-stop rounds DOWN to 3.7, a long's UP to 3.7001
STOP = "3.70005"
BASE = rtt.a_short


def short_open(tmp_path, monkeypatch):
    monkeypatch.setattr(rtt, "a_short", lambda t: dict(BASE(t), stop=STOP))
    s = rtt.ShortTN(tmp_path)
    s.confirm()
    s.tn.cycle(dt=2)
    s.tn.cycle(dt=11)
    assert s.tn.held() == -389
    return s


def ask_close(s):
    d = Desk(s.tn.sc.service, Sessions(s.tn.sc.root / "sessions.json", clock=lambda: s.tn.sc.t))
    assert d.press(s.r["id"], "close")["ok"] and d.press(s.r["id"], "close_confirm")["ok"]


def protects(s):
    return [c for c in s.tn.orders() if "trigger" in c.get("type", {})]


def test_a_short_s_remainder_keeps_a_short_s_stop_never_above_its_level(tmp_path, monkeypatch, sdk_types):
    s = short_open(tmp_path, monkeypatch)
    [first] = s.tn.stops().values()
    assert first["trigger"] <= D(STOP)                       # the main path: a Short's stop, rounded down
    s.tn.book.ioc_fraction = D("0.5")
    ask_close(s)
    s.tn.cycle()
    left = s.tn.held()
    assert -389 < left < 0
    s.tn.book.ioc_fraction = D(0)                             # the next attempts find no seller
    for _ in range(3):
        s.tn.cycle()
    [stop] = s.tn.stops().values()
    assert stop["sz"] == -left and stop["trigger"] <= D(STOP) and stop["side"] == "B"
    #: judged as a Short's once resized: kept, never replaced again cycle after cycle
    n = len(protects(s))
    for _ in range(3):
        s.tn.cycle()
    assert len(protects(s)) == n


def test_a_short_under_its_stop_is_never_closed_as_crossed_while_its_close_runs(tmp_path, monkeypatch, sdk_types):
    """No protection held (Testnet refuses the trigger), the mark 3.45 UNDER the Short's stop: the close asked runs as
    asked — it is never turned into « stop crossed before protection »."""
    monkeypatch.setattr(rtt, "a_short", lambda t: dict(BASE(t), stop=STOP))
    s = rtt.ShortTN(tmp_path)
    s.confirm()
    original = s.tn.book.order

    def refuse_triggers(name, is_buy, sz, px, order_type, reduce_only, cloid):
        if "trigger" in order_type:
            s.tn.book.calls.append({"verb": "order", "type": order_type})
            return {"status": "ok", "response": {"type": "order", "data": {
                "statuses": [{"error": "Invalid trigger price."}]}}}
        return original(name, is_buy, sz, px, order_type, reduce_only, cloid)
    s.tn.book.order = refuse_triggers
    s.tn.cycle(dt=2)
    s.tn.cycle(dt=11)
    assert s.tn.held() == -389 and not s.tn.log("close")       # the main path: under its stop, kept
    s.tn.book.ioc_fraction = D("0.5")
    ask_close(s)
    for _ in range(3):
        s.tn.cycle()
    assert not any(l.get("why") == "stop crossed before protection" for l in s.tn.log("close"))
