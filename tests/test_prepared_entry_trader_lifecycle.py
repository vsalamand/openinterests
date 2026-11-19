"""THE LIFE OF A PREPARED ENTRY IN THE TRADER (Mainnet readiness plan, M3, lot P2; ratified by Vincent 2026-10-19).

An entry that rests can be filled in parts and outlive the position it opened. AT ANY EXIT, THE REMAINDER IS CANCELLED
IN THE SAME CYCLE: today `_exit` cancels only the reduce-only orders (`trader.py`, « cancel what is left »), so a
remainder of the entry would survive the exit and could fill after it — re-opening a position nobody protects.
"""
from __future__ import annotations

from decimal import Decimal as D

import pytest

from tests.test_momentum_testnet_trader import TN
from tests.test_wiring_frontier import sdk_types  # noqa: F401 - fixture
from tests.test_momentum_margin import WITHIN


def test_at_the_exit_the_entry_remainder_still_resting_is_cancelled(tmp_path, sdk_types):
    tn = TN(tmp_path)
    tn.book.ioc_fraction, tn.book.rest_remainder = D("0.5"), True
    tn.notify()
    tn.confirm()
    tn.cycle(dt=2)
    entry = tn.trader._trades()[0]["prop"]["cloid"]
    assert tn.held() == 180 and any(o["cloid"] == entry for o in tn.book.resting.values())     # the remainder rests
    tn.tick("3.10")                                                                         # through the stop
    tn.cycle()
    assert tn.held() == 0
    tn.cycle()
    assert [c for c in tn.book.calls if c["verb"] == "cancel" and c["cloid"] == entry]
    assert not any(o["cloid"] == entry for o in tn.book.resting.values())                   # nothing re-opens


def _resting_partly_filled(tmp_path):
    tn = TN(tmp_path)
    tn.book.ioc_fraction, tn.book.rest_remainder = D("0.5"), True
    tn.notify()
    tn.confirm()
    tn.cycle(dt=2)
    entry = tn.trader._trades()[0]["prop"]["cloid"]
    assert tn.held() == 180 and any(o["cloid"] == entry for o in tn.book.resting.values())
    return tn, entry


def _same_cycle(tn, entry, exit_call):
    """The cycle where the exit leaves also cancels the remainder — the exit never waits for it."""
    n = len(tn.book.calls)
    tn.cycle()
    calls = tn.book.calls[n:]
    cancel = [i for i, c in enumerate(calls) if c["verb"] == "cancel" and c["cloid"] == entry]
    out = [i for i, c in enumerate(calls) if exit_call(c)]
    return cancel, out


def test_a_close_cancels_the_entry_remainder_in_the_same_cycle(tmp_path, sdk_types):
    from tests.test_momentum_close_position import ask_close
    tn, entry = _resting_partly_filled(tmp_path)
    assert ask_close(tn)["ok"]
    cancel, out = _same_cycle(tn, entry, lambda c: c["verb"] == "order" and c["reduce_only"]
                              and c["type"] == {"limit": {"tif": "Ioc"}})
    assert cancel and out                                                    # both leave in this one cycle
    assert not any(o["cloid"] == entry for o in tn.book.resting.values())


def test_a_reduce_cancels_the_entry_remainder_in_the_same_cycle(tmp_path, sdk_types):
    from openinterests.research.momentum_breakout import moves as mv
    from tests.test_swing_target_reduce import ask
    tn, entry = _resting_partly_filled(tmp_path)
    ask(tn, mv.REDUCE, fraction="0.5")
    cancel, out = _same_cycle(tn, entry, lambda c: c["verb"] == "order" and c["reduce_only"]
                              and c["type"] == {"limit": {"tif": "Ioc"}})
    assert cancel and out
    assert not any(o["cloid"] == entry for o in tn.book.resting.values())


# -- A · a limit resting from Confirm (the recommendation's entry says « limit ») ---------------------------------------

def _prepared(tmp_path, monkeypatch, **order):
    import tests.test_recommendations_trader as RTT
    base = RTT.a_rec
    monkeypatch.setattr(RTT, "a_rec", lambda t, **over: base(t, order={"kind": "limit", "price": "3.30", **order},
                                                              **over))
    return RTT.RecTN(tmp_path)


