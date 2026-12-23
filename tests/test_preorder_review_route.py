"""THE PRE-ORDER REVIEW'S ROUTE AND RECORD (epic-pre-order-review, S1.4; technical design 2.0.0 §3, §4, AD-33, AD-42,
AD-43, AD-67: AT-9, AT-13, AT-14, AT-16, AT-20 through the route). `POST /api/asset/review` reviews the ticket the server
kept for the account at the page's revision, with the map of the last close (asked of the worker, never read) and the
account's files, under no lock of the desk; it records the drawn state, the settled one and each session's outcome in
the account's own folder. Nothing on the page draws the rows yet (S1.5)."""
from __future__ import annotations

import ast
import inspect
import json
import textwrap
import threading
import time

import pytest

from openinterests.account import files as af
from openinterests.app import web_decide as W
from openinterests.preorder import catalogue as cm
from openinterests.preorder import facts as fx
from openinterests.preorder import record as rc
from openinterests.preorder import review as rv
from openinterests.preorder import worker as wk
from openinterests.preorder.select import select
from tests.test_account_routes import A, B, POST, _call, desk_scene  # noqa: F401 — the signed scene
from tests.test_preorder_facts import fixture, world
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam

pytestmark = pytest.mark.real_account

ALERT = "0123456789abcdef"
MIN = 60_000


class Maps:
    """The worker's one call a review makes: the map held, or None (pending)."""

    def __init__(self, m):
        self.m, self.asked = m, []

    def map(self, coin, now_ms=None):
        self.asked.append(coin)
        return self.m


def _keep_ticket(desk, account, coin, rev, order, **fig):
    """The ticket as the account's last drawing kept it (`Desk._preparation`)."""
    draft = {"coin": coin, "direction": order["side"], "kind": order["type"], "entry": order["entry"],
             "stop": order.get("stop"), "target": order.get("target")}
    figures = {"qty": order["size"], "lev": order["leverage"], "lev_max": order["max_leverage"], "at": order["entry"],
               **fig}
    with af.serving(account):
        desk._per_account("ticket")[coin] = {"rev": rev, "draft": draft, "figures": figures, "now": order["entry"]}


def _at(desk, ms):
    desk.clock = lambda: ms / 1000


def _review(s, body, who="B"):
    status, text = _call(s.port, POST, W.REVIEW_PATH, cookie=s.cookies[who], body=body)
    return status, json.loads(text)


def _lines(desk, account=B):
    folder = af.account_root(desk.service._momentum, account, "testnet") / rc.DIR
    return [json.loads(x) for p in sorted(folder.glob("reviews-*.jsonl")) for x in p.read_text().splitlines()]


@pytest.fixture
def scene(desk_scene):
    """B's ticket on COINA: a swing long against a strong daily downtrend (D7, amber), its map held."""
    s = desk_scene
    desk = s.tn.sc.service.web
    order, m, _acc = fixture("D7", "swing", "long")
    desk.preorder = Maps(m)
    _keep_ticket(desk, B, "COINA", 7, order)
    s.desk, s.order, s.t = desk, order, int(desk.clock() * 1000)
    return s


def test_at9_at13_the_drawn_state_holds_every_fact_its_version_and_alert_and_replays_to_its_rows(scene):
    s = scene
    status, got = _review(s, {"coin": "COINA", "base": 7, "why": "change", "alert": ALERT})
    assert status == 200 and got["base"] == 7 and len(got["hash"]) == 64
    assert "Against" in got["html"] and 'class="rv-row rv-amber"' in got["html"]
    [line] = _lines(s.desk)
    assert line["kind"] == "drawn" and line["v"] == 1 and line["alert_id"] == ALERT and line["coin"] == "COINA"
    assert line["catalogue"] == cm.PACKAGED == "v0007" and line["horizon"] == {"value": "swing", "reason": "default"}
    assert line["ticket"] == {"side": "long", "type": "limit", "entry": "662", "stop": "650", "target": None,
                              "size": "1", "size_typed": False, "leverage": "3", "risk_typed": None,
                              "leverage_typed": None}
    #: EVERY FACT OF THE VERSION, FIRED OR NOT (PO-REQ-09)
    assert [f["id"] for f in line["facts"]] == [i for i in cm.load().ids if i in fx.FACTS]
    assert "D7" in rc.fired_ids(line["facts"]) and line["worst_fill"]["usd"]
    assert line["hash"] == got["hash"] and line["session"] is None
    #: AT-9: THE RECORD AND ITS VERSION GIVE THE SAME ROWS AGAIN (PO-REQ-86)
    again = select(line["facts"], cm.load(line["catalogue"]), side=line["ticket"]["side"], said=line["said"])
    assert again["rows"] == line["shown"] and again["dropped"] == line["dropped"]


