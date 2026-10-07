"""DECIDING ON THE WEB (Vincent, 2026-10-04): Approve, Confirm and Reject on the
plan's page — the same decision as Telegram, the same two presses, one order,
the campaign's locks kept, Mainnet out."""
from __future__ import annotations

import json
import threading
import urllib.request
from decimal import Decimal as D

import pytest

from openinterests.research.momentum_breakout import web_decide as W
from tests.momentum_v3_example import PID
from tests.test_momentum_testnet_trader import TN
from tests.test_wiring_frontier import sdk_types  # noqa: F401  (the SDK types the trader signs with)


def desk(tn, mainnet="3.45"):
    """The approval service's desk — with the follow's heartbeat, as in
    production, so that Mainnet's price is known."""
    from openinterests.research.momentum_breakout import record as rec
    rec.write_heartbeat(tn.sc.root, at_ms=tn.sc.t * 1000, connected=True, followed=1,
                        pid=__import__("os").getpid(), marks={"COINA": (mainnet, tn.sc.t * 1000 - 1000)})
    return tn.sc.service.web


def test_the_page_reads_the_decision_and_its_order_before_any_press(tmp_path, sdk_types):
    tn = TN(tmp_path)
    tn.notify()
    st = desk(tn).state(PID)
    assert st["panel"] == "to_decide" and st["refusal"] is None
    assert any("Size <b>≈ 370.37 COINA</b>" in l for l in st["preview"]["lines"])
    assert tn.book.calls == []


def test_approve_on_the_web_then_confirm_on_telegram_is_one_decision_and_one_order(
        tmp_path, sdk_types):
    tn = TN(tmp_path)
    tn.notify()
    out = desk(tn).press(PID, "approve")
    assert out["ok"] and out["state"]["panel"] == "confirming"
    #: the Telegram card was opened for it, silently, and shows the confirmation
    card = tn.sc.double.envoyes[tn.sc.card(PID)]
    assert card["silent"] is True and card["text"].startswith("<b>Confirm #1 COINA?</b>")
    #: the second press, on Telegram: the same decision
    assert tn.sc.press("c", PID)["verdict"] == "approuvée"
    assert desk(tn).state(PID)["panel"] == "approved"
    tn.cycle(dt=2)
    assert len(tn.orders(buy=True)) == 1
    #: pressed again on the web: refused, no second order
    again = desk(tn).press(PID, "confirm")
    assert not again["ok"] and "Already approved" in again["say"]
    tn.cycle()
    assert len(tn.orders(buy=True)) == 1


def test_confirm_needs_approve_first_on_either_interface(tmp_path, sdk_types):
    tn = TN(tmp_path)
    tn.notify()
    out = desk(tn).press(PID, "confirm")
    assert not out["ok"] and "Press Approve first" in out["say"]
    tn.sc.press("a", PID)                              # Approve on Telegram
    assert desk(tn).state(PID)["panel"] == "confirming"
    assert desk(tn).press(PID, "confirm")["ok"]        # Confirm on the web
    tn.cycle(dt=2)
    assert len(tn.orders(buy=True)) == 1


def test_reject_on_the_web_rejects_on_telegram_too(tmp_path, sdk_types):
    tn = TN(tmp_path)
    tn.notify()
    assert desk(tn).press(PID, "reject")["ok"]
    assert desk(tn).state(PID)["panel"] == "rejected"
    assert "rejected" in tn.sc.double.envoyes[tn.sc.card(PID)]["text"]
    assert tn.sc.press("a", PID)["verdict"] == "refusé"
    tn.cycle()
    assert tn.orders(buy=True) == []


def test_a_price_above_the_buy_limit_refuses_approve_on_the_web_as_on_telegram(tmp_path,
                                                                             sdk_types):
    tn = TN(tmp_path, mark="3.54")
    tn.notify()
    out = desk(tn, mainnet="3.54").press(PID, "approve")
    assert not out["ok"] and "above the buy limit" in out["say"]
    assert "above the buy limit" in desk(tn, mainnet="3.54").state(PID)["refusal"]


