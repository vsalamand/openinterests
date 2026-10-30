"""ONE TARGET, FROM THE ENGINE'S RECORD TO THE ORDERS (review of #1113, 2026-10-30): the record the engine's real pass
writes in the trader's own scene — untouched — read by its list and its trade page, previewed by the Builder, sealed at
Confirm, then sent by the trader on the Testnet double: price, quantity, stop and Target equal at every hop, down to the
entry, the stop and the Target sale the double receives after the fill."""
from __future__ import annotations

import re
from decimal import Decimal as D

import pytest

from openinterests.research import recommendations as recs
from openinterests.research.momentum_breakout import quotes
from tests.engine_trade_scene import OnTheDouble
from tests.test_strategies_arming import BREAK, CONF, b_doc, reading
from tests.test_wiring_frontier import sdk_types  # noqa: F401 - fixture


def _a(order, short=False):
    if short:
        from tests.test_strategies_configuration import crit, version
        return version([crit("m.structure_abc_short", "1D", "setup")], {
            "direction": "short", "configuration": {"kind": "structure", "timeframe": "Daily", "invalidation": []},
            "entry": {"kind": "confirmation", "max_over": "0.01", "order": order}, "stop": {"kind": "c"},
            "target": {"kind": "r_multiple", "r": "2"}, "validity": {"kind": "candles", "n": "6"},
            "after_fill": {"kind": "time_exit", "n": "12"}})
    from tests.test_prepared_entry_version import _a_version
    if order is None:
        d = _a_version({"kind": "limit", "price": "at_b"})
        d["result"]["composition"]["entry"].pop("order")
        return d
    return _a_version(order)


def _sent_after_fill(s, *, at, qty, stop, target, cycles=3):
    """Filled at `at`: the position the size confirmed, its stops at the record's stop, its Target sale at the record's
    Target for the whole position."""
    s.fill_at(at, cycles)
    assert s.held() == (-qty if s.short else qty)
    stops, [sale] = s.resting(trigger=True), s.resting(trigger=False)
    assert stops and {D(str(o["trigger"])) for o in stops} == {stop}
    assert (D(str(sale["limit"])), D(str(sale["sz"]))) == (target, qty)


def _listed(text, coin="AVAX"):
    """The list line's figures for `coin`: (its limit or None, its RR)."""
    m = re.search(rf"<b>{coin}</b> · (?:Limit ([\d.]+) · )?RR ([\d.]+)", text)
    return (None if m[1] is None else D(m[1])), D(m[2])


def _issued_path(s, r, *, listed_as):
    """An issued recommendation: its list line, its trade page's figures, its sheet, the quote confirmed, the entry
    sent — each the record's."""
    entry = D(r["order"]["price"]) if r.get("order") else None
    stop, target = D(r["stop"]), D(r["target"]["price"])
    fiche = recs.as_fiche(r)
    assert (D(fiche["initial_stop"]), D(fiche["target"]["price"])) == (stop, target)
    s.notify()
    listed = [m["text"] for m in s.tn.sc.double.envoyes.values() if "Close ·" in m["text"]]
    assert listed and _listed(listed[-1]) == listed_as, (listed, s.out)
    p = s.proposal()
    s.confirm()
    q = quotes.last(s.tn.sc.approval, p["intention_id"], quotes.CONFIRMED)
    qty = D(q["qty"])
    assert D(q["stop"]) == stop
    if entry is not None:
        assert (D(str(p["limit_px"])), p["tif"], D(q["limit_px"])) == (entry, "Gtc", entry) and qty == D(str(p["quantity"]))
    s.tn.cycle(dt=2)
    [sent] = s.entries()
    assert D(str(sent["sz"])) == qty and (entry is None or D(str(sent["px"])) == entry)
    return qty, stop, target, D(q["limit_px"])


def _preview(order, short):
    from tests.test_strategies_preview_order import _row, _short
    x = _short(order) if short else _row(_a(order), reading(CONF))
    return {k: v for k, v, _ in x["plan_rows"]}


@pytest.mark.parametrize("short, order", [
    (False, {"kind": "limit", "price": "under_close", "pct": "0.02"}),     # A Long · 2 % under the close
    (True, {"kind": "limit", "price": "under_close", "pct": "0.02"}),      # A Short · 2 % above the close
])
def test_a_the_engine_s_record_is_the_order_sent_and_its_sale(tmp_path, sdk_types, monkeypatch, short, order):
    s = OnTheDouble(tmp_path, monkeypatch, _a(order, short), mark="9.6" if short else "11.1", short=short)
    s.pass_at(CONF)
    r = s.record()
    limit, stop, target = D(r["order"]["price"]), D(r["stop"]), D(r["target"]["price"])
    #: THE ENGINE'S RULE, read back from what it wrote: 2 R from the limit
    assert target == ((limit - 2 * (stop - limit)) if short else (limit + 2 * (limit - stop))).quantize(D("0.001"))
    #: THE BUILDER PREVIEW of the same version on the same close says the same figures
    got = _preview(order, short)
    assert (D(got["Limit"]), D(got["Stop"]), D(got["Target"])) == (limit, stop, target)
    qty, stop, target, _ = _issued_path(s, r, listed_as=(limit, D("2.0")))
    _sent_after_fill(s, at=limit, qty=qty, stop=stop, target=target)


