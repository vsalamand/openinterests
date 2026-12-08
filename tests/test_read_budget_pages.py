"""THE SERVER'S READS OUTSIDE A GESTURE NEVER EAT THE EXITS' RESERVE (Vincent's objection to #1445, O1), AND A TICKET IS
DRAWN FROM ITS BROWSER'S READS (mandate §4.3; the weights of 2026-11-20: 232 units of each ticket read by the server).

A page's read — a display kept warm, a view, a ticket drawn — is written in the machine's one minute only while it stays
under the entries' line (MINUTE - RESERVE); past it, not made: the page keeps what it showed. A signed account's ticket
is drawn as its view is: from the reads its page gives, the same body read once; the markets' listing the first half of
`metaAndAssetCtxs`, never a `meta` read of its own."""
from __future__ import annotations

import json
import re

import pytest

from openinterests.orders import budget as B
from openinterests.market import candles as cd
from tests.test_asset_page import scene
from tests.test_orders_desk import B as ACCOUNT, _as_b, _enabled, _signed_in
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam

TICKET = {"kind": "market", "stop": "10", "target": "12"}


class Clock:
    def __init__(self):
        self.t = 1_800_000_000.0

    def __call__(self):
        return self.t


def _window(root) -> int:
    path = root / "reads" / "window.json"
    return sum(x[1] for x in json.loads(path.read_text())) if path.exists() else 0


@pytest.mark.parametrize("net", ("mainnet", "testnet"))
def test_the_pages_and_the_pass_keep_to_their_shares_under_the_entries_line_an_entry_still_admitted(tmp_path, net,
                                                                                                    monkeypatch):
    """The architecture review of 2026-11-20, G1: yielding only at the entries' line, the pages and the hourly pass could
    keep every entry « Busy ». Each has its own share under the line — the pages PAGES, the pass within the background's
    one ceiling (framing 67: Mainnet 190; Testnet 61 while a signed asset page is open) — whatever the others leave:
    both full, an entry is admitted with all the room its reads need, and the exits keep their reserve."""
    from openinterests.orders import relay as RL
    monkeypatch.setenv("OI_NETWORK", net)
    r0 = RL.R0_EXACT if net == "mainnet" else RL.R0_DISCOVERY
    clock = Clock()
    if net == "testnet":
        cd.touch_present(tmp_path / "reads", clock())       # a signed asset page open
    b = B.Budget(tmp_path, clock=clock, sleep=lambda dt: pytest.fail("an exit waited"))
    passing = cd.pacer_for(tmp_path, "markets-facts", clock=clock, budget_per_min=600, share=B.PASS,
                           sleep=lambda dt: pytest.fail("the pass waited past its share"))
    with B.background():
        b.spend(B.PAGES)                                    # the pages' share, whole
        with pytest.raises(B.Yielded) as got:
            b.spend(2)                                      # past it: not made, not written
    assert got.value.keep_shown
    passed, t0 = 0, clock.t
    while clock.t < t0 + 59:                                # the pass's own loop, smoothed, up to the ceiling
        wait = passing._try(1)
        if wait is None:
            passed += 1
        else:
            clock.t += min(wait, t0 + 59 - clock.t + 0.01)
    assert passed == cd.BACKGROUND_SHARE[net][1] <= B.PASS  # past it: it waits, whatever the minute leaves
    rid = b.reservation(r0)                                 # an entry admitted, its press's reservation written
    with B.low(draw=rid):
        b.spend(20)
    assert _window(tmp_path) == B.PAGES + passed + r0 <= B.MINUTE - B.RESERVE
    b.spend(B.RESERVE, urgent=True)                         # the exits keep their reserve, whole


def test_a_page_s_read_never_passes_the_entries_line_either(tmp_path):
    clock = Clock()
    b = B.Budget(tmp_path, clock=clock, sleep=lambda dt: pytest.fail("an exit waited"))
    b.pacer.take(B.MINUTE - B.RESERVE - 20, 1 << 62)        # the entries and the rest, to 20 under the line
    with B.background():
        b.spend(20)                                         # to the line: made
        with pytest.raises(B.Yielded):
            b.spend(2)
    assert _window(tmp_path) == B.MINUTE - B.RESERVE
    b.spend(B.RESERVE, urgent=True)                         # the exits' 400, whole, at once
    assert _window(tmp_path) == B.MINUTE