def test_the_same_state_drawn_once_held_once_and_its_session_opened_by_its_flag(scene):
    s = scene
    _review(s, {"coin": "COINA", "base": 7, "why": "change"})
    _review(s, {"coin": "COINA", "base": 7, "why": "change"})                 # nothing changed: nothing written
    _at(s.desk, s.t + 3_000)
    status, got = _review(s, {"coin": "COINA", "base": 7, "why": "held"})
    _review(s, {"coin": "COINA", "base": 7, "why": "held"})
    assert status == 200
    drawn, held = _lines(s.desk)
    assert held == {"kind": "held", "v": 1, "t_ms": s.t + 3_000, "coin": "COINA", "session": f"COINA@{s.t}",
                    "hash": drawn["hash"]}
    #: A CHANGE OF THE TICKET: a new drawn state, in the session under way
    _keep_ticket(s.desk, B, "COINA", 8, dict(s.order, stop="648"))
    _at(s.desk, s.t + 9_000)
    _review(s, {"coin": "COINA", "base": 8, "why": "change"})
    assert _lines(s.desk)[-1]["session"] == f"COINA@{s.t}" and _lines(s.desk)[-1]["ticket"]["stop"] == "648"


def test_a_state_with_no_flag_opens_no_session(desk_scene):
    s = desk_scene
    desk = s.tn.sc.service.web
    order = dict(fixture("D7", "swing", "long")[0], target="679")
    desk.preorder = Maps(world())
    _keep_ticket(desk, B, "COINA", 3, order)
    t = int(desk.clock() * 1000)
    _review(s, {"coin": "COINA", "base": 3, "why": "change"})
    _at(desk, t + 3_000)
    _review(s, {"coin": "COINA", "base": 3, "why": "held"})
    assert [x.get("session") for x in _lines(desk)] == [None, None]


def _journal(desk, account, *entries):
    st = desk.trading._state(account)._inner
    doc = st._load()
    doc["journal"] = {f"{e['coin']}@{e['at']}": e for e in entries}
    st._save(doc)


def test_at20_through_the_route_a_sent_entry_s_outcome_and_its_rows_already_said(scene):
    s = scene
    _review(s, {"coin": "COINA", "base": 7, "why": "change", "alert": ALERT})
    _at(s.desk, s.t + 3_000)
    _review(s, {"coin": "COINA", "base": 7, "why": "held", "alert": ALERT})
    #: « PLACE ORDER »: the relay journals the entry; nothing of the review is written at the press
    sent = {"coin": "COINA", "at": s.t + 20_000, "long": True, "gtc": True, "limit": "662", "qty": "1", "stop": "650",
            "target": None, "cloid": "0x" + "ab" * 16}
    _journal(s.desk, B, sent)
    before = len(_lines(s.desk))
    #: THE NEXT REVIEW REQUEST WRITES THE OUTCOME, the same order again on the same market: D7 already said
    _keep_ticket(s.desk, B, "COINA", 9, s.order)
    _at(s.desk, s.t + 60_000)
    _review(s, {"coin": "COINA", "base": 9, "why": "change"})
    new = _lines(s.desk)[before:]
    outcome = next(x for x in new if x["kind"] == "outcome")
    assert outcome["outcome"] == "sent" and outcome["entry"] == {"cloid": sent["cloid"], "at": sent["at"]}
    assert outcome["session"] == f"COINA@{s.t}" and outcome["alert_id"] == ALERT
    drawn = next(x for x in new if x["kind"] == "drawn")
    assert {"id": "D7", "step": "already said"} in drawn["dropped"] and drawn["session"] is None
    assert drawn["said"][0]["id"] == "D7"


