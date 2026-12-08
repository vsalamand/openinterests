"""THE STATES OF A PROTECTION, AND A SIGNED ACCOUNT READ BY ITS OWN BROWSER — trading plan, lot L5; beta Mainnet mandate
rev. 3 §6.5, §4.3. Each state from Hyperliquid's answers as the feasibility read them on Testnet
(`57-beta-mainnet-cadrage/faisabilite/reports/`, 2026-11-16: `position-tpsl-preplaced-SUI`, `modify-inactive-child-SUI`):
active, waiting or triggered as Hyperliquid marks it — a waiting stop protects nothing. The page of a session reads its
account at Hyperliquid and gives the answers to the server for that view alone; the server reads it for a gesture only."""
from __future__ import annotations

from decimal import Decimal as D

import pytest

from openinterests.orders import protections as P
from tests.test_asset_page import scene
from tests.test_orders_desk import B, _as_b, _enabled, _signed_in, rows
from tests.test_orders_relay import t  # noqa: F401 — the fixture
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam


def _o(name, **k):
    base = {"coin": "SUI", "isTrigger": True, "reduceOnly": True, "triggerCondition": "N/A", "tif": None, "children": 0}
    return {**base, **k, "name": name}


#: AS TESTNET LISTED THEM (`frontendOpenOrders`, trimmed of their timestamps)
POS_STOP = _o("pos_stop", side="A", limitPx="0.64668", sz="0.0", oid=65422882460, triggerPx="0.64668",
              isPositionTpsl=True, orderType="Stop Market", origSz="0.0", cloid="0x7e57a7e988f20f8e041aa3c5c6bb8277")
PARENT = _o("parent", side="B", limitPx="0.71854", sz="6.9", oid=65422885391, isTrigger=False, triggerPx="0.0",
            isPositionTpsl=False, reduceOnly=False, orderType="Limit", origSz="23.6", tif="Gtc", children=0)
CHILD_STOP = _o("child_stop", side="A", limitPx="0.65297", sz="23.4", oid=65422215695, triggerPx="0.65297",
                isPositionTpsl=False, orderType="Stop Market", origSz="23.4", cloid="0x7e57b9cfc8d7f97927b2e3b7924714e5")
CHILD_PARENT = dict(PARENT, oid=65422215694, sz="6.9", origSz="23.4", children=2)
#: THE POSITION'S STOP MOVED TO A CONDITION TRUE, FILLED (`orderStatus` by its cloid; its fill by its new oid)
FIRED = {"status": "order", "order": {"status": "filled", "statusTimestamp": 1794831338864, "order": dict(
    POS_STOP, oid=65422889319, sz="0.0", origSz="16.7", triggerPx="0.0")}}
FILLS = [{"coin": "SUI", "oid": 65422889319, "sz": "16.7", "px": "0.7181", "side": "A", "dir": "Close Long"},
         {"coin": "SUI", "oid": 65422885391, "sz": "16.7", "px": "0.71854", "side": "B", "dir": "Open Long"}]


def test_each_state_as_hyperliquid_marks_it():
    #: the position's own stop: waiting flat, active once a part is held — the limit's rest resting beside it
    assert P.state(POS_STOP, D(0), [POS_STOP]) == P.WAITING
    assert P.state(POS_STOP, D("16.7"), [PARENT, POS_STOP]) == P.ACTIVE
    #: a stop attached to a limit filled in part waits for the full fill (it sold nothing at its threshold, BILAN-FINAL)
    assert P.state(CHILD_STOP, D("16.5"), [CHILD_STOP, CHILD_PARENT]) == P.WAITING
    assert P.state(CHILD_STOP, D("23.4"), [CHILD_STOP]) == P.ACTIVE                     # the limit filled
    #: only an active stop protects
    assert P.stops("SUI", D("16.5"), [CHILD_STOP, CHILD_PARENT]) == []
    assert P.stops("SUI", D("16.7"), [PARENT, POS_STOP]) == [POS_STOP]
    assert P.stops("SUI", D(0), [POS_STOP]) == [] and P.stops("BTC", D("16.7"), [POS_STOP]) == []


def test_a_stop_triggered_is_what_its_own_fills_sold():
    assert P.exited(FIRED, FILLS) == (D("16.7"), D("16.7"), 65422889319)
    part = {**FIRED, "order": {**FIRED["order"], "order": dict(FIRED["order"]["order"], origSz="25.0")}}
    assert P.exited(part, FILLS) == (D("16.7"), D("25.0"), 65422889319)
    for status in ("open", "canceled", "siblingFilledCanceled"):                      # never deduced from its absence
        assert P.exited({"status": "order", "order": {**FIRED["order"], "status": status}}, FILLS) is None
    assert P.exited({"status": "unknownOid"}, FILLS) is None


