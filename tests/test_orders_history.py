"""ORDERS IS THE ASSET'S ORDER HISTORY (manual trade mandate §0decies, M5; Vincent, 2026-11-08: « les anciens ordres sont
dans la section Orders, avec un statut cancel, comme sur Hyperliquid »): every order sent on the asset, newest first —
Time, Type, Entry, Stop, Target, Size, Status (Open, Filled, Cancelled; a part filled said with it) —; the tab's count
the orders still open."""
from __future__ import annotations

import re
from decimal import Decimal as D

from tests.test_asset_page import _confirmed, scene, text
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam


def _orders(s):
    page = s.desk.asset_page("avax", "0")
    pane = text(page.split('data-panel="Orders"')[1].split('data-panel="History"')[0])
    count = re.search(r'data-tab="Orders"[^>]*>Orders(?:<span class="tc">(\d+)</span>)?', page)
    return pane, int(count.group(1) or 0) if count else 0


def test_an_order_resting_is_open_in_the_history(tmp_path, sdk_types):
    s = scene(tmp_path)
    _confirmed(s)
    pane, count = _orders(s)
    assert "Time Type Entry Stop Target Size Status" in pane, pane
    #: NO WORD FOR AN ORDER RESTING (Vincent, 2026-11-21: « on s'en fout de on the book »)
    assert re.search(r"\d\d:\d\d Limit buy \$10\.200 \$10\.000 \$12\.000 250 AVAX", pane) and "On the book" not in pane, pane
    assert count == 1


def test_a_cancelled_order_stays_cancelled_under_the_next_one(tmp_path, sdk_types):
    s = scene(tmp_path)
    plan = _confirmed(s)
    assert s.desk.press(plan, "cancel")["ok"]
    for _ in range(4):
        s.tn.cycle()
    s.tn.cycle(dt=60)
    s.desk.prepare("AVAX", {"kind": "limit", "entry": "10.2", "stop": "9.9", "target": "12"})
    st = s.desk.approve_asset("AVAX")["state"]
    assert s.desk.press(st["plan_id"], "confirm", quote_at=st["quote"]["id"])["ok"], st
    s.tn.cycle(dt=2)
    s.tn.cycle()
    pane, count = _orders(s)
    rows = re.findall(r"\d\d:\d\d Limit buy \$10\.200 (\$[\d.]+) \$12\.000 ([\d.]+) AVAX( Cancelled)?", pane)
    assert rows == [("$9.9000", "166.66", ""), ("$10.000", "250", " Cancelled")], pane
    assert count == 1


def test_a_part_filled_is_said_with_its_status_and_a_whole_fill_is_filled(tmp_path, sdk_types):
    s = scene(tmp_path)
    _confirmed(s)
    [entry] = [o for o in s.tn.book.resting.values() if not o["reduce_only"] and o.get("coin") == "AVAX"]
    s.tn.book.fill_part(entry["cloid"], D("100"), D("10.2"))
    for _ in range(2):
        s.tn.cycle()
    pane, count = _orders(s)
    assert "250 AVAX 100 filled" in pane and count == 1, pane
    s.fill_at("10.2")
    pane, count = _orders(s)
    assert "250 AVAX Filled" in pane and count == 0, pane


def test_an_order_the_exchange_rejected_says_rejected():
    """Independent review of #1225 (MINOR): Hyperliquid's Order History says « Rejected », never « Cancelled », for an
    order it refused — read from the executor's own « closed · rejected » line."""
    from openinterests.app import web_decide
    ended = dict(qty=D("250"), filled=D(0), events={"sent", "closed"}, closed={"outcome": "not filled"}, limit=True)
    assert web_decide.order_status(**ended, rejected=True) == "Rejected"
    assert web_decide.order_status(**ended, rejected=False) == "Cancelled"
    assert web_decide.order_status(qty=D("250"), filled=D("100"), events={"sent", "entry_end"}, closed={}, limit=True,
                                   rejected=False) == "Cancelled · 100 filled"


def test_a_market_order_is_never_open():
    """Confirmation review of #1225 (IMPORTANT): an IOC filled in part stayed « Open · 47.98 filled » for ever and was
    counted open — the exchange holds nothing of its rest."""
    from openinterests.app import web_decide
    ioc = dict(qty=D("100"), events={"sent", "entry"}, closed={}, limit=False, rejected=False)
    assert web_decide.order_status(**ioc, filled=D("47.98")) == "Cancelled · 47.98 filled"
    assert web_decide.order_status(**ioc, filled=D("100")) == "Filled"
    assert web_decide.order_status(**ioc, filled=D(0)) == "Sent"


def test_a_market_order_the_exchange_rejects_reads_rejected_in_the_tab(tmp_path, sdk_types):
    """Confirmation review of #1225: the executor's journal is not a chained registry — read as one it was empty, and a
    rejected order showed « Cancelled ». The whole scene now: Hyperliquid refuses a Market buy, Orders says Rejected."""
    s = scene(tmp_path)
    s.tn.book.reject_next = "Insufficient margin to place order."
    s.desk.prepare("AVAX", {"kind": "market", "stop": "10", "target": "12"})
    q = s.desk.asset("AVAX")["figures"]["quote"]
    assert s.desk.place("AVAX", q["id"])["ok"]
    for _ in range(3):
        s.tn.cycle()
    pane, count = _orders(s)
    assert re.search(r"Market buy Market \$10\.000 \$12\.000 [\d.]+ AVAX Rejected", pane), pane
    assert count == 0