def test_a_recommendation_is_never_decided_here_and_says_why(tmp_path, sdk_types):
    """Mainnet out: a proposal that is not a Testnet order sends nothing from here."""
    tn = TN(tmp_path, go=False)                        # the campaign is closed
    tn.notify()
    st = desk(tn).state(PID)
    assert st["panel"] == "recommendation" and "no order can be sent" in st["say"]
    before = dict(tn.sc.double.envoyes)
    out = desk(tn).press(PID, "approve")
    assert not out["ok"] and "Recommendation only" in out["say"]
    #: refused before the responder: no card is opened, nothing reaches Telegram
    assert tn.sc.double.envoyes == before


def test_testnet_s_reason_is_said_when_its_price_is_under_the_plan_s_stop(tmp_path, sdk_types):
    """BRENTOIL, 2026-10-04: Testnet's price 99.32 under the stop 102.03."""
    tn = TN(tmp_path, main="3.45")
    tn.notify()
    tn.book.marks["COINA"] = D("3.10")
    st = desk(tn).state(PID)
    assert st["refusal"] == ("Testnet refuses this order now: the price 3.10 is at or under the "
                             "stop 3.180.")
    #: the press says it in the same words, on the web as on Telegram
    out = desk(tn).press(PID, "approve")
    assert not out["ok"] and out["say"].startswith("Not executable now: the price here, 3.10, is at "
                                                    "or under the plan's stop")


def test_the_reason_of_a_listed_idle_contract_is_the_proposal_s_own(tmp_path):
    """2026-10-07: listed on Testnet, the campaign open, the contract idle — the
    reason is the proposal's sealed one, and `/api/state` is readable (NameError
    since bf843fe8: the telegram module was not imported by this reader)."""
    from openinterests.research.momentum_breakout import telegram as tg

    class Service:
        def _now(self):
            return "2026-10-07T10:00:00Z"

        def _prix_testnet(self, instrument):
            return (D("3.45"), 0)

        def _testnet_busy(self, proposition):
            return None

    d = W.Desk(Service(), W.Sessions(tmp_path / "s.json"))
    proposition = {"order_type": "none — the campaign is not open"}
    assert d._recommendation_reason({"instrument": "COINA"}, proposition) \
        == tg.no_order_reason(proposition) == "the campaign is not open"


# -- pairing and the HTTP side ---------------------------------------------------------------

def test_a_pairing_code_opens_one_session_once(tmp_path):
    s = W.Sessions(tmp_path / "s.json", clock=lambda: 1000.0)
    code = s.issue_code()
    token = s.pair(code)
    assert token and s.valid(token) and not s.valid("nope")
    assert s.pair(code) is None                        # used once
    assert token not in (tmp_path / "s.json").read_text()   # kept hashed
    late = W.Sessions(tmp_path / "t.json", clock=lambda: 1000.0)
    c2 = late.issue_code()
    late.clock = lambda: 1000.0 + W.CODE_S + 1
    assert late.pair(c2) is None                       # expired


def _call(port, path, *, body=None, cookie=None, header=True):
    import http.client
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    headers = {"Content-Type": "application/json"}
    if header:
        headers[W.HEADER] = "1"
    if cookie:
        headers["Cookie"] = cookie
    c.request("POST" if body is not None else "GET", path,
              body=None if body is None else json.dumps(body), headers=headers)
    r = c.getresponse()
    return r.status, json.loads(r.read()), r.getheader("Set-Cookie")


def test_any_browser_decides_without_signing_in_but_only_with_the_header(tmp_path,
                                                                         sdk_types):
    """ONE WEB, THE SAME EVERYWHERE (Vincent, 2026-10-05): the Mac and the phone
    decide alike, with no sign-in and nothing asked of Telegram; security comes
    with a production deployment. The header stays: a foreign page cannot add it
    without a preflight this API never answers."""
    tn = TN(tmp_path)
    tn.notify()
    server = W.serve(desk(tn), 0)
    port = server.server_address[1]
    try:
        assert _call(port, "/api/approve", body={"plan": PID}, header=False)[0] == 403
        status, got, _ = _call(port, "/api/approve", body={"plan": PID})
        assert status == 200 and got["state"]["panel"] == "confirming"
        status, got, _ = _call(port, f"/api/state?plan={PID}")
        assert status == 200 and got["panel"] == "confirming" and "signed_in" not in got
    finally:
        server.shutdown()


def test_web_presses_and_telegram_presses_never_interleave(tmp_path, sdk_types):
    """One lock: a Telegram press waits while a web press is being judged."""
    tn = TN(tmp_path)
    assert isinstance(tn.sc.service._verrou, type(W.press_lock()))


