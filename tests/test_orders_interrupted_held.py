"""AN INTERRUPTED ENTRY'S CLEANUP OVER A POSITION HELD (Vincent, 2026-11-21: « je retiens le maintien des stops qui
protègent effectivement la position actuelle, même ouverte ailleurs. Affiche la couverture réelle et n'adopte pas
silencieusement l'ancien plan pour cette nouvelle position »). An entry stopped after its protections — its browser gone,
or refused at its relay — has what it placed removed before any other gesture; a position held on its market meanwhile,
on the side its stop closes, keeps that stop: only its other orders are removed. Nothing of the entry's plan becomes the
position's: no record written, the position drawn from what Hyperliquid holds. Over the double
(`tests/test_orders_relay.Hyperliquid`), the page's loop played (`tests/test_orders_sequences.run`)."""
from __future__ import annotations

from decimal import Decimal as D

import pytest

from openinterests.orders import sequences as SQ
from tests.test_orders_limit import LimitDesk
from tests.test_orders_relay import A, enable, t  # noqa: F401 — the fixture
from tests.test_orders_sequences import Desk, kinds, own, run, step
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam


@pytest.fixture
def s(t):  # noqa: F811
    t.desk = Desk()
    enable(t)
    t.hl_.sent.clear()
    return t


def _protected_then_held(s, size, entry="10.5"):
    """The leverage and the protections placed; the browser gone; a position opened elsewhere on AVAX."""
    step(s, "enter"), step(s, "enter")
    assert sorted(o["tpsl"] for o in s.hl_.resting.values()) == ["sl", "tp"]
    s.clock_.t += 60
    s.hl_.position, s.hl_.entry = D(size), D(entry)


def _stop_cloid(s):
    return own(s).sequence()["cloids"]["stop"]


def test_a_long_held_elsewhere_keeps_the_interrupted_entry_s_stop_its_target_removed(s):
    _protected_then_held(s, "2")
    stop = _stop_cloid(s)
    assert run(s, "enter", coin="BTC") == (200, {"done": True, "say": "Not placed"})
    assert kinds(s)[2:] == ["cancel"]                               # its Target only
    assert [(o["c"], o["tpsl"], o["pos"]) for o in s.hl_.resting.values()] == [(stop, "sl", True)]
    #: THE OLD PLAN NEVER ADOPTED: no record of it for this position — its view drawn from Hyperliquid's orders
    assert own(s).sequence() is None and own(s).opened("AVAX") is None


def test_a_short_held_elsewhere_is_not_protected_by_a_long_s_stop_both_removed(s):
    _protected_then_held(s, "-2")
    assert run(s, "enter", coin="BTC") == (200, {"done": True, "say": "Not placed"})
    #: ITS STOP AND TARGET IN ONE CANCEL (framing 66, revision 3)
    assert kinds(s)[2:] == ["cancel"] and s.hl_.resting == {} and own(s).opened("AVAX") is None
    assert len(s.hl_.sent[2]["action"]["cancels"]) == 2


def test_flat_both_removed_as_before(s):
    _protected_then_held(s, "0")
    assert run(s, "enter", coin="BTC") == (200, {"done": True, "say": "Not placed"})
    assert kinds(s)[2:] == ["cancel"] and s.hl_.resting == {} and len(s.hl_.sent[2]["action"]["cancels"]) == 2


def test_an_entry_refused_at_its_relay_over_a_position_opened_meanwhile_keeps_its_stop(s):
    """Not interrupted: its entry's checks replayed at the relay refuse it (§6.4) — the same cleanup."""
    step(s, "enter"), step(s, "enter")
    stop = _stop_cloid(s)
    s.desk.why = "Refused at its relay"
    s.hl_.position, s.hl_.entry = D("2"), D("10.5")
    status, out = run(s, "enter")
    assert status == 200 and out["done"] and out["say"] != "Not filled"
    assert [o["c"] for o in s.hl_.resting.values()] == [stop] and own(s).opened("AVAX") is None