def test_a_prepared_limit_is_sealed_exact_quoted_as_sealed_and_sent_once_with_its_stop_attached(
        tmp_path, sdk_types, monkeypatch):
    from openinterests.research.momentum_breakout import quotes
    s = _prepared(tmp_path, monkeypatch)
    p = s.proposal()
    assert (p["order"], p["tif"], p["limit_px"]) == ("limit", "Gtc", 3.3) and "send_after" not in p
    qty = D(str(p["quantity"]))
    assert qty > 0 and qty * (D("3.30") - D("3.180")) <= D(p["risk_to_stop"])            # exact, at that price
    s.confirm()
    q = quotes.last(s.tn.sc.approval, p["intention_id"], quotes.CONFIRMED)
    assert (D(q["limit_px"]), D(q["qty"]), q["tif"]) == (D("3.3"), qty, "Gtc")             # shown = sealed = sent
    s.tn.cycle(dt=2)
    [call] = [c for c in s.tn.book.calls if c["verb"] in ("bulk", "order") and not c["reduce_only"]]
    assert call["verb"] == "bulk" and call["type"] == {"limit": {"tif": "Gtc"}}
    assert (D(str(call["px"])), D(str(call["sz"]))) == (D("3.3"), qty)
    child = call["child"]
    assert child["reduce_only"] and child["order_type"]["trigger"]["tpsl"] == "sl"
    assert D(str(child["order_type"]["trigger"]["triggerPx"])) == D("3.18") and D(str(child["sz"])) == qty
    journal = s.tn.trader.ex.journal.read()
    events = [(l["event"], l.get("intent")) for l in journal if l.get("event") in ("target", "ack")]
    assert events[:3] == [("target", "open"), ("target", "attached_stop"), ("ack", None)]    # the child, before the call
    for _ in range(3):                                                                     # it rests: the trade waits
        s.tn.cycle()
    assert s.tn.held() == 0 and not s.tn.log("closed") and s.tn.log("sent")[0]["tif"] == "Gtc"
    assert not any("not confirmed" in m for m in s.tn.sent)                                # no « uncertain » alert
    trade = s.tn.trader._trades()[0]
    assert any(l.get("intent") == "attached_stop" and l["cloid"] in trade["own"] for l in journal)  # the trade's
    assert s.tn.trader._stops(trade) == []                                                 # the child is no protection
    from openinterests.research.machine import execution as X
    assert "COINA" not in X._derive(s.tn.trader.ex.journal.read())["undetermined_coins"]    # the child is attributed
    s.tn.tick("3.30")                                                                      # the price comes back
    s.tn.cycle()
    s.tn.cycle()
    assert s.tn.held() == qty
    assert any(o["reduce_only"] and o["trigger"] is not None and o.get("parent") is None
               for o in s.tn.book.resting.values())                                        # the trader's own stop
    s.tn.tick("3.10")                                                                      # through the stop
    for _ in range(4):
        s.tn.cycle()
    assert s.tn.held() == 0 and not s.tn.book.resting                                     # nothing of ours left
    assert s.tn.log("closed")


@pytest.mark.parametrize("price, why", [("3.60", "above the plan's buy limit"), ("3.10", "not above the stop")])
def test_a_prepared_limit_outside_the_plan_is_no_order(tmp_path, sdk_types, monkeypatch, price, why):
    s = _prepared(tmp_path, monkeypatch, price=price)
    [p] = [l for l in s.tn.lines("intentions.jsonl") if l.get("event") == "proposée"]
    assert "tif" not in p and why in p["order_type"]                                      # a recommendation, said why


def test_a_prepared_quote_is_the_sealed_price_and_size_exactly_or_none(tmp_path, sdk_types, monkeypatch):
    """A Profile changed since the sealing never resizes a prepared limit: the quote is refused, a new card asks."""
    from openinterests.research.momentum_breakout import quotes
    from openinterests.research.momentum_breakout import testnet as tn
    s = _prepared(tmp_path, monkeypatch)
    p = s.proposal()
    plan = s.tn.trader._plan_of(p, at_send=True)
    kw = dict(book=D("3.45"), sz_decimals=0, limit_px=p["limit_px"], free=D("1000"), bounds=WITHIN, max_leverage=10, prepared=True)
    q, why = quotes.quote(plan, sealed_qty=p["quantity"], **kw)
    assert why == "" and (D(q["limit_px"]), D(q["qty"]), q["tif"]) == (D("3.3"), D(str(p["quantity"])), "Gtc")
    assert tn.size_at(plan, 3.3, 0)[0] == D(str(p["quantity"]))
    q, why = quotes.quote(plan, sealed_qty=p["quantity"] + 1, **kw)
    assert q is None and "sealed" in why
    assert quotes.sendable(dict(q or {}, limit_px="3.3", qty=str(p["quantity"] + 1), tif="Gtc", leverage=None),
                           plan, book=D("3.45"), sz_decimals=0, free=D("1000"), bounds=WITHIN, max_leverage=10,
                           sealed_qty=p["quantity"]) != ""