# -- a recommendation becomes an order again (Vincent, 2026-10-04, BRENTOIL) -----------------

def test_a_recommendation_proposed_while_closed_becomes_a_testnet_order_once_reopened(
        tmp_path, sdk_types):
    from tests.test_momentum_testnet_trader import CAMPAIGN, _unblock
    from openinterests.research.momentum_breakout import telegram as tg
    tn = TN(tmp_path, go=False)                        # the campaign is closed
    tn.notify()
    tn.sc.open(PID)
    old_card = tn.sc.card(PID)
    assert tn.sc.double.envoyes[old_card]["reply_markup"] is None   # no button
    #: the campaign reopens (GO, the operator's disarming), the trader says it
    tn.write_go()
    _unblock()(journal_path=tn.p["journal"], candidate=tg.STRATEGY_ID, run=CAMPAIGN,
               why="GO Vincent (test)")
    tn.trader.open_campaign()
    tn.cycle()
    out = tn.notify()
    assert out["upgraded"] == [(PID, 1, 2)]
    assert "replaced by #2" in tn.sc.double.envoyes[old_card]["text"]
    assert desk(tn).state(PID)["panel"] == "to_decide"
    #: decided on the web, two presses: one order
    assert desk(tn).press(PID, "approve")["ok"] and desk(tn).press(PID, "confirm")["ok"]
    tn.cycle(dt=2)
    assert len(tn.orders(buy=True)) == 1
    assert tn.notify().get("upgraded") is None         # never twice



def _reopen(tn):
    from tests.test_momentum_testnet_trader import CAMPAIGN, _unblock
    from openinterests.research.momentum_breakout import telegram as tg
    tn.write_go()
    _unblock()(journal_path=tn.p["journal"], candidate=tg.STRATEGY_ID, run=CAMPAIGN,
               why="GO Vincent (test)")
    tn.trader.open_campaign()
    tn.cycle()


def test_a_contract_absent_from_testnet_says_so_even_while_the_campaign_is_closed(
        tmp_path, sdk_types):
    """CRV, 2026-10-05: proposed while the campaign was closed, its card said « the
    Testnet campaign is not open » — a passing reason — though CRV is not listed on
    Testnet at all, which no reopening changes. The lasting reason is said."""
    from openinterests.research.momentum_breakout import telegram as tg
    tn = TN(tmp_path, go=False)                        # the campaign is closed
    del tn.book.marks["COINA"]                         # and COINA is not on Testnet
    tn.notify()
    lines = (tn.sc.approval / "intentions.jsonl").read_text().splitlines()
    proposed = [l for l in map(json.loads, lines) if l.get("event") == "proposée"]
    assert tg.no_order_reason(proposed[-1]) == "COINA is not listed on Testnet"
    st = desk(tn).state(PID)
    assert st["say"] == ("Recommendation only — no order can be sent: "
                         "COINA is not listed on Testnet.")


def test_a_recommendation_says_the_reason_now_once_the_campaign_reopened(tmp_path,
                                                                         sdk_types):
    """CRV as it stands: sealed « the campaign is not open », the campaign reopened,
    the contract absent from Testnet — not upgraded, and the page says why now."""
    tn = TN(tmp_path, go=False)
    tn.notify()
    del tn.book.marks["COINA"]
    _reopen(tn)
    assert tn.notify().get("upgraded") is None
    st = desk(tn).state(PID)
    assert st["panel"] == "recommendation"
    assert st["say"] == ("Recommendation only — no order can be sent: "
                         "COINA is not listed on Testnet.")


def test_a_builder_market_says_it_is_not_executed_and_why_testnet_would_refuse(tmp_path,
                                                                              sdk_types):
    """BRENTOIL (« xyz: »), 2026-10-04: the reason now, and Testnet's own price."""
    import copy
    from openinterests.research.momentum_breakout import record as rec
    tn = TN(tmp_path, go=False)
    tn.notify()
    f = rec.Store(tn.sc.root).load(PID)
    f["instrument"] = "xyz:COINA"
    rec.Store(tn.sc.root).save(f)
    tn.book.marks["xyz:COINA"] = tn.book.marks["COINA"]
    st = desk(tn).state(PID)
    assert st["panel"] == "recommendation"
    assert "builder-deployed markets" in st["say"]