def test_a_limit_s_lone_stop_kept_over_a_position_held_nothing_sent(t):  # noqa: F811
    """A limit's protection is its stop alone (lot L3): kept, the cleanup sends nothing and ends."""
    t.desk = LimitDesk()
    enable(t)
    t.hl_.sent.clear()
    step(t, "enter"), step(t, "enter")
    assert [o["tpsl"] for o in t.hl_.resting.values()] == ["sl"]
    t.clock_.t += 60
    t.hl_.position, t.hl_.entry = D("2"), D("10.5")
    sent = len(t.hl_.sent)
    assert run(t, "enter", coin="BTC", quote="q2")[1]["done"]
    assert len(t.hl_.sent) == sent and len(t.hl_.resting) == 1 and own(t).sequence() is None
    assert own(t).opened("AVAX") is None


def test_the_rule_is_the_removal_s_own_list_what_is_given_to_sign_and_relayed_agree():
    """`leftover` is what `ready`, `action` and `still` remove — the step given to sign and its relay judge alike."""
    seq = dict(SQ.entry({"coin": "AVAX", "long": True, "qty": "1", "limit": "10.6", "stop": "10", "target": "12",
                         "leverage": 3, "quote": "q"}, 0), step=SQ.UNPROTECT, say=SQ.NOT_PLACED)
    c = seq["cloids"]
    seq["placed"] = [c["stop"], c["target"]]
    listed = {1: {"cloid": c["stop"], "pos": True, "sl": True, "tp": False, "b": False, "sz": "0", "px": "10"},
              2: {"cloid": c["target"], "pos": True, "sl": False, "tp": True, "b": False, "sz": "0", "px": "12"}}
    assert SQ.leftover(seq, {"listed": listed, "position": D("2")}) == [2]
    assert SQ.leftover(seq, {"listed": listed, "position": D("-2")}) == [1, 2]
    assert SQ.leftover(seq, {"listed": listed, "position": D(0)}) == [1, 2]
    #: A STOP NOT THE POSITION'S OWN (never placed so by an entry): it does not cover the position — removed
    loose = {**listed, 1: dict(listed[1], pos=False)}
    assert SQ.leftover(seq, {"listed": loose, "position": D("2")}) == [1, 2]
    #: ITS SIDE AS LISTED NOW, never the plan's (Codex adversarial review of bd5fdd70: modified elsewhere, its cloid kept):
    #: a buy stop over a long removed; the same, over a short it now protects, kept; a side unread, removed
    bought = {**listed, 1: dict(listed[1], b=True)}
    assert SQ.leftover(seq, {"listed": bought, "position": D("2")}) == [1, 2]
    assert SQ.leftover(seq, {"listed": bought, "position": D("-2")}) == [2]
    assert SQ.leftover(seq, {"listed": {**listed, 1: dict(listed[1], b=None)}, "position": D("2")}) == [1, 2]
    #: A TARGET MODIFIED UNDER THE STOP'S CLOID (a role changed elsewhere): not a stop — removed
    assert SQ.leftover(seq, {"listed": {**listed, 1: dict(listed[1], sl=False, tp=True)}, "position": D("2")}) == [1, 2]
    #: « CLOSE » AND « SET STOP » UNCHANGED: a close removes every TP/SL of the position; « Set stop » ends « Stop set »
    assert SQ.leftover(dict(seq, kind="close"), {"listed": listed, "position": D("2")}) == [1, 2]