# -- successive fills until the end of the entry; R frozen at the end (M3, lot P2, D1) --------------------------------

def test_successive_fills_are_each_protected_and_r_is_frozen_at_the_end_of_the_entry(tmp_path, sdk_types, monkeypatch):
    from openinterests.research import recommendations as recs
    s = _prepared(tmp_path, monkeypatch)
    p = s.proposal()
    qty = D(str(p["quantity"]))
    s.confirm()
    s.tn.cycle(dt=2)
    entry = p["cloid"]

    def stop_sizes():
        return sorted(o["sz"] for o in s.tn.book.resting.values() if o["trigger"] is not None and o.get("parent") is None)

    def declared():
        return [e for e in recs.events_of(s.tn.sc.root, s.r["id"]) if e.get("kind") == "filled"]
    s.tn.book.fill_part(entry, 100, px="3.30")
    s.tn.cycle()
    s.tn.cycle()
    assert s.tn.held() == 100 and stop_sizes() == [100]                       # each quantity filled, protected
    assert declared() == [] and not s.tn.log("entry_end")                     # the entry goes on: R not frozen
    s.tn.book.fill_part(entry, 150, px="3.25")
    s.tn.cycle()
    s.tn.cycle()
    assert s.tn.held() == 250 and stop_sizes() == [250]
    assert declared() == [] and D(s.tn.log("entry")[-1]["filled"]) == 250            # each growth noted
    s.tn.book.fill_part(entry, qty - 250, px="3.30")                          # the last part: the entry ends
    for _ in range(3):
        s.tn.cycle()
    [end] = s.tn.log("entry_end")
    assert D(end["filled"]) == qty
    avg = (D(100) * D("3.30") + D(150) * D("3.25") + (qty - 250) * D("3.30")) / qty
    [filled] = declared()                                                     # declared ONCE, at the end
    assert D(filled["size"]) == qty and D(filled["entry_price"]) == avg.quantize(D("0.00000001")).normalize()
    assert D(filled["risk_taken_usd"]) == (abs(avg - D("3.180")) * qty).quantize(D("0.01"))


def test_the_target_follows_each_growth_never_two_at_once_and_without_an_alert(tmp_path, sdk_types, monkeypatch):
    s = _prepared(tmp_path, monkeypatch)
    p = s.proposal()
    s.confirm()
    s.tn.cycle(dt=2)

    def targets():
        return sorted(o["sz"] for o in s.tn.book.resting.values() if o["trigger"] is None and o["reduce_only"])
    seen = []
    s.tn.book.fill_part(p["cloid"], 100)
    for _ in range(3):
        s.tn.cycle()
        seen.append(len(targets()))
    assert targets() == [100]
    s.tn.book.fill_part(p["cloid"], 150)
    for _ in range(4):
        s.tn.cycle()
        seen.append(len(targets()))
    assert targets() == [250]                                                  # placed again for the quantity held
    assert max(seen) <= 1                                                      # never two Targets
    assert not any("placed again" in m for m in s.tn.sent)                     # a growth is no alert


# -- the ends of a resting order: validity, GO, version, invalidation, Profile (M3, lot P2) -----------------------------

def _resting(tmp_path, monkeypatch, **over):
    import tests.test_recommendations_trader as RTT
    base = RTT.a_rec
    monkeypatch.setattr(RTT, "a_rec", lambda t, **o: base(t, order={"kind": "limit", "price": "3.30"}, **{**o, **over}))
    s = RTT.RecTN(tmp_path)
    s.confirm()
    s.tn.cycle(dt=2)
    assert any(o["cloid"] == s.proposal()["cloid"] for o in s.tn.book.resting.values())
    return s


def _ends(s, why, dt=11):
    entry = s.proposal()["cloid"]
    for _ in range(4):
        s.tn.cycle(dt=dt)
    [cancel] = s.tn.log("entry_cancel")
    assert why in cancel["why"]
    assert [c for c in s.tn.book.calls if c["verb"] == "cancel" and c["cloid"] == entry]
    assert not any(o["cloid"] == entry for o in s.tn.book.resting.values())           # read terminal at the exchange
    assert s.tn.held() == 0 and s.tn.log("closed")                                     # nothing held, the trade ends