def test_at20_through_the_route_a_flagged_ticket_left_60_minutes_is_abandoned(scene):
    s = scene
    _review(s, {"coin": "COINA", "base": 7, "why": "change"})
    _at(s.desk, s.t + 3_000)
    _review(s, {"coin": "COINA", "base": 7, "why": "held"})
    _journal(s.desk, B)
    _at(s.desk, s.t + 3_000 + 59 * MIN)
    _keep_ticket(s.desk, B, "COINB", 1, s.order)
    _review(s, {"coin": "COINB", "base": 1, "why": "change"})                # any review of the account's
    assert not [x for x in _lines(s.desk) if x["kind"] == "outcome"]
    _at(s.desk, s.t + 3_000 + 61 * MIN)
    _review(s, {"coin": "COINB", "base": 1, "why": "change"})
    [outcome] = [x for x in _lines(s.desk) if x["kind"] == "outcome"]
    assert outcome["outcome"] == "abandoned" and outcome["entry"] is None and outcome["coin"] == "COINA"


def test_an_answer_pending_while_no_map_serves_or_the_ticket_is_not_drawn_at_that_revision(scene):
    s = scene
    assert _review(s, {"coin": "COINA", "base": 6, "why": "change"}) == (200, {"base": 6, "pending": True})
    s.desk.preorder = Maps(None)
    assert _review(s, {"coin": "COINA", "base": 7, "why": "change"}) == (200, {"base": 7, "pending": True})
    assert _lines(s.desk) == []


def test_a_review_on_a_partial_map_says_it_has_more_to_read_and_is_the_same_state(scene):
    """Vincent, 2026-12-23: « La revue doit être quasi instantanée »: drawn at once on what the files hold, its answer
    opened by `review.MORE` so that the page asks again, a series not there yet « Checking… »; the state's hash is
    the rows' alone."""
    s, desk = scene, scene.desk
    whole = _review(s, {"coin": "COINA", "base": 7, "why": "change"})[1]
    desk.preorder.m = dict(desk.preorder.m, partial=True)
    partial = _review(s, {"coin": "COINA", "base": 7, "why": "change"})[1]
    assert partial == dict(whole, html=rv.MORE + whole["html"].replace("Not read", "Checking\u2026")) and not whole["html"].startswith(rv.MORE)
    assert rv.MORE not in json.dumps(_lines(desk))


def test_a_ticket_without_an_entry_computes_nothing(scene):
    """PO-REQ-55: no size, no review — no map asked, nothing written."""
    s = scene
    _keep_ticket(s.desk, B, "COINA", 7, s.order, qty=None)
    assert _review(s, {"coin": "COINA", "base": 7, "why": "change"}) == (200, {"base": 7, "hash": None, "html": ""})
    assert s.desk.preorder.asked == [] and _lines(s.desk) == []


def test_s5_4_a_version_with_book_rows_reviews_the_kept_book_and_wants_it(scene, monkeypatch):
    """AD-96: the route gives the review the desk's kept reads (no read at the request) and, the order's book facts
    applying, wants the coin; a version without them wants nothing."""
    from openinterests.preorder import book as bk
    from tests.test_preorder_book import ASKS, BIDS, answer, with_rows
    s = scene
    _keep_ticket(s.desk, B, "COINA", 7, dict(s.order, target="668"))
    s.desk.preorder = Maps(dict(world(), coin="COINA"))
    posted = []
    books = bk.Books(s.desk.service._momentum, post=lambda body: posted.append(body) or {})
    books.start = lambda: books
    books.note("COINA", answer(s.t - 2_000, BIDS, ASKS), s.t)
    s.desk.books = books
    v3 = cm.load("v0003")
    monkeypatch.setattr(cm, "load", lambda *a, **k: v3)
    _review(s, {"coin": "COINA", "base": 7, "why": "change"})
    assert books.wanted(s.t) == {}                          # a version without a book row: nothing wanted
    rows = with_rows()
    monkeypatch.setattr(cm, "load", lambda *a, **k: rows)
    _keep_ticket(s.desk, B, "COINA", 8, dict(s.order, target="668", stop="649"))
    status, _got = _review(s, {"coin": "COINA", "base": 8, "why": "change"})
    assert status == 200 and posted == []
    line = _lines(s.desk)[-1]
    assert line["base"] == 8
    assert line["horizon"]["value"] == "intraday" and line["inputs"]["Book"]["state"] == "read"
    assert {f["id"] for f in line["facts"] if f["read"] and f["applicable"]} >= {"I5", "D5", "T3"}
    assert set(books.wanted(s.t)) == {"COINA"}