def _browser(s, coin="AVAX"):
    """The page's view loop (`ui.oiOwnRead`): the reads the server names made by the browser at Hyperliquid, given back."""
    reads = []
    for _ in range(5):
        out = _as_b(s, s.desk.shown_view, coin, reads=reads)
        if "reads" not in out:
            return out, reads
        assert len({json.dumps(b, sort_keys=True) for b in out["reads"]}) == len(out["reads"])   # each named once
        reads = reads + [[b, s.hl.info(b)] for b in out["reads"]]
    raise AssertionError("never drawn")


def _quoteless(panel: str) -> str:
    return re.sub(r'data-quote="[0-9a-f]+"', 'data-quote=""', panel)


def test_a_signed_ticket_changed_is_drawn_from_its_page_s_last_reads_the_same_ticket_the_server_reading_none(
        tmp_path, monkeypatch, sdk_types):
    s = _signed_in(scene(tmp_path), monkeypatch)
    _enabled(s)
    _as_b(s, s.desk.prepare, "AVAX", TICKET)
    _browser(s)                                                        # its page's view: its reads, given
    asked, info = [], s.hl.info
    s.hl.info = lambda body: (asked.append(body), info(body))[1]
    out = _as_b(s, s.desk.prepare, "AVAX", {"stop": "10"})             # a change of the ticket
    assert out["ok"] and "reads" not in out
    assert [b for b in asked if b.get("user")] == []                   # nothing of the account read by the server
    s.hl.info = info
    by_server = _as_b(s, s.desk.asset_view, "AVAX")                    # the ticket as the server drew it before
    assert _quoteless(out["panel"]) == _quoteless(by_server["panel"])   # drawn the same
    assert out["state"]["figures"]["quote"]["qty"] == by_server["state"]["figures"]["quote"]["qty"]


def test_a_ticket_changed_with_no_reads_given_lately_is_read_here_within_the_pages_share(tmp_path, monkeypatch,
                                                                                         sdk_types):
    """Its page's reads older than GIVEN_MS, or a send of the account since: the ticket read here, as before — a page's
    reads, within the pages' share (`orders.budget.PAGES`)."""
    from openinterests.orders import relay as RL
    s = _signed_in(scene(tmp_path), monkeypatch)
    _enabled(s)
    _browser(s)
    s.tn.sc.t += RL.GIVEN_MS / 1000 + 1
    asked, info = [], s.hl.info
    s.hl.info = lambda body: (asked.append(body), info(body))[1]
    out = _as_b(s, s.desk.prepare, "AVAX", TICKET)
    assert out["ok"] and out["panel"] and [b for b in asked if b.get("user")]


def test_a_body_named_twice_in_one_batch_is_read_once(tmp_path, monkeypatch, sdk_types):
    s = _signed_in(scene(tmp_path), monkeypatch)
    asked, info = [], s.hl.info
    s.hl.info = lambda body: (asked.append(body["type"]), info(body))[1]
    body = {"type": "clearinghouseState", "user": ACCOUNT}
    with s.desk.trading.reading():
        got = s.desk.trading._read([body, {"type": "l2Book", "coin": "AVAX"}, dict(body)])()
    assert sorted(asked) == ["clearinghouseState", "l2Book"] and got[0] == got[2]


def test_the_pages_warm_the_markets_from_metaandassetctxs_never_a_meta_of_their_own(tmp_path, sdk_types):
    s = scene(tmp_path)
    assert [b["type"] for b in s.desk._page_bodies(None, "AVAX") if not b.get("user")] == ["metaAndAssetCtxs", "l2Book"]
    asked, read = [], s.desk.service._reader
    s.desk.service._reader = lambda body: (asked.append(body["type"]), read(body))[1]
    with s.desk.service.display_reads():
        assert "AVAX" in s.desk._traded_here() and s.desk._universe_of("AVAX")[0]["name"]
    assert "meta" not in asked