def test_the_position_s_view_shows_the_stop_kept_as_it_rests_and_nothing_of_the_old_plan(tmp_path, monkeypatch,
                                                                                        sdk_types):  # noqa: F811
    """« Affiche la couverture réelle »: the position held elsewhere drawn from Hyperliquid — before the cleanup, what
    rests (the entry's stop and Target); after it, its stop alone, no Target, its risk to that stop; never « Set stop »
    nor the entries paused while it protects; no record, never the entry's « Stop triggered » read by its cloid."""
    from openinterests.orders import state as ST
    from tests.test_asset_page import scene
    from tests.test_orders_desk import B, _as_b, _enabled, _signed_in, rows
    s = _signed_in(scene(tmp_path), monkeypatch)
    _enabled(s)
    seq = SQ.entry({"coin": "AVAX", "long": True, "qty": "1", "limit": "10.6", "stop": "10", "target": "12",
                    "leverage": 3, "quote": "q"}, 0)
    c, own_ = seq["cloids"], ST.State(s.root, B, "testnet")
    own_.begin(dict(seq, step=SQ.ENTRY, placed=[c["stop"], c["target"]], until=0))     # interrupted
    s.hl.position, s.hl.entry = D("2"), D("10.5")                                       # opened elsewhere
    s.hl.resting = {1: {"c": c["stop"], "tpsl": "sl", "px": "10", "b": False, "pos": True},
                    2: {"c": c["target"], "tpsl": "tp", "px": "12", "b": False, "pos": True}}
    before = _as_b(s, s.desk.asset_view, "AVAX")["panel"]
    got = rows(before)
    #: EACH LEVEL ITS P&L BEFORE ITS PRICE (framing 88, C17)
    assert (got["Stop"], got["Target"], got["Risk"], got["Size"]) == ("−$1.00 $10.000", "+$3.00 $12.000", "$1.00",
                                                                     "2 AVAX · $21")
    del s.hl.resting[2]                                                                 # the cleanup's one cancel
    own_.put(None, was=own_.sequence(), say=SQ.NOT_PLACED)
    after = _as_b(s, s.desk.asset_view, "AVAX")["panel"]
    got = rows(after)
    assert (got["Stop"], got["Target"], got["RR"], got["Risk"]) == ("−$1.00 $10.000", "Set Target ›", "—", "$1.00")
    assert not [x for x in ("Set stop", "New orders paused", "Stop triggered", "Continue", "Placing order") if x in after]
    assert own_.opened("AVAX") is None and s.desk.trading.paused(B) == ""


def _given_then(s, between):
    """The entry's step given to sign; `between` done before its relay; relayed; its expiry passed: what it ends with."""
    from openinterests.orders import relay as RL
    from tests.test_orders_relay import call, fetch, sign
    gid = "d" * 32
    step(s, "enter", gid=gid), step(s, "enter", gid=gid)
    stop = _stop_cloid(s)
    x = call(s, RL.PREPARE_PATH, {"coin": "AVAX", "gesture": "enter", "quote": "q1", "gid": gid})[1]
    assert x["step"] == SQ.ENTRY
    given = fetch(s, x["id"])[1]
    between(s, given)
    r = call(s, RL.RELAY_PATH, {"id": x["id"], "signature": sign(s, x["id"])})[1]
    s.clock_.t += 27
    return stop, r, run(s, "enter", gid=gid)


def _limit(t):  # noqa: F811
    t.desk = LimitDesk()
    return t


@pytest.mark.parametrize("kind", ("market", "limit"))
def test_a_position_opened_elsewhere_before_the_entry_s_relay_is_never_taken_for_its_own(s, kind):
    """Codex adversarial review of bd5fdd70: refused at its relay (a position now on its market), its signature perhaps
    posted by the page — past its expiry, its order read by its cloid: never received, so not its own. Not « placed »:
    no record of its plan; its Target removed, its stop kept over the position it protects."""
    if kind == "limit":
        _limit(s)

    def elsewhere(s, _given):
        s.hl_.position, s.hl_.entry = D("2"), D("10.5")
    stop, r, (status, out) = _given_then(s, elsewhere)
    assert r.get("wait") and status == 200 and out["done"] and out["say"] not in SQ.PLACED
    assert own(s).opened("AVAX") is None and own(s).sequence() is None
    assert [o["c"] for o in s.hl_.resting.values()] == [stop] and s.hl_.position == D("2")


def test_an_entry_posted_by_its_page_after_its_relay_refused_it_and_filled_is_its_own(s):
    """The counter-case: refused at the relay, its signature posted to Hyperliquid by the page, filled — its order says
    so by its cloid: its own, its record written, its protections kept; THE REFUSAL'S REASON SAID (the framing's « Règle
    de remise en ordre d'une entrée », rule 4: what filled kept, the reason said — never « placed » in silence)."""
    def page_posts(s, given):
        s.desk.why = "Refused at its relay"
        s.hl_._apply(given["action"])
    _stop, r, (status, out) = _given_then(s, page_posts)
    assert r.get("wait") and (status, out) == (200, {"done": True, "say": "Refused at its relay"})
    assert own(s).opened("AVAX")["stop"] == "10" and len(s.hl_.resting) == 2 and s.hl_.position == D("1.5")