def test_a_waiting_stop_protects_nothing_its_position_not_protected(s):
    """The view and the pause of new entries judge alike: a stop attached to a limit filled in part — 2 held of 3, as an
    order placed in Hyperliquid's app would hold it — is no protection: « Set stop », the position named."""
    s.hl.position, s.hl.entry = D("2"), D("10.2")
    s.hl.resting = {7: {"c": "0x" + "1" * 32, "px": "10.2", "b": True, "sz": "1", "orig": "3"},
                    8: {"c": "0x" + "2" * 32, "tpsl": "sl", "px": "9.9", "b": False, "pos": False, "sz": "3", "parent": 7}}
    v = _as_b(s, s.desk.asset_view, "AVAX")
    assert rows(v["panel"])["Stop"] == "Set stop ›" and s.desk.trading.unprotected(B) == ["AVAX"]
    s.hl.resting[7]["sz"], s.hl.position = "0", D("3")                    # the limit filled: its stop active
    del s.hl.resting[7]
    assert rows(_as_b(s, s.desk.asset_view, "AVAX")["panel"])["Stop"].startswith("−$0.90 $9.9")   # its P&L first (C17)
    assert s.desk.trading.unprotected(B) == []


def test_a_stop_triggered_in_part_is_said_with_what_it_sold_the_rest_not_protected(s):
    """UX-B1 20: « Stop triggered · 1.7 of 2.5 AVAX sold » — the entry's stop, by the cloid its record keeps, stated
    filled by Hyperliquid, its own fills read; the rest held « Not protected » (« Set stop »). Before, nothing said."""
    from openinterests.orders import state as ST
    cl = "0x" + "5" * 32
    ST.State(s.root, B, "testnet").set_opened("AVAX", {"stop": "10", "target": "12", "at": 1, "long": True,
                                                       "risk": "1", "stop_cloid": cl})
    s.hl.position, s.hl.entry, s.hl.resting = D("0.8"), D("10.5"), {}
    v = _as_b(s, s.desk.asset_view, "AVAX")
    assert "said" not in v["state"] and rows(v["panel"])["Stop"] == "Set stop ›"           # not stated triggered
    s.hl.status = {cl: {"status": "order", "order": {"status": "filled", "order": {
        "coin": "AVAX", "oid": 91, "cloid": cl, "origSz": "2.5", "sz": "0.0", "isPositionTpsl": True}}}}
    s.hl.fills = [{"coin": "AVAX", "oid": 91, "sz": "1.2"}, {"coin": "AVAX", "oid": 91, "sz": "0.5"},
                  {"coin": "AVAX", "oid": 90, "sz": "2.5"}]
    #: SAID TO A PAGE THAT WAS FOLLOWING THE POSITION PROTECTED (`held`) — never on a later visit (Codex adversarial
    #: review of 5a90aa3c): its lasting state is « Set stop › » and the banner
    assert "said" not in _browser(s, s.desk.shown_view, "AVAX")[0]["state"]
    v = _browser(s, s.desk.shown_view, "AVAX", held=True)[0]
    assert v["state"]["said"] == {"id": "91", "title": "Stop triggered", "line": "1.7 of 2.5 AVAX sold"}
    assert rows(v["panel"])["Stop"] == "Set stop ›" and v["state"]["guarded"] is False
    s.hl.resting = {9: {"c": "0x" + "6" * 32, "tpsl": "sl", "px": "10", "b": False, "pos": True, "sz": "0.0"}}
    v = _browser(s, s.desk.shown_view, "AVAX", held=True)[0]                                 # a stop set since: past
    assert "said" not in v["state"] and v["state"]["guarded"] is True
    #: ALL SOLD (Codex's review of 7c09d8e8): flat, said to the page that was following the position — only to it
    s.hl.resting, s.hl.position, s.hl.fills = {}, D(0), [{"coin": "AVAX", "oid": 91, "sz": "2.5"}]
    assert "said" not in _browser(s, s.desk.shown_view, "AVAX")[0]["state"]
    assert _browser(s, s.desk.shown_view, "AVAX", held=True)[0]["state"]["said"]["line"] == "2.5 of 2.5 AVAX sold"


def _browser(s, call, *a, **k):
    """A view as the page asks it: the desk names the reads it lacks, the page makes them at Hyperliquid (here, the
    double itself, never through the server) and asks again with them — until none is named."""
    reads, seen = None, []
    for _ in range(4):
        out = _as_b(s, call, *a, reads=reads, **k)
        if not out.get("reads"):
            return out, seen
        assert out["info"] == "https://api.hyperliquid-testnet.xyz/info"
        seen += [b["type"] for b in out["reads"]]
        reads = (reads or []) + [[b, s.info_(b)] for b in out["reads"]]
    raise AssertionError("reads named again and again")


@pytest.fixture
def s(tmp_path, monkeypatch, sdk_types):  # noqa: F811
    """A beta account trading; every read the SERVER makes of Hyperliquid recorded — the account's and the market's."""
    s = _signed_in(scene(tmp_path), monkeypatch)
    _enabled(s)
    s.info_, s.server_ = s.hl.info, []
    s.hl.info = lambda body: (s.server_.append(body), s.info_(body))[1]
    return s