@pytest.mark.parametrize("body", [{"coin": "COINA", "base": "7"}, {"coin": "COINA", "base": True},
                                  {"coin": "COINA", "base": 7, "why": "press"}, {"base": 7}])
def test_a_malformed_request_is_refused_and_writes_nothing(scene, body):
    assert _review(scene, body)[0] == 400 and _lines(scene.desk) == []


def test_an_alert_not_an_event_id_is_none(scene):
    _review(scene, {"coin": "COINA", "base": 7, "why": "change", "alert": "../x"})
    assert _lines(scene.desk)[0]["alert_id"] is None


def test_no_account_named_is_refused_never_reviewed_as_nobody(scene, monkeypatch):
    def nobody(*a, **k):
        raise af.NoAccount("no account named")
    monkeypatch.setattr("openinterests.preorder.account.inputs", nobody)
    assert _review(scene, {"coin": "COINA", "base": 7, "why": "change"})[0] == 403
    assert _lines(scene.desk) == []


def test_each_account_s_record_in_its_own_folder(scene):
    s = scene
    _keep_ticket(s.desk, A, "COINA", 7, s.order)
    assert _review(s, {"coin": "COINA", "base": 7, "why": "change"}, who="A")[0] == 200
    assert _lines(s.desk, A) and _lines(s.desk, B) == []
    #: B's revision is B's: A's ticket is never B's
    assert _review(s, {"coin": "COINA", "base": 7, "why": "change"})[0] == 200
    assert len(_lines(s.desk, B)) == 1


# -- AT-14: nothing between the ticket and « Place order » ----------------------------------------------------------------

def test_at14_the_review_takes_no_lock_of_the_desk(scene):
    s = scene
    taken, done = threading.Event(), threading.Event()

    def hold():
        with af.serving(B):
            lock = s.desk.lock()
        with s.desk.service._verrou, lock:
            taken.set()
            done.wait(20)
    threading.Thread(target=hold, daemon=True).start()
    assert taken.wait(5)
    try:
        start = time.monotonic()
        assert _review(s, {"coin": "COINA", "base": 7, "why": "change"})[0] == 200
        assert time.monotonic() - start < 5
    finally:
        done.set()


def _names(fn) -> set:
    tree = ast.parse(textwrap.dedent(inspect.getsource(fn)))
    return {n.attr if isinstance(n, ast.Attribute) else n.id for n in ast.walk(tree)
            if isinstance(n, (ast.Attribute, ast.Name))}


def test_at14_the_press_and_the_preparation_never_call_nor_wait_for_the_review():
    for fn in (W.Desk.place, W.Desk.prepare, W.Desk.approve_asset, W.Desk.press, W.Desk._drawn_preparation):
        assert not {"review", "preorder", "_preorder_worker"} & _names(fn), fn.__name__


def test_at14_the_kept_ticket_changes_nothing_of_the_preparation_s_answer(scene, monkeypatch):
    s = scene
    drawn = {"coin": "COINA", "panel": "prepare", "rev": 4, "draft": {"direction": "long"}, "figures": None, "now": "1"}
    monkeypatch.setattr(W.Desk, "_drawn_preparation", lambda self, coin, draft=None: drawn)
    with af.serving(B):
        assert s.desk._preparation("COINA") is drawn
        assert s.desk._per_account("ticket")["COINA"]["rev"] == 4
        #: A PREPARATION NOT SAVED (the position tool's) is not the ticket
        s.desk._preparation("COINA", {"direction": "short"})
        assert s.desk._per_account("ticket")["COINA"]["draft"] == {"direction": "long"}


