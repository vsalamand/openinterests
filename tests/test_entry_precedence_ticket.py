"""THE ROOM KEPT FOR A COLD TICKET (Codex adversarial review of 5e6bc776, [high]: a cold builder's ticket on Testnet read
82 and more where VIEW_ROOM kept 60 — the background at its allowance, ticket and R0 509 past the line, the first entry
« Busy » still). The room kept from the background is its path's R0 and its COLD TICKET'S READS (`budget.ticket_bodies`):
what the real preparation of a ticket reads at Hyperliquid, nothing kept yet — proved against that preparation here."""
from __future__ import annotations

import json

import pytest

from openinterests.market import candles as cd
from openinterests.orders import budget as B
from openinterests.orders import relay as RL
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam


def _signed_scene(tmp_path, monkeypatch, path, market, net="testnet"):
    """The signed asset page of account B over the trading double, its desk's reads in the machine's budget as `serve`
    wires them, on Testnet's discovery path (R0 509) or the exact one (330); `market` Hyperliquid's own (AVAX) or a
    builder's (`scpe:SHAU`)."""
    from tests.test_orders_desk import _enabled, _signed_in
    from tests.test_orders_hip3 import COIN, DEXES, Builder
    monkeypatch.setenv("OI_NETWORK", net)
    if market == "builder":
        from openinterests.app.web_decide import Desk, Sessions
        from openinterests.market import capture
        from tests.manual_scene import Manual
        s = Manual(tmp_path, mark="10.5", coin=COIN)
        s.tn.book.max_leverage[COIN] = 3
        capture.append(s.root, {"t_ms": s.now_ms() - 60_000, "ctx": {COIN: ["2000000", "10.5", "10.5", "-0.00001",
                                                                          "5e7"]}, "prev_day": {COIN: "10"}})
        s.desk = Desk(s.tn.sc.service, Sessions(s.root / "sessions.json", clock=lambda: s.tn.sc.t))
        _signed_in(s, monkeypatch)
        s.hl = s.desk.trading.hl = Builder()
        s.hl.withdrawable, s.hl.main = "1000.0", "0.0"
        s.hl.testnet_dexes = path == "testnet"
        s.coin, listed = COIN, DEXES
    else:
        from tests.test_asset_page import scene
        s = _signed_in(scene(tmp_path), monkeypatch)
        s.coin, listed = "AVAX", [None]
        if path == "testnet":                                   # Testnet's 287 builders' dexes: found by the fills
            info = s.hl.info

            def testnet(body):
                if body["type"] == "perpDexs":
                    return [None] + [{"name": f"t{i}"} for i in range(300)]
                if body.get("dex"):
                    return {"withdrawable": "0", "assetPositions": []} if body["type"] == "clearinghouseState" else []
                return info(body)
            s.hl.info = testnet
    _enabled(s)
    reader = s.desk.service._reader                             # the scene's Testnet double knows no `perpDexs`
    s.desk.service._reader = s.desk.trading.budget.reader(
        lambda body: list(listed) if body["type"] == "perpDexs" else reader(body))
    s.desk.trading.budget.minute = B.MINUTE
    s.waited = []
    s.desk.trading.budget.sleep = lambda dt: (s.waited.append(dt), setattr(s.tn.sc, "t", s.tn.sc.t + dt))
    return s


def _filled(s):
    """The background at its allowance — the Markets pass and the editor read until each waits — and the prices kept
    warm at theirs (`metaAndAssetCtxs`, 20 a read)."""
    clock = lambda: s.tn.sc.t                                   # noqa: E731
    passing = cd.pacer_for(s.root, "markets-facts", budget_per_min=600, share=cd.PASS_SHARE, clock=clock)
    editor = cd.pacer_for(s.root, "strategy-editor", clock=clock)
    pages = B.Budget(s.root, clock=clock)
    while passing._try(21) is None:
        pass
    while editor._try(2) is None:
        pass
    with B.background(), B.warming():
        try:
            while True:
                pages.spend(20)
        except B.Yielded:
            pass
    return passing


def _cold_ticket(s) -> dict:
    """THE REAL COLD TICKET, AS ITS PAGE MAKES IT: the page's first view — the account's own reads its browser's, given
    back (`ui.oiOwnRead`) —, then its ticket (stop, Target), quoted on them; the server's reads a page's
    (`budget.background`, as `PAGE_ROUTES`) — a ticket's (`budget.ticket`, as `TICKET_ROUTES`). Its answer, the ticket
    drawn."""
    from tests.test_orders_desk import _as_b
    from tests.test_read_budget_pages import _browser
    with B.background(), B.ticket():
        _browser(s, s.coin)
        out = _as_b(s, s.desk.prepare, s.coin, {"kind": "market", "stop": "10", "target": "12"})
    assert out["ok"] and "reads" not in out, out
    return out


def _spent(s) -> int:
    path = s.root / "reads" / "window.json"
    if not path.exists():
        return 0
    return sum(x[1] for x in json.loads(path.read_text()) if x[0] > s.tn.sc.t - 60)