# -- A SIGNED ACCOUNT'S HISTORY WITHOUT PORTFOLIO (Testnet session of 2026-11-23: the morning's trades missing from the
# -- asset's History — its fills file refreshed only by a visit of Portfolio) ------------------------------------------

def _signed_scene(tmp_path, monkeypatch):
    """A signed account (`tests.test_orders_desk`), its Hyperliquid answering its fills; the reconciliation a view or a
    relay starts waited for (`Trading.later`, its own thread)."""
    from tests.test_orders_desk import _enabled, _signed_in
    s = _signed_in(scene(tmp_path), monkeypatch)
    _enabled(s)
    info = s.hl.info
    s.asked_ = []

    def answer(body):
        s.asked_.append(body)
        if body["type"] in ("userFills", "userFillsByTime"):
            return [dict(x, dir=x.get("dir") or _dir(x)) for x in getattr(s.hl, "fills", ())
                    if int(x["time"]) >= int(body.get("startTime", 0))]
        if body["type"] == "userFunding":
            return []
        return info(body)
    s.hl.info = answer
    later = s.desk.trading.later
    s.desk.trading.later = lambda job: later(job).join()
    return s


def _dir(x) -> str:
    """A fill's direction as Hyperliquid names it (« Open Long », « Close Long »…): what the Journal counts by."""
    start = D(str(x["startPosition"]))
    side = "Long" if (start > 0 or start == 0 and x["side"] == "B") else "Short"
    return ("Open " if start == 0 or (start > 0) == (x["side"] == "B") else "Close ") + side


def _journaled(s):
    """The position's record journaled as « Place order » journals it (`state.State.put`, in the same write)."""
    import json
    from openinterests.orders import state as ST
    from tests.test_orders_desk import B
    st = ST.State(s.root, B, "testnet")
    rec = st.opened("AVAX")
    doc = json.loads(st.path.read_text())
    doc.setdefault("journal", {})[f"AVAX@{rec['at']}"] = dict(rec, coin="AVAX")
    st.path.write_text(json.dumps(doc))


def _history(s):
    from tests.test_read_budget_pages import _page
    return _page(s)[0]["counts"]["History"]


def _stopped_out(s):
    """The position of `_held_position` sold whole by its stop at Hyperliquid — no relay of ours."""
    s.hl.position, s.hl.resting = D(0), {}
    first = s.hl.fills[0]
    s.hl.fills.append(dict(first, px="10", side="A", time=first["time"] + 30_000, startPosition="2.0", oid=9, tid=9,
                           cloid=None, closedPnl="-0.4"))


def test_history_shows_a_stop_triggered_trade_at_the_next_view(tmp_path, monkeypatch, sdk_types):
    """A position whose stop triggers at Hyperliquid, the account never on Portfolio: the asset's next view finds the
    market flat with a trade of it not yet final — the reconciliation Portfolio runs started then, History drawn with
    the trade by the view after."""
    from tests.test_read_budget_pages import _held_position
    s = _signed_scene(tmp_path, monkeypatch)
    _held_position(s)
    assert _history(s) == 0
    _stopped_out(s)
    _history(s)
    assert _history(s) == 1


def test_history_shows_a_trade_closed_on_its_page_without_portfolio(tmp_path, monkeypatch, sdk_types):
    """« Close » relayed from the asset's page, Portfolio never opened: the relay that ends it flat starts the
    reconciliation before it answers — History's count one more at the next view."""
    from openinterests.account import files as af
    from tests.test_orders_desk import B
    from tests.test_read_budget_pages import _held_position
    s = _signed_scene(tmp_path, monkeypatch)
    _held_position(s)
    _journaled(s)
    assert _history(s) == 0
    t = s.desk.trading
    started = []
    later = t.later
    t.later = lambda job: (started.append(1), later(job))[1]
    with af.serving(B):
        assert _close_signed(s) == "Closed" and started
    assert _history(s) == 1


def _close_signed(s):
    """« Close » played through the relay for the signed account B, as the page's loop plays it — its end said."""
    import secrets
    from email.message import Message
    from openinterests.account import sessions as SS
    from openinterests.orders import relay as RL
    from tests.test_orders_desk import B
    t, store = s.desk.trading, SS.SessionStore(s.root / "sessions.json")
    cookie = f"{SS.COOKIE_NAME}={store.open(B, chain_id=42161)}"
    agent = t._state(B).agent()["address"]
    t._recover_l1 = lambda p, sig: agent

    def call(path, body, origin=None):
        m = Message()
        m["Cookie"] = cookie
        if origin:
            m["Origin"] = origin
        return t.answer("GET" if path == RL.PREPARED_PATH else "POST", path, {"id": [body.get("id")]} if
                        path == RL.PREPARED_PATH else {}, body, m, store)
    gid = secrets.token_hex(16)
    for _ in range(12):
        status, x, _h = call(RL.PREPARE_PATH, {"coin": "AVAX", "gesture": "close", "gid": gid})
        if x.get("done"):
            return x["say"]
        while x.get("id"):
            assert call(RL.PREPARED_PATH, {"id": x["id"]}, origin=t.signer)[0] == 200
            status, x, _h = call(RL.RELAY_PATH, {"id": x["id"], "signature": {"r": "0x9", "s": "0x9", "v": 28}})
            if x.get("done"):
                return x["say"]
    raise AssertionError("no end")