def test_immediate_entry_unchanged_its_sale_at_the_record_s_target(tmp_path, sdk_types, monkeypatch):
    s = OnTheDouble(tmp_path, monkeypatch, _a(None), mark="11.1")
    s.pass_at(CONF)
    r = s.record()
    assert "order" not in r and D(r["target"]["price"]) == D("15.633")     # 2 R from the worst allowed price, as today
    #: at once, the list's RR is read at the price now (11.1), as today: 2.2
    qty, stop, target, px = _issued_path(s, r, listed_as=(None, D("2.2")))
    #: THE BOUND HOLDS, never an equality with the fill: filled at most the plan's maximum buy price
    assert s.tn.book.fills and all(D(str(f["px"])) <= D(r["entry"]["worst_entry"]) for f in s.tn.book.fills
                                   if f["coin"] == "AVAX")
    _sent_after_fill(s, at=px, qty=qty, stop=stop, target=target, cycles=1)


def _authorised_wait_sent(s, *, trigger_at):
    """A wait: the engine's record, proposed and authorised by the service; the engine's own pass at the trigger
    marks it triggered; the trader sends it."""
    line, q = s.authorise_wait()
    s.pass_at(trigger_at)
    assert any(e["kind"] == "triggered" for e in s.wait()["events"])
    s.tn.cycle()
    [sent] = s.entries()
    return line, q, sent


def test_c_on_its_trigger_s_level_the_engine_s_wait_is_the_order_sent_and_its_sale(tmp_path, sdk_types, monkeypatch):
    """C: the 6-candle high 11.1, frozen at Confirm; the limit placed on it at the trigger close (11.3 at BREAK)."""
    d = b_doc()
    d["result"]["composition"]["entry"]["order"] = {"kind": "limit", "price": "breakout_level"}
    s = OnTheDouble(tmp_path, monkeypatch, d, mark="11.0")
    s.pass_at(CONF)
    w = s.wait()
    limit, stop, target = D(w["order"]["price"]), D(w["stop"]), D(w["target"]["price"])
    assert target == (limit + 2 * (limit - stop)).quantize(D("0.001"))
    fiche = recs.as_fiche(w)
    assert (D(fiche["target"]["price"]), D(fiche["initial_stop"])) == (target, stop)
    line, q, sent = _authorised_wait_sent(s, trigger_at=BREAK)
    assert (line["order"], line["tif"], D(str(line["limit_px"]))) == ("limit", "Gtc", limit)
    assert (D(str(sent["px"])), D(str(sent["sz"]))) == (limit, D(str(line["quantity"]))) == (limit, D(q["qty"]))
    _sent_after_fill(s, at=limit, qty=D(q["qty"]), stop=stop, target=target)


def test_c_on_the_automatic_key_level_crossed_the_engine_s_record_is_the_order_sent(tmp_path, sdk_types, monkeypatch):
    """Option B: a fresh crossing of the key level, unauthorised — the engine issues the limit on the level crossed,
    placed at Confirm; its Target 2 R from that level, to the Target sale."""
    from tests.test_key_level import key_doc
    s = OnTheDouble(tmp_path, monkeypatch, key_doc(), mark="11.3", key_refs=True)
    s.pass_at(CONF)
    s.pass_at(BREAK)
    r = s.record()
    limit, stop, target = D(r["order"]["price"]), D(r["stop"]), D(r["target"]["price"])
    assert limit == D("11.2") and target == (limit + 2 * (limit - stop)).quantize(D("0.001"))
    qty, stop, target, _ = _issued_path(s, r, listed_as=(D("11.2"), D("2.0")))
    _sent_after_fill(s, at=limit, qty=qty, stop=stop, target=target)


def test_b_unchanged_sent_at_once_its_sale_two_r_from_its_fill(tmp_path, sdk_types, monkeypatch):
    s = OnTheDouble(tmp_path, monkeypatch, b_doc(), mark="11.0")
    s.pass_at(CONF)
    w = s.wait()
    assert "order" not in w
    line, q, sent = _authorised_wait_sent(s, trigger_at=BREAK)
    assert (line["order"], line["tif"]) == ("once", "Ioc") and D(str(sent["px"])) <= D(str(line["limit_px"]))
    s.tn.cycle()
    stop, fill = D(w["stop"]), D(str([f for f in s.tn.book.fills if f["coin"] == "AVAX"][-1]["px"]))
    #: THE BOUNDS HOLD, never an equality: filled at most its cap; its stop the record's
    assert fill <= D(str(line["limit_px"])) and {D(str(o["trigger"])) for o in s.resting(trigger=True)} == {stop}
    [sale] = s.resting(trigger=False)
    #: 2 R from the fill, on the grid as a sale is rounded (up: never sold below it) — B's rule, unchanged
    from openinterests.research.machine.l4.intention import SELL, representable_price
    want = representable_price(float(fill + 2 * (fill - stop)), side=SELL, sz_decimals=2, ecart=D(0))
    assert D(str(sale["limit"])) == D(str(want)) and D(w["target"]["price"]) != D(str(want))


def test_a_long_at_b_the_engine_s_record_and_preview_agree_and_the_sheet_refuses_it_as_today(tmp_path, sdk_types, monkeypatch):
    """A « at B » on the arming scene: B (12.0) stands 8 % above the confirmation close (11.1), beyond the 1 % the
    version allows (max buy 11.211). The engine issues it, its Target 2 R from B; the preview says the same figures; the
    sheet refuses it, as before this change — no order. (No frozen scene has B within reach at Confirm.)"""
    order = {"kind": "limit", "price": "at_b"}
    s = OnTheDouble(tmp_path, monkeypatch, _a(order), mark="11.1")
    s.pass_at(CONF)
    r = s.record()
    limit, stop, target = D(r["order"]["price"]), D(r["stop"]), D(r["target"]["price"])
    assert limit == D("12") and target == (limit + 2 * (limit - stop)).quantize(D("0.001"))
    got = _preview(order, False)
    assert (D(got["Limit"]), D(got["Stop"]), D(got["Target"])) == (limit, stop, target)
    s.notify()
    p = s.proposal()
    assert p.get("order") is None and "the limit 12.0 is above the plan's buy limit 11.211" in p["order_type"]