@pytest.mark.parametrize("market", ("own", "builder"))
@pytest.mark.parametrize("path", ("testnet", "exact"))
def test_a_cold_ticket_then_the_first_entry_with_the_background_at_its_allowance(tmp_path, monkeypatch, sdk_types, path,
                                                                               market):
    """The background read to its allowance (`budget.background_line`); then THE REAL COLD TICKET — the page's first view
    of the market and its quote, nothing kept, its reads a page's (`budget.background`) —: its prices shown, its « Place
    order » usable; then the first entry admitted at once and placed, on Hyperliquid's own market and a builder's, on
    Testnet's discovery path (R0 509) and the exact one (330)."""
    from tests.test_signed_requote import _Page
    s = _signed_scene(tmp_path, monkeypatch, path, market)
    passing = _filled(s)
    assert _spent(s) <= B.background_line() and passing._try(21) is not None
    before = _spent(s)
    v = _cold_ticket(s)
    q = v["state"]["figures"]["quote"]
    assert f'data-go="place" data-quote="{q["id"]}">Place order</button>' in v["panel"]
    assert _spent(s) - before <= B.ticket_room("testnet")       # within the room kept for it
    page = _Page(s)
    page.prepare = lambda quote: page.post(RL.PREPARE_PATH, {"coin": s.coin, "gesture": "enter", "quote": quote,
                                                             "gid": page.gid})[1]
    assert page.until(q["id"]) == {"done": True, "say": None}
    assert s.waited == [] and s.hl.position > 0


@pytest.mark.parametrize("market", ("own", "builder"))
def test_the_cold_ticket_s_room_is_what_its_preparation_reads(tmp_path, monkeypatch, sdk_types, market):
    """`budget.ticket_bodies`, the room kept for a cold ticket, IS what its real preparation reads at Hyperliquid on
    Testnet — every read the server makes for it, the desk's and its trading's, as many times as made (the view's own
    account reads its browser's, never counted) —, and what it spends in the minute."""
    s = _signed_scene(tmp_path, monkeypatch, "testnet", market)
    seen, charge = [], B.Budget.charge

    def charged(self, bodies, **k):
        seen.extend(bodies)
        return charge(self, bodies, **k)
    monkeypatch.setattr(B.Budget, "charge", charged)
    before = _spent(s)
    _cold_ticket(s)

    def shape(bodies):
        """Each body as its kind: its market's coin and dex named alike; an account's state on any dex alike (its own, or
        another its view shows — 2 each)."""
        return sorted(json.dumps({k: ("x" if k in ("coin", "user") else "builder" if k == "dex" else v)
                                  for k, v in b.items() if not ("user" in b and k == "dex")}, sort_keys=True)
                      for b in bodies)
    desk, trading = B.ticket_bodies("testnet", market == "builder")
    assert shape(seen) == shape(desk + trading)
    assert _spent(s) - before == sum(B.weight(b) for b in desk + trading) <= B.ticket_room("testnet")
    assert B.ticket_room("testnet") == 146 and B.ticket_room("mainnet") == 106


@pytest.mark.parametrize("net", ("testnet", "mainnet"))
def test_the_background_readers_keep_the_room_the_budget_prices(net, monkeypatch):
    """The Markets pass and the editor (`candles`, which import nothing of the signed trading) keep under the entries'
    line the very room `budget.entry_room` prices on the bodies an entry and its cold ticket read."""
    monkeypatch.setenv("OI_NETWORK", net)
    assert cd.ENTRIES_LINE == B.MINUTE - B.RESERVE and cd.ENTRY_ROOM[net] == B.entry_room()
    assert cd._background_line() == B.background_line()


@pytest.mark.parametrize("net", ("testnet", "mainnet"))
def test_a_page_s_prices_kept_warm_read_again_once_the_minute_clears(tmp_path, monkeypatch, sdk_types, net):
    """Codex adversarial review of 316a9b50: the warm prices' share left 4 on Testnet — a `metaAndAssetCtxs` kept warm
    (20) never read again. The real warm job: deferred while the minute is full, read again once it clears."""
    import threading
    s = _signed_scene(tmp_path, monkeypatch, "testnet", "own", net=net)
    svc = s.desk.service
    svc.warm_lock = threading.Lock()
    read, reader = [], svc._reader
    def made(body):                                         # a read made: admitted by the budget, then answered
        got = reader(body)
        read.append(body["type"])
        return got
    svc._reader = made
    cd.SharedPacer(s.root / "reads", "orders", clock=lambda: s.tn.sc.t).take(B.MINUTE - B.RESERVE, 1 << 62)
    job = svc.warm_job()
    job()
    assert read == []                                       # deferred, the page keeps what it showed
    s.tn.sc.t += 61                                         # the minute clears
    svc.warm_job()()
    assert read == ["metaAndAssetCtxs"]


def test_a_ticket_s_reads_pass_the_pages_share_full_bounded_by_the_line_only(tmp_path, monkeypatch, sdk_types):
    """Framing 66, after the second pass on this mechanism: a ticket's reads — its prices, what makes its button usable,
    the page's and its trading's — are bounded by the entries' line only, never by the pages' share: the pages' share
    full of other views, the cold ticket read whole, its « Place order » usable."""
    s = _signed_scene(tmp_path, monkeypatch, "testnet", "builder")
    pages = B.Budget(s.root, clock=lambda: s.tn.sc.t)
    with B.background():                                    # other pages' views: the share full
        try:
            while True:
                pages.spend(2)
        except B.Yielded:
            pass
    v = _cold_ticket(s)
    q = v["state"]["figures"]["quote"]
    assert f'data-go="place" data-quote="{q["id"]}">Place order</button>' in v["panel"]