def test_a_display_read_past_the_line_keeps_what_was_last_read(tmp_path, monkeypatch, sdk_types):
    """O1: a price the page shows, its last read older than DISPLAY_STALE_MS, the minute at the entries' line — not read
    again: the last one served, dated when read (the page withdraws a price older than 15 s); nothing written."""
    s = _signed_in(scene(tmp_path), monkeypatch)
    svc, asked, read = s.desk.service, [], s.desk.service._reader
    svc._reader = s.desk.trading.budget.reader(lambda body: (asked.append(body["type"]), read(body))[1])
    with svc.display_reads():
        first = svc._prix_testnet("AVAX")
    assert asked == ["metaAndAssetCtxs"]
    s.tn.sc.t += 3600                                       # far past its display age
    s.desk.trading.budget.minute = B.MINUTE
    cd.pacer_for(s.root, "markets-facts", clock=s.desk.trading.budget.clock).take(B.MINUTE - B.RESERVE, 1 << 62)
    asked.clear()
    with B.background(), svc.display_reads():
        assert svc._prix_testnet("AVAX") == first
    assert asked == []
    with svc.display_reads():                               # the same read for anything but a page: made
        svc._prix_testnet("AVAX")
    assert asked == ["metaAndAssetCtxs"]


def _held_position(s):
    """A position held, its record as « Place order » writes it, its entry's fill at Hyperliquid."""
    from decimal import Decimal as D
    from openinterests.orders import relay as RL, sequences as SQ, state as ST
    s.hl.position, s.hl.entry, s.hl.mid = D("2"), D("10.2"), D("10.5")
    s.hl.resting = {1: {"c": "0x" + "a1" * 16, "tpsl": "sl", "px": "10", "b": False}}
    at = s.desk.trading._ms() - 60_000
    record = RL.opened_record(SQ.entry({"coin": "AVAX", "long": True, "qty": "2", "limit": "10.6", "stop": "10",
                                        "target": "12", "leverage": 3, "quote": "q"}, at))
    ST.State(s.root, ACCOUNT, "testnet").set_opened("AVAX", record)
    s.hl.fills = [{"coin": "AVAX", "px": "10.2", "sz": "2", "side": "B", "time": at + 1_000, "startPosition": "0.0",
                   "oid": 3, "fee": "0.0092", "tid": 3, "cloid": record["cloid"], "feeToken": "USDC", "crossed": True,
                   "hash": "0x" + "0" * 64}]


def _page(s):
    """The page's loop as `ui.oiOwnRead` plays it: the reads its last answer used made first, then those named."""
    used, n = list(getattr(s, "used_", [])), 0
    reads = [[b, s.hl.info(b)] for b in used]
    while True:
        out = _as_b(s, s.desk.shown_view, "AVAX", reads=reads, held=True)
        if "reads" not in out:
            s.used_ = out["used"]
            return out, [b["type"] for b, _ in reads]
        n += 1
        assert n <= 3
        reads += [[b, s.hl.info(b)] for b in out["reads"]]


def test_a_live_position_s_page_reads_its_fills_once_a_minute_not_at_every_view(tmp_path, monkeypatch, sdk_types):
    """The browser's reads of 2026-11-20 (the architecture review, G4): a live position's view every 5 s read its fills
    each time (20 units) for its fees so far. Served from what its page gave within GIVEN_MS; read again past it, or once
    they no longer add up to the position held."""
    from decimal import Decimal as D
    from openinterests.orders import relay as RL
    s = _signed_in(scene(tmp_path), monkeypatch)
    _enabled(s)
    _held_position(s)
    first, read = _page(s)
    assert "userFillsByTime" in read and "−$0.01" in first["panel"]
    again, read = _page(s)
    assert "userFillsByTime" not in read and again["panel"] == first["panel"]
    s.hl.position = D("3")                                  # added to: its fills of earlier no longer add up
    s.hl.fills.append(dict(s.hl.fills[0], sz="1", startPosition="2.0", tid=4, oid=4, time=s.hl.fills[0]["time"] + 1,
                           cloid=None))
    _out, read = _page(s)
    assert "userFillsByTime" in read
    s.tn.sc.t += RL.GIVEN_MS / 1000 + 1
    _out, read = _page(s)
    assert "userFillsByTime" in read                        # past GIVEN_MS: read again


def test_the_stops_after_read_orders_only_where_a_position_is_held(tmp_path, monkeypatch, sdk_types):
    s = _signed_in(scene(tmp_path), monkeypatch)
    _enabled(s)
    _as_b(s, s.desk.prepare, "AVAX", TICKET)
    _browser(s)
    asked = []
    for _ in range(4):
        out = _as_b(s, s.desk.shown_view, "AVAX", reads=asked)
        if "reads" not in out:
            break
        asked += [[b, s.hl.info(b)] for b in out["reads"]]
    #: FLAT ON A BUILDER'S DEX: its orders never read — but Portfolio's own (xyz), the top bar's « Open orders » (framing
    #: 88, C21: an order resting with no position), named with the view's first reads
    assert [b.get("dex") for b, _ in asked if b["type"] == "frontendOpenOrders" and b.get("dex")] == ["xyz"]