def test_a_market_s_book_moving_a_tick_is_not_a_new_state():
    """A Market's price is the book's of each drawing: the same state settles (adversarial review of 1de0a541)."""
    market = {"side": "long", "type": "market", "entry": "662.1", "stop": "650", "target": None, "size": "1",
              "size_typed": False, "leverage": "3"}
    assert rv.hash_of(market, []) == rv.hash_of(dict(market, entry="662.3", size="0.98", leverage="4"), [])
    typed = dict(market, size_typed=True)
    assert rv.hash_of(typed, []) == rv.hash_of(dict(typed, entry="662.3"), [])
    assert rv.hash_of(typed, []) != rv.hash_of(dict(typed, size="2"), [])
    #: A RISK OR A LEVERAGE CHOSEN FOR THE TRADE is typed: a new state (reviews of 2e912f64)
    assert rv.hash_of(market, []) != rv.hash_of(dict(market, risk_typed="25"), [])
    assert rv.hash_of(market, []) != rv.hash_of(dict(market, leverage_typed="20"), [])
    assert rv.hash_of(dict(market, type="limit"), []) != rv.hash_of(dict(market, type="limit", entry="662.3"), [])


# -- AT-16: no read on typing --------------------------------------------------------------------------------------------

class Raising:
    def __getattr__(self, name):
        raise AssertionError(f"a read at the review: {name}")


def test_s5_the_profile_s_style_reaches_the_horizon_and_g1():
    """PO-REQ-82, PO-REQ-83 (framing 99-pre-order-review-s5): the style the account set on Risk is the one the review
    reads, never a « swing » written in the code: G1 fires on Swing, does not run on Intraday; a plan without a target
    takes the Profile's style as its horizon."""
    from openinterests.market import horizon as hz
    from openinterests.preorder import account as pa
    order, m, _ = fixture("G1", "swing", "long")

    class Maps:
        def map(self, coin, now_ms):
            return m

    def review(style, o=order):
        acc = pa.assemble(o["coin"], m["close_ms"], fills=None, funding=None, positions=None, record=None, limits={},
                          style=style)
        got = rv.run(o, m["close_ms"] + 90_000, maps=Maps(), account=acc, catalogue=cm.load())
        return got, {f["id"]: f for f in got["facts"]}["G1"]
    got, g1 = review(None)
    assert g1["fired"] and got["horizon"] == {"value": hz.INTRADAY, "reason": hz.TARGET_NEAR}
    assert review(hz.SWING)[1]["fired"]
    got, g1 = review(hz.INTRADAY)
    assert not g1["applicable"] and not g1["fired"]
    no_target = {k: v for k, v in order.items() if k != "target"}
    assert review(None, no_target)[0]["horizon"] == {"value": hz.SWING, "reason": hz.DEFAULT}
    assert review(hz.INTRADAY, no_target)[0]["horizon"] == {"value": hz.INTRADAY, "reason": hz.PROFILE}


def test_at16_a_review_reads_nothing_it_asks_the_map_held_and_queues_what_is_missing(tmp_path):
    order, m, acc = fixture("D7", "swing", "long")
    w = wk.Worker(tmp_path, reads=Raising(), clock=lambda: m["close_ms"] / 1000 + 90)
    now = m["close_ms"] + 90_000
    assert rv.run(dict(order, coin="ETH"), now, maps=w, account=acc, catalogue=cm.load()) == {"pending": True}
    assert w.status()["queue"] == 1                                     # wanted, never built here
    w._remember(m)
    got = rv.run(dict(order, coin="ETH"), now, maps=w, account=acc, catalogue=cm.load())
    assert not got["pending"] and got["shown"][0]["id"] == "D7"


def test_the_page_opened_by_an_account_prepares_its_review_and_a_failure_never_touches_the_view(scene, monkeypatch):
    """The team's review of 2026-12-23: the slow read starts while the chart is read, not at the first order prepared."""
    desk, opened = scene.desk, []
    desk.preorder.opened = opened.append
    #: THE VIEW ONCE THE BROWSER HAS GIVEN ITS READS: drawn (its own tests hold what it draws)
    monkeypatch.setattr(desk, "_asset_view", lambda coin, **k: {"panes": {}, "counts": {}})
    status, text = _call(scene.port, "GET", W.ASSET_VIEW_PATH + "?coin=COINA", cookie=scene.cookies["B"])
    assert status == 200 and opened == ["COINA"]

    def broken(coin):
        raise RuntimeError("disk full")
    desk.preorder.opened = broken
    assert _call(scene.port, "GET", W.ASSET_VIEW_PATH + "?coin=COINA", cookie=scene.cookies["B"])[0] == 200