def test_a_resting_order_ends_with_its_validity(tmp_path, sdk_types, monkeypatch):
    from openinterests.research.paper.model import utc
    s = _resting(tmp_path, monkeypatch)
    import tests.test_recommendations_trader as RTT  # noqa: F401
    p = s.proposal()
    from openinterests.research.machine.l4.approved_order import millisecondes
    s.tn.sc.t = millisecondes(p["not_after"]) // 1000 + 1
    assert utc(s.tn.sc.t) > p["not_after"]
    _ends(s, "validity ended")


def test_a_resting_order_ends_with_the_go(tmp_path, sdk_types, monkeypatch):
    from openinterests.research.paper.model import utc
    s = _resting(tmp_path, monkeypatch)
    s.tn.write_go(not_after=utc(s.tn.sc.t + 5))
    _ends(s, "orders are not authorized")


def test_a_resting_order_ends_with_its_version_out_of_service(tmp_path, sdk_types, monkeypatch):
    from tests.test_recommendations_trader import _register
    s = _resting(tmp_path, monkeypatch)
    _register(s.tn.sc.root, ("deactivate", 1))
    _ends(s, "not in service")


def test_a_resting_order_ends_with_its_configuration_invalidated(tmp_path, sdk_types, monkeypatch):
    import json
    s = _resting(tmp_path, monkeypatch)
    path = s.tn.sc.root / "recommendations" / f"{s.r['id']}.json"
    rec = json.loads(path.read_text())
    rec["events"] = [{"kind": "setup_invalidated", "why": "Daily close 3.10 under C 3.18"}]
    path.write_text(json.dumps(rec))
    _ends(s, "setup invalidated")


def test_a_resting_order_ends_when_the_profile_no_longer_gives_its_size_never_resized(tmp_path, sdk_types,
                                                                                    monkeypatch):
    from tests.profile_scene import set_profile
    s = _resting(tmp_path, monkeypatch)
    set_profile(s.tn.sc.root, "20000")
    _ends(s, "profile no longer gives the sealed size")
    assert not [c for c in s.tn.book.calls if c["verb"] in ("bulk", "order") and not c["reduce_only"]][1:]


def test_a_partly_filled_order_ending_keeps_its_position_managed(tmp_path, sdk_types, monkeypatch):
    from openinterests.research.paper.model import utc
    s = _resting(tmp_path, monkeypatch)
    s.tn.book.fill_part(s.proposal()["cloid"], 100)
    s.tn.cycle()
    s.tn.write_go(not_after=utc(s.tn.sc.t + 5))
    for _ in range(4):
        s.tn.cycle()
    assert s.tn.log("entry_cancel") and s.tn.held() == 100                              # the rest cancelled, held kept
    assert any(o["trigger"] is not None and o.get("parent") is None and o["sz"] == 100
               for o in s.tn.book.resting.values())                                     # still protected
    [end] = s.tn.log("entry_end")
    assert D(end["filled"]) == 100                                                      # the entry ends at what filled


# -- independent review of #1072 – #1075 (2026-10-20) -------------------------------------------------------------------

def test_a_first_fill_found_in_the_cycle_its_order_ends_is_protected_before_the_remainder_is_cancelled(
        tmp_path, sdk_types, monkeypatch):
    """Objection 1: the fill and the end in the SAME cycle — our stop rests for the quantity filled before the
    parent's cancel, which takes its child with it."""
    from openinterests.research.paper.model import utc
    s = _resting(tmp_path, monkeypatch)
    entry = s.proposal()["cloid"]
    s.tn.book.fill_part(entry, 100)
    s.tn.write_go(not_after=utc(s.tn.sc.t + 5))
    n = len(s.tn.book.calls)
    s.tn.cycle()                                                              # one cycle: the fill found, the GO over
    calls = s.tn.book.calls[n:]
    stop = next(i for i, c in enumerate(calls) if c["verb"] == "order" and c["reduce_only"]
                and "trigger" in c["type"])
    cancel = next(i for i, c in enumerate(calls) if c["verb"] == "cancel" and c["cloid"] == entry)
    assert stop < cancel and D(str(calls[stop]["sz"])) == 100                 # protected first, for what filled