def test_an_ioc_answered_unfilled_while_a_position_opened_elsewhere_is_not_its_own(s):
    """Its answer read — « could not immediately match » —, a position on its market all the same: not its own."""
    step(s, "enter"), step(s, "enter")
    stop = _stop_cloid(s)
    exchange = s.hl_.exchange

    def unfilled_meanwhile(p):
        if p["action"]["type"] == "order" and p["action"]["grouping"] == "na":
            s.hl_.fill = D(0)
            got = exchange(p)
            s.hl_.position, s.hl_.entry = D("2"), D("10.5")
            return got
        return exchange(p)
    s.hl_.exchange = unfilled_meanwhile
    status, out = run(s, "enter")
    assert (status, out["say"]) == (200, "Not filled") and own(s).opened("AVAX") is None
    assert [o["c"] for o in s.hl_.resting.values()] == [stop]


@pytest.mark.parametrize("kind", ("market", "limit"))
def test_its_order_filled_then_a_position_on_the_other_side_is_never_its_own(s, kind):
    """Codex adversarial re-pass on 4525f251: its answer lost, its order filled — then closed and a short opened
    elsewhere before its recovery. Its order says « filled », the position held is not its plan's: nothing written."""
    if kind == "limit":
        _limit(s)
        s.hl_.fill_gtc = D("1.5")
    gid = "e" * 32
    step(s, "enter", gid=gid), step(s, "enter", gid=gid)
    s.hl_.lose = {"order"}
    assert step(s, "enter", gid=gid)[1]["wait"] > 0
    assert s.hl_.position == D("1.5")
    s.hl_.lose, s.hl_.position, s.hl_.entry = set(), D("-2"), D("10.5")     # closed, a short opened elsewhere
    s.clock_.t += 27
    status, out = run(s, "enter", gid=gid)
    assert status == 200 and out["done"] and out["say"] not in SQ.PLACED
    assert own(s).opened("AVAX") is None and own(s).sequence() is None
    assert all(o["tpsl"] != "sl" or o["b"] for o in s.hl_.resting.values())    # a long's stop never left over a short


def test_a_limit_filled_whole_its_answer_read_then_a_short_opened_elsewhere_is_not_its_own(s):
    """Codex adversarial pass on d206d8d9: its answer « filled » read, the long closed and a short opened elsewhere
    before its read-back — the old long plan never written for the short."""
    _limit(s)
    s.hl_.fill_gtc = D("1.5")
    step(s, "enter"), step(s, "enter")
    exchange = s.hl_.exchange

    def reversed_meanwhile(p):
        got = exchange(p)
        if p["action"]["type"] == "order" and p["action"]["grouping"] == "normalTpsl":
            s.hl_.position, s.hl_.entry = D("-2"), D("10.5")
        return got
    s.hl_.exchange = reversed_meanwhile
    status, out = run(s, "enter")
    assert status == 200 and out["done"] and out["say"] not in SQ.PLACED
    assert own(s).opened("AVAX") is None and own(s).sequence() is None


def _elsewhere(s, signed):
    """A fill made elsewhere on AVAX: the position moves by `signed`, recorded as Hyperliquid states it."""
    s.hl_._fill(D(signed))


@pytest.mark.parametrize("kind", ("market", "limit"))
@pytest.mark.parametrize("answer", ("lost", "read"))
def test_its_order_filled_then_closed_and_reopened_on_the_same_side_elsewhere_is_never_its_own(s, kind, answer):
    """Vincent, 2026-11-21, objection to #1466 (BLOCKER): « une position rouverte dans le même sens peut encore hériter de
    l'ancien plan — l'exécution passée de l'entrée ne prouve pas la continuité de la position actuelle ». Its order
    filled, the position closed then opened again elsewhere on the same side before its recovery: the account's fills
    say it went through zero — not its own; nothing of its plan written."""
    if kind == "limit":
        _limit(s)
        s.hl_.fill_gtc = D("1.5")
    s.hl_.recording = True
    gid = "f" * 32
    step(s, "enter", gid=gid), step(s, "enter", gid=gid)
    exchange = s.hl_.exchange

    def reopened_meanwhile(p):
        try:
            return exchange(p)                                        # applied, its answer maybe lost
        finally:
            if p["action"]["type"] == "order" and p["action"]["grouping"] in ("na", "normalTpsl"):
                _elsewhere(s, "-1.5")                                 # closed elsewhere
                _elsewhere(s, "1.5")                                  # opened again, the same side, the same size
    s.hl_.exchange = reopened_meanwhile
    if answer == "lost":
        s.hl_.lose = {"order"}
        assert step(s, "enter", gid=gid)[1]["wait"] > 0
        s.hl_.lose = set()
        s.clock_.t += 27
    status, out = run(s, "enter", gid=gid)
    assert s.hl_.position == D("1.5") and [D(x["startPosition"]) for x in s.hl_.fills][-2:] == [D("1.5"), 0]
    assert status == 200 and out["done"] and out["say"] not in SQ.PLACED
    assert own(s).opened("AVAX") is None and own(s).sequence() is None