def test_the_worker_counts_its_reads_on_the_entries_own_clock_never_the_desk_s_whole_seconds(scene, monkeypatch):
    """The review of 3a093ea3: `Desk.clock` tells whole seconds, on which a wait of a fraction of one never ends
    (`FrozenClock`); a spend dated by another clock than the entries' makes their shared minute unreadable."""
    import time
    from types import SimpleNamespace

    from openinterests.preorder import worker
    desk = scene.desk
    monkeypatch.setattr(worker.Worker, "start", lambda self: self)
    entries = lambda: 1_700_000_000.25                  # noqa: E731
    for trading, clock in ((SimpleNamespace(budget=SimpleNamespace(clock=entries)), entries), (None, time.time)):
        monkeypatch.setattr(desk, "trading", trading)
        monkeypatch.setattr(desk, "preorder", None)
        assert desk._preorder_worker().clock is clock


def test_the_review_reads_the_open_interest_the_price_and_the_flows_the_page_shows_at_its_instant(scene, monkeypatch):
    """Winston's review of the shared data (2026-12-23): the review read them at the last close, the page beside it now:
    one hour's change had the opposite sign in half of the cases at the hour's end. Levels, candles and the volume
    against its usual stay the close's."""
    from decimal import Decimal as D
    from openinterests.app import columns
    s = scene
    H = 3_600_000
    t = s.t // H * H + 50 * MIN
    _at(s.desk, t)
    row = {"cvd_perps_pct": {"1h": "-7.5"}, "spot_cvd_pct": {"1h": "3"}, "volume_x": {"1h": "9"}}
    cap = {"t_ms": t - MIN, "ctx": {"COINA": ["1100", "660", "660", "0.00001", "9000000"]}, "prev_day": {"COINA": "600"},
           "categories": {}}
    bases = {"1h": {"COINA": ["1000", "550", "550", "0", "1"]}, "4h": {"COINA": ["2200", "330", "330", "0", "1"]},
             "24h": {"COINA": ["1000", "600", "600", "0", "1"]}}
    extra = {"markets": {"COINA": row}, "at": {"COINA": t - 40 * MIN}}
    monkeypatch.setattr(s.desk, "_left_table", lambda root, now_ms, per=True: (
        cap, bases, extra, (columns.facts(cap, bases, extra, now_ms=now_ms), None)))
    seen, run = [], rv.fx.evaluate
    monkeypatch.setattr(rv.fx, "evaluate", lambda order, m, *a, **k: seen.append(m) or run(order, m, *a, **k))
    held = s.desk.preorder.m
    before = json.dumps(held, default=str, sort_keys=True)
    assert _review(s, {"coin": "COINA", "base": 7, "why": "change"})[0] == 200
    got, shown = seen[-1], columns.facts(cap, bases, extra, now_ms=t)["COINA"]
    for w in ("1h", "4h", "24h"):
        assert D(got["oi"]["change"][w]) == shown["oi_change"][w] and D(got["moves"][w]["pct"]) == shown["price_change"][w]
        assert got["moves"][w].get("volume_x") == (held["moves"].get(w) or {}).get("volume_x")
    assert D(got["moves"]["1h"]["usd"]) == 110 and D(got["oi"]["usd"]["1h"]) == 66_000
    assert got["flow"]["row"]["cvd_perps_pct"] == {"1h": "-7.5"}
    assert got["inputs"]["Flows"] == {"state": "read", "age_s": 2400, "why": None}
    assert got["inputs"]["Open interest"]["state"] == "read" and got["inputs"]["Open interest"]["age_s"] == 60
    assert got["levels"] == held["levels"] and got["profiles"] == held["profiles"]
    #: THE MAP HELD, shared by every account, never changed
    assert json.dumps(held, default=str, sort_keys=True) == before

    #: A CAPTURE LATE, a coin it lacks or figures that break: the close's, never an old figure as now's, never no review
    for left in (lambda *a, **k: (dict(cap, t_ms=t - 3 * H), bases, extra, ({}, None)),
                 lambda *a, **k: (dict(cap, ctx={}), bases, {}, ({}, None)), lambda *a, **k: 1 / 0):
        monkeypatch.setattr(s.desk, "_left_table", left)
        assert _review(s, {"coin": "COINA", "base": 7, "why": "change"})[0] == 200
        assert seen[-1]["oi"] == held["oi"] and seen[-1]["moves"] == held["moves"] and seen[-1]["flow"] == held["flow"]
