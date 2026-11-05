"""ONE PRESS SENDS WHAT THE BLOCK SHOWS (manual trade mandate §0septies.2, §0octies, ratified 2026-11-05).

The preparation's block shows its quote — the trader's own rule, at the book read for the page: a Market's estimate
(the book) and its ceiling (the limit), the size at that ceiling, the isolated leverage. One press sends those figures
when they can still be sent as they are (`quotes.sendable`); else nothing is sent, the new figures are shown, and the
next press sends them. Never two orders."""
from __future__ import annotations

from decimal import Decimal as D

from tests.test_asset_page import scene
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam


def _send(s, cycles=3):
    for _ in range(cycles):
        s.tn.cycle(dt=2)


def _shown(s, coin="AVAX") -> dict:
    q = (s.desk.asset(coin).get("figures") or {}).get("quote")
    assert q and q.get("id"), s.desk.asset(coin)
    return q


def test_a_market_s_block_shows_its_quote_estimate_and_ceiling(tmp_path, sdk_types):
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"kind": "market", "stop": "10", "target": "12"})
    q = _shown(s)
    #: the scene's book at $10.500: the ceiling 0.2 % beyond it, the size at the ceiling — what Confirm would quote
    assert D(q["book"]) == D("10.5") and D(q["limit_px"]) == D("10.521") and D(q["qty"]) == D("95.96")
    assert q["leverage"] == 10


def test_one_press_sends_the_figures_shown(tmp_path, sdk_types):
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"kind": "market", "stop": "10", "target": "12"})
    q = _shown(s)
    got = s.desk.place("AVAX", q["id"])
    assert got["ok"], got
    _send(s)
    [entry] = s.entries()
    assert D(str(entry["sz"])) == D(q["qty"]) and D(str(entry["px"])) == D(q["limit_px"])


def test_a_limit_too(tmp_path, sdk_types):
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12"})
    q = _shown(s)
    assert D(q["limit_px"]) == D("10.2") and D(q["qty"]) == D("250")
    assert s.desk.place("AVAX", q["id"])["ok"]
    _send(s)
    [entry] = s.entries()
    assert D(str(entry["sz"])) == D("250") and D(str(entry["px"])) == D("10.2")


def test_the_price_moved_past_the_ceiling_nothing_is_sent_and_the_new_figures_are_shown(tmp_path, sdk_types):
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"kind": "market", "stop": "10", "target": "12"})
    q = _shown(s)
    s.tn.book.marks["AVAX"] = D("10.6")
    s.tn.main.mids["AVAX"] = "10.6"
    got = s.desk.place("AVAX", q["id"])
    assert got["ok"] is False and got["say"]
    _send(s)
    assert s.entries() == []                                    # nothing sent on figures not shown
    new = got["state"]["quote"]
    assert new["id"] != q["id"] and D(new["limit_px"]) > D(q["limit_px"])
    #: the next press sends the new figures, shown now
    assert s.desk.press(got["state"]["plan_id"], "confirm", quote_at=new["id"])["ok"]
    _send(s)
    [entry] = s.entries()
    assert D(str(entry["sz"])) == D(new["qty"])


def test_a_quote_not_known_sends_nothing(tmp_path, sdk_types):
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12"})
    got = s.desk.place("AVAX", "0" * 32)
    assert got["ok"] is False
    _send(s)
    assert s.entries() == []


def test_a_plan_changed_after_its_quote_was_shown_sends_nothing(tmp_path, sdk_types):
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12"})
    q = _shown(s)
    s.desk.prepare("AVAX", {"stop": "9.9"})                     # another tab, say: the stop moved
    got = s.desk.place("AVAX", q["id"])
    assert got["ok"] is False
    _send(s)
    assert s.entries() == []


def test_two_presses_never_two_orders(tmp_path, sdk_types):
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12"})
    q = _shown(s)
    first = s.desk.place("AVAX", q["id"])
    second = s.desk.place("AVAX", q["id"])
    assert first["ok"] and not second["ok"]
    _send(s)
    assert len(s.entries()) == 1


def test_a_long_is_quoted_at_the_ask(tmp_path, sdk_types):
    s = scene(tmp_path)
    s.tn.book.spread = D("0.05")                                # the bid under the ask
    s.desk.prepare("AVAX", {"kind": "market", "stop": "10", "target": "12"})
    assert D(_shown(s)["book"]) == D("10.5")


def test_a_target_changed_after_its_quote_was_shown_sends_nothing(tmp_path, sdk_types):
    """The size does not move with the Target: only the quote's own preparation may be sent with it."""
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12"})
    q = _shown(s)
    s.desk.prepare("AVAX", {"target": "12.5"})
    assert s.desk.place("AVAX", q["id"])["ok"] is False
    _send(s)
    assert s.entries() == []


def test_a_quote_kept_past_its_time_sends_nothing(tmp_path, sdk_types, monkeypatch):
    """Two minutes in service; here none, the scene's clock past two minutes ending its Testnet authorisation."""
    from openinterests.research.momentum_breakout import web_decide
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12"})
    q = _shown(s)
    s.tn.sc.t += 1
    monkeypatch.setattr(web_decide.Desk, "SHOWN_KEPT_MS", 0)
    got = s.desk.place("AVAX", q["id"])
    assert got["ok"] is False and got["say"] == web_decide.NEW_FIGURES
    _send(s)
    assert s.entries() == []


def test_two_presses_at_once_never_two_orders(tmp_path, sdk_types):
    """Independent review of C2 (2026-11-05): two presses at the same instant — two tabs, two devices — each found no
    trade live and wrote one. One press at a time: the second finds the first's trade."""
    import threading
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12"})
    q = _shown(s)
    real, inside, go = s.desk.asset, threading.Event(), threading.Event()
    first = []

    def slow(coin):
        #: the first press waits inside its own reads, as on the VPS while the network answers
        if not first:
            first.append(1)
            inside.set()
            go.wait(5)
        return real(coin)
    s.desk.asset = slow
    out = []
    t = threading.Thread(target=lambda: out.append(s.desk.place("AVAX", q["id"])))
    t.start()
    inside.wait(5)
    second = threading.Thread(target=lambda: out.append(s.desk.place("AVAX", q["id"])))
    second.start()
    second.join(0.5)
    go.set()
    t.join(10)
    second.join(10)
    s.desk.asset = real
    _send(s)
    assert len(s.entries()) == 1 and sorted(o["ok"] for o in out) == [False, True], out