def _mine(s):
    return [b for b in s.server_ if B in str(b)]


def test_a_view_and_its_banner_read_the_account_by_its_browser_never_by_the_server(s):
    """§4.3: « le serveur ne lit un compte que pour contrôler un geste » — the page's view of a position, its ticket and
    the banner of the positions without a stop, as many times as the page asks them."""
    s.hl.position, s.hl.entry = D("2"), D("10.5")
    s.hl.resting = {7: {"c": "0x" + "1" * 32, "tpsl": "sl", "px": "10", "b": False, "pos": True, "sz": "0.0"}}
    for _ in range(2):
        v, seen = _browser(s, s.desk.shown_view, "AVAX")
        assert rows(v["panel"])["Stop"].startswith("−$1.00 $10") and v["nostop"] == [] and _mine(s) == []
    assert {"clearinghouseState", "frontendOpenOrders"} <= set(seen)
    #: THE SAME FIGURES AS THE SERVER'S OWN READ WOULD DRAW (today's renderers)
    assert v["panel"] == _as_b(s, s.desk.asset_view, "AVAX")["panel"]
    s.server_.clear()
    s.hl.resting = {}
    assert _browser(s, s.desk.shown_view, "AVAX")[0]["nostop"] == ["AVAX"] and _mine(s) == []
    s.hl.position = D(0)
    _as_b(s, s.desk.prepare, "AVAX", {"kind": "market", "stop": "10", "target": "12"})
    s.server_.clear()
    v, seen = _browser(s, s.desk.shown_view, "AVAX")
    assert "Place order" in v["panel"] and _mine(s) == [] and "userAbstraction" in seen       # its free margin too


def test_a_read_the_page_gives_is_its_session_s_account_s_or_refused(s):
    """§4.3, the proof of L5: a read that does not name the session's address — or of a kind the view does not read — is
    refused, nothing drawn from it."""
    from tests.test_orders_relay import A
    s.hl.position, s.hl.entry = D("2"), D("10.5")
    for body in ({"type": "clearinghouseState", "user": A}, {"type": "clearinghouseState", "user": B.upper()},
                 {"type": "userRole", "user": B}, {"type": "clearinghouseState"}):
        with pytest.raises(ValueError):
            _as_b(s, s.desk.shown_view, "AVAX", reads=[[body, s.info_(dict(body, user=B))]])
    with pytest.raises(ValueError):
        _as_b(s, s.desk.shown_view, "AVAX", reads=[{"type": "clearinghouseState", "user": B}])


def test_an_entry_s_record_keeps_its_stop_s_cloid_and_set_stop_the_new_one(t):  # noqa: F811
    """What a triggered stop is read by: the cloid of the stop an entry placed — immediate or limit —, then the one
    « Set stop » placed; a stop moved keeps its cloid (`sequences`)."""
    from openinterests.orders import state as ST
    from tests.test_orders_limit import LimitDesk
    from tests.test_orders_relay import A, enable
    from tests.test_orders_sequences import Desk, run
    enable(t)
    for desk in (Desk(), LimitDesk()):
        t.desk, t.hl_.position, t.hl_.resting = desk, D(0), {}
        ST.State(t.root, A, "testnet").set_opened("AVAX", None)
        assert run(t, "enter")[0] == 200
        (stop,) = [o["c"] for o in t.hl_.resting.values() if o.get("tpsl") == "sl"]
        assert ST.State(t.root, A, "testnet").opened("AVAX")["stop_cloid"] == stop
    t.hl_.resting, t.hl_.position = {}, D("1.5")
    assert run(t, "stop", price="9.5") == (200, {"done": True, "say": "Stop set"})
    (stop,) = [o["c"] for o in t.hl_.resting.values() if o.get("tpsl") == "sl"]
    assert ST.State(t.root, A, "testnet").opened("AVAX")["stop_cloid"] == stop


def test_a_signed_block_s_title_word_is_its_own_never_markets_word_of_a_minute_ago():
    """Scene S-A rehearsal, 2026-11-19: the title's word of a signed account's block is the block's, read now — Markets'
    word written a minute ago (« Pending » for an order since cancelled) never overrides it."""
    from openinterests.app import asset_page, ui
    assert asset_page.side_of(ui.ON_BOOK, {"signed": True, "panel": "prepare"}) is None
    assert asset_page.side_of(ui.ON_BOOK, {"signed": True, "panel": "prepared", "on_book": True}) == ui.ON_BOOK
    assert asset_page.side_of("Long", {"signed": True, "panel": "prepare"}) is None
    assert asset_page.side_of(ui.ON_BOOK, {"panel": "prepare"}) == ui.ON_BOOK              # the trader's: today's