@pytest.mark.parametrize("answer", ("lost", "read"))
def test_its_order_filled_and_the_position_continuous_is_its_own(s, answer):
    """The counter-case: filled, then nothing through zero (a part added elsewhere, the same side) — its own, placed."""
    s.hl_.recording = True
    gid = "e" * 32
    step(s, "enter", gid=gid), step(s, "enter", gid=gid)
    if answer == "lost":
        s.hl_.lose = {"order"}
        assert step(s, "enter", gid=gid)[1]["wait"] > 0
        s.hl_.lose = set()
        _elsewhere(s, "0.5")
        s.clock_.t += 27
    status, out = run(s, "enter", gid=gid)
    assert (status, out) == (200, {"done": True, "say": None}) and own(s).opened("AVAX")["stop"] == "10"


def _fill(n, start, signed, cloid=None, coin="AVAX"):
    return {"coin": coin, "px": "10", "sz": str(abs(D(signed))), "side": "B" if D(signed) > 0 else "A",
            "time": 10 ** 13 + n, "tid": n, "startPosition": str(start), "cloid": cloid}


@pytest.mark.parametrize("fills, continuous", [
    ([_fill(1, 0, "1.5", "C")], True),
    ([_fill(1, 0, "1.5", "C"), _fill(2, "1.5", "0.5")], True),                          # added to elsewhere
    ([_fill(1, 0, "1.5", "C"), _fill(2, "1.5", "-1.5"), _fill(3, 0, "1.5")], False),   # closed, opened again
    ([_fill(1, 0, "1.5", "C"), _fill(2, "1.5", "-2"), _fill(3, "-0.5", "2")], False),  # across zero twice, never at it
    ([_fill(1, 0, "-1.5", "C"), _fill(2, "-1.5", "1.5"), _fill(3, 0, "-1.5")], False),  # a short closed, opened again
    ([_fill(1, 0, "1.5", "C"), _fill(2, "1.5", "-1.5", coin="BTC")], True),             # another market's
    ([_fill(2, "1.5", "-1.5"), _fill(3, 0, "1.5")], False),                            # its own fill not read
], ids=["its own", "added to", "closed and opened again", "across zero twice", "a short closed and opened again",
        "another market", "its own fill unread"])
def test_the_continuity_is_read_from_the_fills_each_with_the_position_it_started_from(s, fills, continuous):
    """`relay._continuous`, each of its conditions alone (Vincent, 2026-11-21, objection to #1466)."""
    s.hl_.fills = fills
    assert s._continuous(A, {"cloids": {"entry": "C"}, "coin": "AVAX", "at": 0}) is continuous


def test_a_full_page_of_fills_proves_nothing(s):
    from openinterests.account.history import FILLS_CAP
    s.hl_.fills = [_fill(1, 0, "1.5", "C")] + [_fill(n, "1.5", "0", coin="BTC") for n in range(2, FILLS_CAP + 1)]
    assert s._continuous(A, {"cloids": {"entry": "C"}, "coin": "AVAX", "at": 0}) is False