def test_a_cancel_decided_goes_on_to_the_terminal_state_even_if_its_reason_goes(tmp_path, sdk_types, monkeypatch):
    """Objection 2: the Profile changed (the cancel decided), the first cancel without effect, the Profile set back —
    the cancel goes on until the order is read terminal; the authorisation is never re-armed."""
    from tests.profile_scene import set_profile
    s = _resting(tmp_path, monkeypatch)
    entry = s.proposal()["cloid"]
    s.tn.book.cancel_noop.add(entry)
    set_profile(s.tn.sc.root, "20000")
    s.tn.cycle()
    assert s.tn.log("entry_cancel")
    set_profile(s.tn.sc.root, "10000")                                       # the reason is gone
    for _ in range(3):
        s.tn.cycle(dt=61)
    tries = [c for c in s.tn.book.calls if c["verb"] == "cancel" and c["cloid"] == entry]
    assert len(tries) >= 3                                                    # still cancelling
    s.tn.book.cancel_noop.clear()
    for _ in range(3):
        s.tn.cycle(dt=61)
    assert not any(o["cloid"] == entry for o in s.tn.book.resting.values()) and s.tn.log("closed")
    assert len([c for c in s.tn.book.calls if c["verb"] in ("bulk", "order") and not c["reduce_only"]]) == 1


# -- the restart (M3, lot P2): an authorisation survives it; nothing doubled; an end passed meanwhile, ended ------------

def test_a_prepared_limit_confirmed_while_the_trader_was_stopped_is_sent_at_its_restart(tmp_path, sdk_types,
                                                                                         monkeypatch):
    """« Confirmed while the trader was not running » is the immediate path's rule: its price is gone. A prepared
    limit's price IS the order: still valid, it leaves at the restart, every check of the send applied."""
    s = _prepared(tmp_path, monkeypatch)
    s.tn.trader.close()
    s.confirm()
    s.tn.sc.t += 600
    s.tn.trader = s.tn.new_trader()
    s.tn.trader.open_campaign()
    s.tn.trader.cycle()
    assert [c["verb"] for c in s.tn.book.calls if c["verb"] in ("bulk", "order")] == ["bulk"]
    assert not s.tn.log("no_trade")


def test_a_restart_with_an_order_resting_doubles_nothing_and_ends_what_expired_meanwhile(tmp_path, sdk_types,
                                                                                          monkeypatch):
    from openinterests.research.machine.l4.approved_order import millisecondes
    s = _resting(tmp_path, monkeypatch)
    entry = s.proposal()["cloid"]
    s.tn.restart()
    for _ in range(3):
        s.tn.cycle()
    assert len([c for c in s.tn.book.calls if c["verb"] in ("bulk", "order") and not c["reduce_only"]]) == 1
    assert any(o["cloid"] == entry for o in s.tn.book.resting.values())          # still resting, read as it is
    s.tn.trader.close()
    s.tn.sc.t = millisecondes(s.proposal()["not_after"]) // 1000 + 3600           # its validity ends while stopped
    s.tn.trader = s.tn.new_trader()
    s.tn.trader.open_campaign()
    for _ in range(4):
        s.tn.cycle()
    assert "validity ended" in s.tn.log("entry_cancel")[0]["why"]
    assert not any(o["cloid"] == entry for o in s.tn.book.resting.values()) and s.tn.log("closed")


def test_an_order_of_the_contract_s_form_has_no_validity_its_events_alone_end_it(tmp_path, sdk_types, monkeypatch):
    """Builder cadrage 42, § 2, « le cycle sans durée »: a limit of a version in the contract's form is GTC — past what
    would have been its validity, it still rests; its contract's ends alone cancel it (`test_contract_ends`)."""
    from openinterests.research.paper.model import utc
    import tests.test_recommendations_trader as RTT
    base = RTT.a_rec
    #: what would have been its validity: an hour after the scene's instant, well within the campaign's GO
    monkeypatch.setattr(RTT, "a_rec", lambda t, **o: base(
        t, order={"kind": "limit", "price": "3.30"}, ends={"contract": True, "fails": []},
        valid_until=utc(t + 3600), valid_until_ms=(t + 3600) * 1000, **o))
    s = RTT.RecTN(tmp_path)
    s.confirm()
    s.tn.cycle(dt=2)
    p = s.proposal()
    assert any(o["cloid"] == p["cloid"] for o in s.tn.book.resting.values())
    from openinterests.research.machine.l4.approved_order import millisecondes
    s.tn.sc.t = millisecondes(p["not_after"]) // 1000 + 1
    for _ in range(4):
        s.tn.cycle(dt=11)
    assert [x["why"] for x in s.tn.log("entry_cancel")] == []
    assert any(o["cloid"] == p["cloid"] for o in s.tn.book.resting.values())