def test_what_a_page_gives_is_kept_only_as_asked_bounded_and_aged_per_read(tmp_path, monkeypatch, sdk_types):
    """Security review of 12abc8c6 (resource cap): the reads a page gives were kept whole, any key it sent, pruned only
    once all of an account's were old — a page could grow the service's memory without bound. Kept: only the reads the
    view used, each aged on its own (GIVEN_MS), at most MAX_SHOWN an account, within GIVEN_BYTES in all."""
    from openinterests.orders import relay as RL
    s = _signed_in(scene(tmp_path), monkeypatch)
    _enabled(s)
    _as_b(s, s.desk.prepare, "AVAX", TICKET)
    _view, reads = _browser(s)
    junk = [[{"type": "userFillsByTime", "user": ACCOUNT, "startTime": n}, [{"x": "y" * 1000}]] for n in range(40)]
    _as_b(s, s.desk.shown_view, "AVAX", reads=reads + junk[:RL.MAX_SHOWN - len(reads)])
    kept = s.desk.trading._given[ACCOUNT]
    assert all('"startTime": ' not in k or k in {RL.json.dumps(b, sort_keys=True) for b, _ in reads} for k in kept)
    assert len(kept) <= len(reads)
    s.tn.sc.t += RL.GIVEN_MS / 1000 + 1
    _browser(s)
    assert all(s.desk.trading._ms() - row[0] <= RL.GIVEN_MS for row in s.desk.trading._given[ACCOUNT].values())
    #: IN ALL, NEVER PAST GIVEN_BYTES: the oldest dropped first
    tr = s.desk.trading
    for n in range(200):
        tr._keep_given(f"0x{n:040x}", {f'{{"n": {n}}}': [{"x": "y" * 100_000}]})
    assert sum(len(RL.json.dumps(row[1])) for rows in tr._given.values() for row in rows.values()) <= RL.GIVEN_BYTES


def _reconciling(tmp_path, monkeypatch):
    """A signed account whose position's stop triggered at Hyperliquid (`test_orders_history`), the reconciliation a
    view starts run at once and counted (`Trading.later`)."""
    from tests.test_orders_history import _signed_scene, _stopped_out
    s = _signed_scene(tmp_path, monkeypatch)
    _held_position(s)
    _page(s)
    _stopped_out(s)
    s.started_ = []
    later = s.desk.trading.later
    s.desk.trading.later = lambda job: (s.started_.append(1), later(job).join())[1]
    return s


def test_a_flat_asset_page_with_nothing_to_reconcile_reads_nothing(tmp_path, monkeypatch, sdk_types):
    """A guard for the History's reconciliation (Fable's design of 2026-11-23, C1): once the trade is final, ten views of
    the flat market start nothing and read nothing of the account's history — no read a minute."""
    s = _reconciling(tmp_path, monkeypatch)
    s.tn.sc.t += 600                                        # past its funding's settling: final at its next pass
    _page(s)
    assert s.started_
    from openinterests.orders import journal
    assert {t["status"] for t in journal.trades(s.root, ACCOUNT, "testnet").values()} <= set(journal.FINAL)
    s.started_.clear()
    s.asked_.clear()
    for _ in range(10):
        s.tn.sc.t += 61
        _page(s)
    assert s.started_ == [] and not [b for b in s.asked_ if b["type"] in ("userFills", "userFunding")]


def test_the_reconciliation_started_by_a_view_stays_in_the_pages_share(tmp_path, monkeypatch, sdk_types):
    """The pages' share spent: the reconciliation a view starts reads nothing (`Yielded`), the view drawn all the same;
    the next view with room starts it again and History has the trade."""
    s = _reconciling(tmp_path, monkeypatch)
    cd.SharedPacer(s.root / "reads", "pages", clock=s.desk.clock).take(B.PAGES, 1 << 62, shared=False)
    s.asked_.clear()
    out, _read = _page(s)
    assert s.started_ and out["counts"]["History"] == 0
    assert not [b for b in s.asked_ if b["type"] in ("userFills", "userFillsByTime", "userFunding")]
    s.tn.sc.t += 61
    _page(s)
    assert _page(s)[0]["counts"]["History"] == 1