def test_a_limit_s_rest_listed_proves_its_order_never_the_position_closed_and_opened_again(s):
    """Codex adversarial review of 1f963f8e: a part filled, closed and opened again elsewhere on the same side, its rest
    still listed when its lost answer is recovered — the rest proves the order, not the position: not its own."""
    _limit(s)
    s.hl_.fill_gtc = D("0.5")                                            # a part filled, the rest on the book
    gid = "a" * 32
    step(s, "enter", gid=gid), step(s, "enter", gid=gid)
    exchange = s.hl_.exchange

    def reopened(p):
        try:
            return exchange(p)
        finally:
            if p["action"]["type"] == "order" and p["action"]["grouping"] == "normalTpsl":
                _elsewhere(s, "-0.5")
                _elsewhere(s, "0.5")
    s.hl_.exchange, s.hl_.lose = reopened, {"order"}
    step(s, "enter", gid=gid)                       # its answer lost; its rest listed tells it landed, decided now
    s.hl_.lose, s.clock_.t = set(), s.clock_.t + 27
    status, out = run(s, "enter", gid=gid)
    assert status == 200 and out["done"] and out["say"] not in SQ.PLACED and own(s).opened("AVAX") is None


@pytest.mark.parametrize("price, own_", (("10.9", False), ("10.5", True)), ids=("another price", "the same price"))
def test_a_history_behind_the_position_proves_nothing_unless_it_explains_it(s, price, own_):
    """Codex adversarial review of 1f963f8e: only the entry's own fill listed yet, its close and the new opening not —
    the position read now must be what the fills say: its size and its entry price. Opened again at another price:
    not its own. LIMIT, said: the same size at the same price while the history lags is not told apart."""
    s.hl_.fills = [_fill(1, 0, "1.5", "C")]
    s.hl_.fills[0]["px"] = "10.5"
    f = {"position": D("1.5"), "entry": D(price)}
    assert s._continuous(A, {"cloids": {"entry": "C"}, "coin": "AVAX", "at": 0}, f) is own_
    #: A SIZE THE FILLS DO NOT REACH: not its own
    assert s._continuous(A, {"cloids": {"entry": "C"}, "coin": "AVAX", "at": 0},
                         {"position": D("2"), "entry": D("10.5")}) is False


def test_fills_at_one_instant_are_chained_by_their_positions_never_by_their_ids(s):
    """Codex adversarial review of c2299037: an entry matched against two orders at one instant, their `tid`s a hash in
    reverse order — continuous all the same (Hyperliquid documents `tid` as a hash, not a sequence)."""
    a, b = _fill(1, 0, "1", "C"), _fill(1, "1", "1", "C")
    a["tid"], b["tid"] = 200, 100
    s.hl_.fills = [a, b]
    assert s._continuous(A, {"cloids": {"entry": "C"}, "coin": "AVAX", "at": 0},
                         {"position": D("2"), "entry": D("10")}) is True


def test_a_part_reduced_elsewhere_keeps_its_average_entry(s):
    """Codex adversarial review of c2299037: 2 bought at 10, 1 sold elsewhere, 1 more bought at 12 — 2 held at 11,
    never through zero: continuous (a reduce keeps the average entry, the next add weighs against what remains)."""
    x = [_fill(1, 0, "2", "C"), _fill(2, "2", "-1"), _fill(3, "1", "1", "C")]
    x[0]["px"], x[1]["px"], x[2]["px"] = "10", "11", "12"
    s.hl_.fills = x
    assert s._continuous(A, {"cloids": {"entry": "C"}, "coin": "AVAX", "at": 0},
                         {"position": D("2"), "entry": D("11")}) is True


@pytest.mark.parametrize("order", [(0, 1, 2), (2, 1, 0), (1, 0, 2), (2, 0, 1), (0, 2, 1), (1, 2, 0)])
def test_a_close_at_the_entry_s_very_instant_is_never_ordered_away(s, order):
    """Codex adversarial review of cefca700: the entry (0→1), a close elsewhere (1→0) and an opening elsewhere (0→1) at
    one instant, listed in any order — the chain is ambiguous; a close at the entry's instant or after refuses."""
    xs = [_fill(1, 0, "1", "C"), _fill(1, "1", "-1"), _fill(1, 0, "1")]
    s.hl_.fills = [xs[i] for i in order]
    assert s._continuous(A, {"cloids": {"entry": "C"}, "coin": "AVAX", "at": 0},
                         {"position": D("1"), "entry": D("10")}) is False
