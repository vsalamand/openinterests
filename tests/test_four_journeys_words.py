"""THE FOUR JOURNEYS SAY WHAT EACH ENTRY DOES (review of the four journeys relayed by Vincent, 2026-10-29): an immediate
entry, a limit from Confirm (A), an authorisation then at once (B), an authorisation then a limit (C) — told apart on
the list, after Confirm and in the header, never one word for two ways. Played through the desk on the prepared
entry's path scene (`tests/prepared_entry_scene.py`): Testnet doubles only."""
from __future__ import annotations


from openinterests.research import recommendations as recs
from openinterests.app import pages, ui
from openinterests.research.momentum_breakout import trade_view
from tests.prepared_entry_scene import scene
from tests.test_wiring_frontier import sdk_types  # noqa: F401 - fixture


def _text(s, coin):
    """The card of `coin` as it stands now (a decided card is edited in place)."""
    return next(m["text"] for m in s.tn.sc.double.envoyes.values() if f"{coin} ·" in m["text"] and "Confirm #" not in m["text"]
                and "Markets ›" not in m["text"])


def _decide(d, rid):
    assert d.press(rid, "approve")["ok"]
    assert d.press(rid, "confirm", quote_at=d.state(rid)["quote"]["id"])["ok"]


def test_after_confirm_each_way_says_what_happens_next(tmp_path, sdk_types):
    s, a, b, c = scene(tmp_path)
    s.propose()
    d = s.desk()
    assert d.press(a["id"], "entry_use", value="3.35")["ok"]
    for rid in (a["id"], b["id"], c["id"]):
        _decide(d, rid)
    #: A RESTS ON THE BOOK: placed, never « sent » at once
    assert _text(s, "COINB").endswith("\nA limit at 3.3500 is being placed; its outcome follows here.")
    #: B AND C WAIT FOR THE SAME TRIGGER, BUT DO NOT ENTER ALIKE
    assert _text(s, "COINA").endswith("\nWaiting for its 1H trigger · then at once ≤ 3.5350")
    assert _text(s, "COINC").endswith("\nWaiting for its 1H trigger · then a limit at 3.5000")
    #: THE HEADER SAYS THE SAME, each way its word — never « Prepared » for all three
    heads = {k: d.state(v)["head"] for k, v in (("A", a["id"]), ("B", b["id"]), ("C", c["id"]))}
    assert ">Limit being placed · #" in heads["A"]
    assert ">Waiting for its 1H trigger · #" in heads["B"] and ">Waiting for its 1H trigger · #" in heads["C"]
    assert not any("Prepared" in h for h in heads.values())


def test_a_limit_from_confirm_says_limit_on_the_list(tmp_path, sdk_types):
    """Markets lists markets, no plan (manual trade process mandate, revision 6, A4): the list says it."""
    s, a, b, c = scene(tmp_path)
    out, sent = s.propose()
    [lst] = [m["text"] for _, m in sent if "Markets ›" in m["text"]]
    assert "<b>COINB</b> · Limit 3.4000 · RR " in lst


def test_an_order_on_the_book_is_the_header_s_state_before_the_desk_answers(tmp_path, sdk_types):
    s, a, b, c = scene(tmp_path)
    sc = s.tn.sc
    s.propose()
    d = s.desk()
    _decide(d, c["id"])
    sc.t += 120
    [w] = [y for y in recs.waiting(sc.root) if y["id"] == c["id"]]
    w["events"].append({"at": "t", "kind": "triggered", "close_ms": sc.t * 1000 - 60_000})
    recs.write_waiting(sc.root, w)
    for _ in range(3):
        s.tn.cycle()
    [f] = [x for x in pages.wait_fiches(sc.root, sc.approval, sc.t * 1000) if x["instrument"] == "COINC"]
    head = trade_view.decide_status(f, own=None, now_ms=sc.t * 1000)
    #: the minute's render says what the desk says — never « Waiting » over an order resting
    assert '<b class="ok">Order resting · #' in head and "Waiting" not in head
    assert ">Order resting · #" in d.state(c["id"])["head"]


def test_a_wait_decided_says_so_in_its_header_before_the_desk(tmp_path, sdk_types):
    """Gap 1 of the walkthrough (2026-10-29): authorised, a wait looked as before. Its header now says the desk's
    words; before a decision « Watching ». (Its Watching row left Markets: revision 6, A4.)"""
    s, a, b, c = scene(tmp_path)
    sc = s.tn.sc
    s.propose()
    d = s.desk()
    now = sc.t * 1000
    [before] = [x for x in pages.wait_fiches(sc.root, sc.approval, now) if x["instrument"] == "COINA"]
    assert "<b>Watching</b>" in trade_view.decide_status(before, own=None, now_ms=now)
    _decide(d, b["id"])
    [after] = [x for x in pages.wait_fiches(sc.root, sc.approval, now) if x["instrument"] == "COINA"]
    head = trade_view.decide_status(after, own=None, now_ms=now)
    assert ">Waiting for its 1H trigger · #" in head and "Watching" not in head
    assert ">Waiting for its 1H trigger · #" in d.state(b["id"])["head"]


def test_c_s_order_resting_links_its_page_as_a_s_does(tmp_path, sdk_types):
    """Gap 3 of the walkthrough: C's « Order resting » had no « View order › » — its proposal named no page."""
    s, a, b, c = scene(tmp_path)
    sc = s.tn.sc
    sc.service._dashboard_url = "http://dash"
    s.propose()
    d = s.desk()
    _decide(d, c["id"])
    sc.t += 120
    [w] = [y for y in recs.waiting(sc.root) if y["id"] == c["id"]]
    w["events"].append({"at": "t", "kind": "triggered", "close_ms": sc.t * 1000 - 60_000})
    recs.write_waiting(sc.root, w)
    for _ in range(3):
        s.tn.cycle()
    [msg] = [t for t in s.tn.sent if "COINC · Order resting" in t]
    assert msg.endswith(f'<a href="http://dash{ui.wait_href(c["id"])}">View order ›</a>')
