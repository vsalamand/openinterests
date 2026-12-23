"""THE ENTRIES' LINE IN THREE BOUNDED COMPARTMENTS — framing 67 (« Recommandation », « États », « Bilan chiffré »,
« Preuves ciblées »); Vincent, 2026-11-23: build and deliver it on Testnet within the mandate.

Measured on Testnet on 2026-11-23 (198032b3): at 14:06 the first entry refused for its price after its protections, its
second press « Busy 36 s »; at 17:05 the Markets pass 294, the pages 130, the strategy editor 82 (a ticket's proposed
prices, counted in no share) — 506 under the entries' line of 800 —, the ticket « market » without its prices for 20 s,
the entry's R0 509 « Busy 27 s ». The line was promised several times: the pass 300, the pages 150, the capture, the
editor, the follow and the engine in no share, and an entry's whole reservation — 1 121 at worst on Testnet, 942 on
Mainnet. Now, under the line: the pages PAGES (a ticket, its corrections, its proposed prices; the visitors and the warm
prices together within PAGES - VIEW_ROOM = 40), the background one ceiling (Mainnet 192; Testnet 200 at rest, 61 while a
signed asset page is open), and an entry's whole reservation at its press — their sum at most the line. The exits'
reserve (400), the minute (1 200), the line (800), R0, the press's 12 s and every check unchanged.

Each on BOTH paths: Testnet's discovery (R0 509, a builder's market 578) and Mainnet's exact one (330)."""
from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from openinterests.market import candles as cd
from openinterests.orders import budget as B
from openinterests.orders import relay as RL
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam

LINE = B.MINUTE - B.RESERVE
NETS = ("testnet", "mainnet")
#: EACH NETWORK'S PATH: Testnet's 287 builders' dexes found by the account's fills (R0_DISCOVERY), Mainnet's 11 read one
#: by one (R0_EXACT)
PATH = {"testnet": "testnet", "mainnet": "exact"}
#: THE BACKGROUND'S READERS AND THE WEIGHT OF ONE OF THEIR READS (a candle series: 20 and one per 60 candles)
READERS = {"markets-facts": 21, "capture": 20, "strategy-editor": 22, "follow": 20, "strategies": 20}
ACCOUNT_READS = ("userAbstraction", "spotClearinghouseState", "clearinghouseState")


def _signed_scene(tmp_path, monkeypatch, path, market, net="testnet"):
    """The signed asset page of account B over the trading double, its desk's reads in the machine's budget as `serve`
    wires them, on Testnet's discovery path (R0 509) or the exact one (330); `market` Hyperliquid's own (AVAX) or a
    builder's (`scpe:SHAU`). (From #1505's tests, superseded.)"""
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
        #: THE ACCOUNT HAS TRADED IT: its funding names its dex — found by the discovery, read at the press and its two
        #: checks (Testnet's 575: R0 509 + 3 × 22)
        s.hl.funded = [{"time": int(s.tn.sc.t * 1000) - 60_000, "hash": "0x" + "0" * 64, "delta": {
            "type": "funding", "coin": COIN, "usdc": "-0.01", "szi": "0", "fundingRate": "0.0001"}}]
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
    s.net = net
    #: THE PAGE'S OPENING ALSO ASKS THE REVIEW'S DAY CANDLES, by the background, in a thread: its own test below holds them
    #: within the ceiling; here the scenes set the background's minute themselves
    s.desk.preorder = SimpleNamespace(needs=lambda who, coin: [])
    return s


def _clock(s):
    return lambda: s.tn.sc.t


def _spends(s) -> list:
    path = s.root / "reads" / "window.json"
    return [x for x in json.loads(path.read_text()) if x[0] > s.tn.sc.t - 60] if path.exists() else []


def _spent(s, who=None) -> int:
    return sum(x[1] for x in _spends(s) if who is None or (x[2] in who if isinstance(who, frozenset) else x[2] == who))


def _open(s) -> None:
    """A signed session's request on the asset's page, as the web service says it (`web_decide.PRESENT_ROUTES`)."""
    s.desk.trading.budget.present()


def _background_full(s) -> dict:
    """THE BACKGROUND'S MINUTE AT ITS CEILING, AS ITS READERS NOW LEAVE IT — smoothed (`candles._over_background`, framing
    67's « Décision consolidée »): its readers' reads spread over the minute just gone, each one's weight, up to the
    ceiling; then every reader, through its own pacer, waits."""
    pacers = {who: cd.pacer_for(s.root, who, clock=_clock(s), **(
        {"budget_per_min": 600, "share": cd.PASS_SHARE} if who == "markets-facts" else {})) for who in READERS}
    ceiling, now = cd.background_share(s.root / "reads", s.tn.sc.t, s.net), s.tn.sc.t
    reads, total = [], 0
    while total + min(READERS.values()) <= ceiling:
        who = list(READERS)[len(reads) % len(READERS)]
        if total + READERS[who] > ceiling:
            who = min(READERS, key=READERS.get)
        reads.append(who)
        total += READERS[who]
    for k, who in enumerate(reads):
        pacers[who].take(READERS[who], 1 << 62, at=now - 59 + 59 * k / max(len(reads), 1))
    assert all(pacers[who]._try(w) is not None for who, w in READERS.items())
    return pacers


def _visitors_full(s) -> None:
    """The prices kept warm (`metaAndAssetCtxs`, 20 a read) and visitors' pages (2 a read) at their ceiling: both
    `warming`, as the web service reads them (`web_decide._whose`)."""
    pages = B.Budget(s.root, clock=_clock(s))
    for w in (20, 2):
        with B.background(), B.warming():
            try:
                while True:
                    pages.spend(w)
            except B.Yielded:
                pass


def _bounded(s) -> None:
    """AT EVERY INSTANT: the pages within their share, the background within its ceiling (a signed asset page open),
    the whole minute under the entries' line — the exits' reserve whole."""
    pages, back = _spent(s, "pages"), _spent(s, cd.BACKGROUND)
    review = _spent(s, "review")
    assert review <= cd.REVIEW_MOST and (review == 0 or back + review <= cd.beside_room(s.net)), (back, review)
    assert pages <= B.PAGES and back <= cd.BACKGROUND_SHARE[s.net][1] and _spent(s) <= LINE, (pages, back, _spent(s))


def _watched(s) -> list:
    """Each read made at Hyperliquid, the compartments checked before it."""
    made, info = [], s.hl.info

    def read(body):
        _bounded(s)
        made.append(body)
        return info(body)
    s.hl.info = read
    return made


def _view(s):
    """The page's view loop (`ui.oiOwnRead`): the reads the server names made by the browser at Hyperliquid, given
    back — drawn around a read refused anywhere in it (`budget.yields`), its wait said as the web service says it
    (`web_decide._view`)."""
    from tests.test_orders_desk import _as_b
    reads = []
    for _ in range(5):
        with B.background(), B.yields() as yielded:
            out = _as_b(s, s.desk.shown_view, s.coin, reads=reads)
        if "reads" not in out:
            return dict(out, wait=yielded[0]) if yielded[0] else out
        reads = reads + [[b, s.hl.info(b)] for b in out["reads"]]
    raise AssertionError("never drawn")


def _prepare(s, changes) -> dict:
    """A change of the ticket, as its page sends it: a page's reads (`PAGE_ROUTES`) — a read refused anywhere in it
    (`budget.yields`) said with its wait as the web service says it (`web_decide._pressed`)."""
    from tests.test_orders_desk import _as_b
    with B.background(), B.yields() as yielded:
        out = _as_b(s, s.desk.prepare, s.coin, changes)
    return dict(out, wait=yielded[0]) if yielded[0] and out.get("ok") else out


def _cold_ticket(s) -> dict:
    """THE REAL COLD TICKET, AS ITS PAGE MAKES IT: the page's first view — its account's own reads its browser's —,
    then its ticket, quoted. Its answer, the ticket drawn."""
    _view(s)
    return _prepare(s, {"kind": "market", "stop": "10", "target": "12"} if s.coin == "AVAX"
                    else {"kind": "market", "stop": "10", "target": "12"})


def _usable(out) -> str:
    """Its prices shown and its « Place order » usable: the quote it presses."""
    assert out["ok"] and "reads" not in out and "wait" not in out, out
    q = out["state"]["figures"]["quote"]
    assert f'data-go="place" data-quote="{q["id"]}">Place order</button>' in out["panel"]
    return q["id"]


def _page(s):
    from tests.test_signed_requote import _Page
    page = _Page(s)
    page.prepare = lambda quote: page.post(RL.PREPARE_PATH, {"coin": s.coin, "gesture": "enter", "quote": quote,
                                                             "gid": page.gid})[1]
    return page


def _press(s, quote) -> dict:
    """« Place order », its page's loop until the gesture ends — each answer kept."""
    page, answers = _page(s), []
    asked = page.prepare
    page.prepare = lambda q: answers.append(asked(q)) or answers[-1]
    out = page.until(quote)
    return out, answers


def _reserved(s, monkeypatch) -> list:
    """AN ENTRY'S WHOLE COST, AS ITS PRESS HOLDS IT IN THE MINUTE: its compartment (`orders`, its reservation and what
    it drew) after its reservation and after its top-up (`Budget.reservation`, `Budget.top_up`) — R0, then what its
    reads priced beyond what it had left."""
    got, reservation, top_up = [], B.Budget.reservation, B.Budget.top_up

    def reserved(self, w, rid=None, **k):
        out = reservation(self, w, rid, **k)
        got.append(_spent(s, "orders"))
        return out

    def topped(self, rid, w):
        top_up(self, rid, w)
        got.append(_spent(s, "orders"))
    monkeypatch.setattr(B.Budget, "reservation", reserved)
    monkeypatch.setattr(B.Budget, "top_up", topped)
    return got


# -- 1. the addition ---------------------------------------------------------------------------------------------------

def test_the_line_and_the_background_said_by_the_readers_are_the_budget_s():
    """The background's readers import nothing of the signed trading: the line they keep is the budget's."""
    assert cd.ENTRIES_LINE == LINE and B.PAGES == cd.PAGES_SHARE and B.PASS == cd.PASS_SHARE
    assert B.BACKGROUND_SHARE is cd.BACKGROUND_SHARE
    #: SPOTTING'S RUN within the same ceiling (epic-spotting-notifications, AD-4)
    assert {"markets-facts", "capture", "strategy-editor", "follow", "strategies", "spotting"} <= cd.BACKGROUND
    assert "pages" not in cd.BACKGROUND and "orders" not in cd.BACKGROUND


#: THE JOURNEY'S TERMS, SIZED ONCE (`candles.ENTRY_JOURNEY`), each measured here on the real paths: what a press holds
#: at most (`relay.R0_*`; on a builder's market of Testnet its top-up: 578 measured, the framing's 575 « 509 + 3 × 22 »
#: and the 3 its answers' rows add), a cold ticket's reads (62, 82, 122 since 2026-12-08; 64, 84, 124 since framing 74's top bar; 86, 106, 146 before), an early reconfirmation's press's
ENTRY = {k: j["entry"] for k, j in cd.ENTRY_JOURNEY.items()}
TICKET = {k: j["ticket"] for k, j in cd.ENTRY_JOURNEY.items()}


@pytest.mark.parametrize("market", ("own", "builder"))
@pytest.mark.parametrize("net", NETS)
def test_the_journey_s_sizing_derives_the_background_s_ceilings_with_their_margin(net, market):
    """ONE PLACE (`candles.ENTRY_JOURNEY`, `sized`): the pages' share, the early reconfirmation's press and the
    reconfirmation's reservation, the line's remainder less LINE_MARGIN (15 %) of it — the background's ceiling while a
    signed asset page is open is what it leaves, the margin kept. Mainnet: the whole journey. Testnet: its first entry
    alone — its early reconfirmation past the line whatever the background (`sized` negative), said."""
    j, line = cd.ENTRY_JOURNEY[net, market], cd.ENTRIES_LINE
    assert j["pages"] == B.PAGES and line == LINE and cd.LINE_MARGIN >= 0.15
    assert j["completion"] <= cd.TICKET_ROOM and j["proposed"] <= 102 and j["correction"] == 0
    whole, alone = cd.sized(net, market), cd.sized(net, market, early=False)
    ceiling = cd.BACKGROUND_SHARE[net][1]
    if net == "mainnet":
        assert whole["background"] >= ceiling and whole["margin"] >= 0.15 * whole["rest"]
        assert j["pages"] + ceiling + j["early"] + j["entry"] + whole["margin"] <= line
    else:
        assert whole["background"] < 0                    # past the line whatever the background
        assert alone["background"] >= ceiling and alone["margin"] >= 0.15 * alone["rest"]
        assert j["pages"] + ceiling + j["entry"] + alone["margin"] <= line
    assert cd.BACKGROUND_SHARE["mainnet"][0] == cd.BACKGROUND_SHARE["mainnet"][1] == 192
    assert cd.BACKGROUND_SHARE["testnet"] == (200, 61)


@pytest.mark.parametrize("market", ("own", "builder"))
@pytest.mark.parametrize("net", NETS)
def test_the_addition_closes_under_the_line_entry_read_on_a_real_press_view_room_on_the_real_preparation(
        tmp_path, monkeypatch, sdk_types, net, market):
    """PAGES + BACKGROUND(network, a signed asset page open) + ENTRY(network) ≤ the entries' line: ENTRY what a real
    press reserves and tops up to, on Hyperliquid's own market and a builder's (Testnet's 575 the dearer); VIEW_ROOM at
    least the cold ticket on Hyperliquid's own market, read on the real preparation (62), and a builder's on Mainnet
    (82). Falls if a constant moves."""
    s = _signed_scene(tmp_path, monkeypatch, PATH[net], market, net=net)
    before = _spent(s)
    quote = _usable(_cold_ticket(s))
    ticket = _spent(s) - before
    got = _reserved(s, monkeypatch)
    out, _answers = _press(s, quote)
    assert out == {"done": True, "say": None} and s.hl.position, out
    assert (max(got), ticket) == (ENTRY[net, market], TICKET[net, market])
    assert B.PAGES + cd.BACKGROUND_SHARE[net][1] + max(got) <= LINE
    #: THE COLD TICKET ON THE REAL PREPARATION: Hyperliquid's own market within the signed sessions' room on both
    #: networks, a builder's too on Mainnet — Testnet's (122) drawn in two answers beside the visitors' 40
    if market == "own" or net == "mainnet":
        assert B.VIEW_ROOM >= ticket
    assert B.PAGES - B.VIEW_ROOM == 40


@pytest.mark.parametrize("room", (True, False))
def test_settings_agent_s_listing_leaves_a_builder_s_cold_ticket_its_room(tmp_path, monkeypatch, sdk_types, room):
    """Settings left open in a tab reads its agent's listing (`Trading.agent_listed`): as a warm read, within the 40 of
    the warm prices and the visitors — those spent, not read, the agent as recorded —, so that a ticket always fits."""
    from tests.test_orders_desk import B as ACCOUNT
    s = _signed_scene(tmp_path, monkeypatch, "exact", "builder", net="mainnet")
    _open(s)
    if not room:
        _visitors_full(s)
    asked, info, trading = [], s.hl.info, s.desk.trading
    s.hl.info = lambda body: (asked.append(body), [])[1] if body["type"] == "extraAgents" else info(body)
    before = _spent(s, "pages")
    got = trading.agent_listed(ACCOUNT)
    assert (got, len(asked)) == ((None, 1) if room else (trading._state(ACCOUNT).agent(), 0))
    if room:
        assert _spent(s, "pages") > before
        _visitors_full(s)
    assert _spent(s, "pages") <= B.PAGES - B.VIEW_ROOM
    _usable(_cold_ticket(s))
    _bounded(s)


# -- 2. the whole journey ----------------------------------------------------------------------------------------------

def _journey(s) -> dict:
    """The first entry's whole journey, the background and the visitors at their ceilings: its cold ticket drawn with
    its prices and its button at the first answer; its stop, its Target, then a correction, each apart; its press
    admitted at once and placed — the compartments checked before every read."""
    _open(s)                                                # its asset page asked by its signed session
    _background_full(s)
    _visitors_full(s)
    _bounded(s)
    assert _spent(s, cd.BACKGROUND) > cd.BACKGROUND_SHARE[s.net][1] - max(READERS.values())    # at its ceiling
    assert _spent(s, "pages") > B.PAGES - B.VIEW_ROOM - 20                                      # theirs too
    made = _watched(s)
    _usable(_cold_ticket(s))
    for change in ({"stop": "9.9"}, {"target": "12.5"}, {"stop": "9.8"}):
        quote = _usable(_prepare(s, change))
    before, raised = _spent(s), []
    budget = s.desk.trading.budget
    spend = budget.spend

    def watched(w, **k):
        try:
            return spend(w, **k)
        except B.Busy as exc:
            raised.append(str(exc))
            raise
    budget.spend = watched
    out, answers = _press(s, quote)
    assert out == {"done": True, "say": None}, out
    assert s.waited == [] and raised == [] and not any(a.get("wait") for a in answers), (s.waited, raised, answers)
    assert s.hl.position > 0
    #: WHAT IT DID NOT USE GIVEN BACK: no reservation left in the minute, what it spent less than what it reserved
    assert not [x for x in _spends(s) if len(x) > 3 and x[3] not in (cd.OVER,)]
    r0 = RL.R0_EXACT if s.net == "mainnet" else RL.R0_DISCOVERY
    assert 0 < _spent(s) - before < r0
    _bounded(s)
    return {"made": made, "end": s.tn.sc.t}


@pytest.mark.parametrize("net", NETS)
def test_the_first_entry_s_journey_with_the_background_and_the_visitors_at_their_ceilings(tmp_path, monkeypatch,
                                                                                         sdk_types, net):
    s = _signed_scene(tmp_path, monkeypatch, PATH[net], "own", net=net)
    _journey(s)


#: AN EARLY RECONFIRMATION (Codex adversarial review of 0781bfbb): what a press answered « New price - confirm again »
#: before placing anything keeps in the minute once its unused reservation is given back — measured on the real press
EARLY = {k: j["early"] for k, j in cd.ENTRY_JOURNEY.items()}


def _early_requote(s) -> tuple:
    """The ticket's price moved past its limit before its press: « New price - confirm again », nothing placed — the
    press's reads left in the minute, and the new quote the block now shows."""
    from decimal import Decimal as D
    from tests.test_orders_desk import _as_b
    from openinterests.app import web_decide as W
    quote = _usable(_cold_ticket(s))
    before = _spent(s)
    s.tn.book.tick(s.coin, D("10.6") if s.coin == "AVAX" else D("11.2"))
    assert _page(s).prepare(quote) == {"say": W.NEW_PRICE} and not s.hl.position
    again = _as_b(s, lambda: s.desk._per_account("requoted"))[s.coin]["id"]
    return _spent(s) - before, again


@pytest.mark.parametrize("market", ("own", "builder"))
@pytest.mark.parametrize("net", NETS)
def test_an_early_reconfirmation_s_reads_in_the_addition(tmp_path, monkeypatch, sdk_types, net, market):
    """Mainnet: PAGES + background + the early press's reads + R0 ≤ the line — its reconfirmation fits beside the
    compartments at their ceilings. Testnet: past the line whatever the background (150 + 150 + 509 = 809 on
    Hyperliquid's own market, 941 on a builder's): outside the addition, said."""
    s = _signed_scene(tmp_path, monkeypatch, PATH[net], market, net=net)
    early, _again = _early_requote(s)
    assert early == EARLY[net, market]
    if net == "mainnet":
        assert B.PAGES + cd.BACKGROUND_SHARE[net][1] + early + ENTRY[net, market] <= LINE
    else:
        assert B.PAGES + early + ENTRY[net, market] > LINE


@pytest.mark.parametrize("market", ("own", "builder"))
@pytest.mark.parametrize("net", NETS)
def test_an_early_reconfirmation_with_the_compartments_burst_filled(tmp_path, monkeypatch, sdk_types, net, market):
    """Codex adversarial review of 0781bfbb: the press answered « New price - confirm again » before placing anything,
    the background and the pages read to their ceilings in a burst just before, then the reconfirmation at once.
    Mainnet: admitted without waiting, placed. Testnet: outside the addition — told to wait (its press's claim kept, the
    others held back), then placed, never « Busy » (framing 67, « Reprise de conception »)."""
    s = _signed_scene(tmp_path, monkeypatch, PATH[net], market, net=net)
    _open(s)
    _early_requote_scene = _early_requote(s)
    _background_full(s)
    _visitors_full(s)
    pages = B.Budget(s.root, clock=_clock(s))
    with B.background():                                    # other signed pages: the pages' share whole
        try:
            while True:
                pages.spend(2)
        except B.Yielded:
            pass
    _bounded(s)
    out, answers = _press(s, _early_requote_scene[1])
    if net == "mainnet":
        assert out == {"done": True, "say": None} and s.waited == [] and not any(a.get("wait") for a in answers), out
        assert s.hl.position > 0
    else:
        assert out == {"done": True, "say": None} and s.hl.position > 0, out
        assert any(a.get("wait") for a in answers) and sum(a.get("wait") or 0 for a in answers) <= 60_000


def test_testnet_a_builder_s_cold_ticket_drawn_in_two_answers_at_most_then_its_entry_placed(tmp_path, monkeypatch,
                                                                                            sdk_types):
    """Testnet, a builder's market (its cold ticket 146, past the signed sessions' 110 beside the visitors' 40): its
    first answer drawn around a read refused — « could not be read », no quote — WITH ITS WAIT (before: nothing asked
    again, its button unusable until the next change); the page's view asked after it drawn with its prices and its
    button (the reads made kept); then its entry admitted at once and placed, the compartments full."""
    s = _signed_scene(tmp_path, monkeypatch, "testnet", "builder")
    _open(s)
    _background_full(s)
    _visitors_full(s)
    made = _watched(s)
    _view(s)
    first = _prepare(s, {"kind": "market", "stop": "10", "target": "12"})
    assert first["ok"] and first["wait"] > 0 and "quote" not in first["state"]["figures"] and made
    s.tn.sc.t += first["wait"]
    quote = _usable(dict(_view(s), ok=True))                # the second answer
    got, _answers = _press(s, quote)
    assert got == {"done": True, "say": None} and s.waited == [] and s.hl.position > 0


def test_testnet_an_account_on_two_builders_dexes_waits_for_its_room_then_is_placed(tmp_path, monkeypatch, sdk_types):
    """Codex adversarial review of 5f181104: on Testnet each builder's dex the account's fills or funding name adds its
    state and orders to the press and its two checks — 66 more, the entry 644 with two —; the compartments full, its
    top-up short: nothing begun, its reservation given back, the whole of it remembered, its page told to wait; its next
    press claims it as the others leave, then placed — never « Busy » (framing 67, « Reprise de conception »)."""
    s = _signed_scene(tmp_path, monkeypatch, "testnet", "builder")
    s.hl.funded.append(dict(s.hl.funded[0], delta=dict(s.hl.funded[0]["delta"], coin="t1:FOO")))
    _open(s)
    quote = _usable(_cold_ticket(s))
    _background_full(s)
    _visitors_full(s)
    got = _reserved(s, monkeypatch)
    out, answers = _press(s, quote)
    assert out == {"done": True, "say": None} and s.hl.position > 0, out
    assert any(a.get("wait") for a in answers) and max(got) >= 644 > LINE - B.PAGES - cd.BACKGROUND_SHARE["testnet"][1]


# -- 3. the background goes on by itself -------------------------------------------------------------------------------

@pytest.mark.parametrize("net", NETS)
def test_the_background_deferred_goes_on_by_itself_after_the_entry(tmp_path, monkeypatch, sdk_types, net):
    """Deferred, never lost: after the entry the pass reads again (on Testnet at its lower level while the page is
    open, at its own again PRESENT_S after the last signed request), a real warm job of `metaAndAssetCtxs` reads again,
    a request of the editor is served."""
    import threading
    s = _signed_scene(tmp_path, monkeypatch, PATH[net], "own", net=net)
    _journey(s)
    passing = cd.pacer_for(s.root, "markets-facts", clock=_clock(s), budget_per_min=600, share=cd.PASS_SHARE)
    editor = cd.pacer_for(s.root, "strategy-editor", clock=_clock(s))
    assert passing._try(21) is not None                     # at its ceiling: it waits, nothing lost
    s.tn.sc.t += 61                                         # the minute's reads left it
    assert editor._try(22) is None                          # the editor's request served
    rest, opened = cd.BACKGROUND_SHARE[net]

    def minute():
        """The pass's own loop for a minute — it waits what it is told (smoothed), then reads: its reads."""
        t1, n = s.tn.sc.t + 59, 0
        while s.tn.sc.t < t1:
            wait = passing._try(21)
            if wait is None:
                n += 1
            else:
                s.tn.sc.t += min(wait, t1 - s.tn.sc.t + 0.01)
        return n
    _open(s)                                                # its page still open: the lower level
    n = minute()
    assert n and opened - 42 < _spent(s, cd.BACKGROUND) <= opened
    #: THE PAGE CLOSED — no signed request for PRESENT_S —: the background back to its level at rest
    s.tn.sc.t += cd.PRESENT_S
    assert minute() and rest - 42 - cd.SMOOTH_SLACK < _spent(s, cd.BACKGROUND) <= rest
    #: THE PRICES KEPT WARM, A REAL WARM JOB: read again
    svc = s.desk.service
    svc.warm_lock = threading.Lock()
    read, reader = [], svc._reader

    def made(body):
        got = reader(body)
        read.append(body["type"])
        return got
    svc._reader = made
    svc.warm_job()()
    assert read == ["metaAndAssetCtxs"]


# -- 4. the visitors ----------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("net", NETS)
def test_two_hundred_visitors_read_forty_the_signed_ticket_and_the_entry_still_pass(tmp_path, monkeypatch, sdk_types,
                                                                                   net):
    """200 visitors' requests in the minute — their pages' reads (2) and the prices kept warm (20), `warming` as the web
    service reads them —: at most PAGES - VIEW_ROOM = 40 read, the presence never written; then a signed cold ticket
    drawn at its first answer and its entry admitted at once."""
    s = _signed_scene(tmp_path, monkeypatch, PATH[net], "own", net=net)
    pages, read = B.Budget(s.root, clock=_clock(s)), 0
    for i in range(200):
        with B.background(), B.warming():
            try:
                pages.spend(20 if i % 2 else 2)
                read += 20 if i % 2 else 2
            except B.Yielded:
                pass
        s.tn.sc.t += 0.25
    assert read == _spent(s, "pages") <= B.PAGES - B.VIEW_ROOM
    assert not (s.root / "reads" / cd.PRESENT).exists()
    _open(s)
    quote = _usable(_cold_ticket(s))
    out, answers = _press(s, quote)
    assert out == {"done": True, "say": None} and s.waited == [] and not any(a.get("wait") for a in answers)


# -- 5. the corrections ------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("net", NETS)
def test_ten_corrections_in_a_minute_read_the_account_once(tmp_path, monkeypatch, sdk_types, net):
    """Ten preparations of an account in a minute: its free margin, read by the server for the ticket drawn after a
    change when its page had not given it, kept GIVEN_MS as its page's reads are — at most 24 of its account's reads
    in the minute (24 each before)."""
    s = _signed_scene(tmp_path, monkeypatch, PATH[net], "own", net=net)
    _usable(_cold_ticket(s))
    made = _watched(s)
    for i in range(10):
        _usable(_prepare(s, {"stop": f"9.{9 - i}"}))
        s.tn.sc.t += 5
    account = [b for b in made if b["type"] in ACCOUNT_READS]
    assert sum(B.weight(b) for b in account) <= 24, account


def test_a_ticket_s_free_margin_read_by_the_server_is_kept_as_its_page_s_reads(tmp_path, monkeypatch, sdk_types):
    """The free margin the server read for the cold ticket (its page never gave it: `Trading.shown`'s `fill`), kept as
    its page's reads are (`Trading.given`, a display): the next change reads none of it."""
    s = _signed_scene(tmp_path, monkeypatch, "testnet", "own")
    _usable(_cold_ticket(s))
    from tests.test_orders_desk import B as ACCOUNT
    kept = s.desk.trading.given(ACCOUNT)
    assert {json.loads(k)["type"] for k in kept} >= set(ACCOUNT_READS)
    made = _watched(s)
    _usable(_prepare(s, {"stop": "9.9"}))
    assert not [b for b in made if b["type"] in ACCOUNT_READS]


def _rev(s) -> int:
    from pathlib import Path
    from openinterests.account import files as af
    from openinterests.orders import manual
    from tests.test_orders_desk import B as ACCOUNT
    with af.serving(ACCOUNT):
        return manual.revision(Path(s.desk.service._momentum), s.coin)


def _draft(s) -> dict:
    from pathlib import Path
    from openinterests.account import files as af
    from openinterests.orders import manual
    from tests.test_orders_desk import B as ACCOUNT
    with af.serving(ACCOUNT):
        return manual.draft(Path(s.desk.service._momentum), s.coin) or {}


@pytest.mark.parametrize("net", NETS)
def test_two_changes_while_the_pages_share_is_full_are_both_saved_their_revision_said_never_a_false_ok(
        tmp_path, monkeypatch, sdk_types, net):
    """Codex adversarial review of 72df03e2 against framing 67: a change saved and its ticket not read answered « ok »
    with no revision — the page's next change, on its former revision, refused « changed in another page », and that
    refusal, its drawing refused too, answered « ok » again: the Target never saved. Now each answer says the revision
    saved, drawn or not; a refused change stays refused, its drawing refused or not."""
    s = _signed_scene(tmp_path, monkeypatch, PATH[net], "own", net=net)
    _view(s)
    rev0 = _rev(s)
    cd.SharedPacer(s.root / "reads", "pages", clock=_clock(s)).take(B.PAGES, 1 << 62, shared=False)   # the share full
    stop = _prepare(s, {"stop": "10", "base": rev0, "page": True})
    assert stop["ok"] and stop["rev"] == _rev(s) > rev0, stop
    target = _prepare(s, {"target": "12", "base": stop["rev"], "page": True})
    assert target["ok"] and target["rev"] == _rev(s) > stop["rev"], target
    assert (_draft(s).get("stop"), _draft(s).get("target")) == ("10", "12")
    #: ITS DRAWING REFUSED OUTRIGHT (`Yielded` out of the ticket's view): saved, said with its revision, no panel
    def refused(_coin):
        raise B.Yielded(30)
    monkeypatch.setattr(s.desk, "_answer_view", refused)
    again = _prepare(s, {"target": "12.5", "base": target["rev"], "page": True})
    assert again["ok"] and "panel" not in again and again["wait"] and again["rev"] == _rev(s) > target["rev"], again
    assert _draft(s).get("target") == "12.5"
    stale = _prepare(s, {"target": "13", "base": rev0, "page": True})            # a former revision: refused
    assert stale["ok"] is False and "another page" in stale["say"] and stale["rev"] == _rev(s), stale
    assert _draft(s).get("target") == "12.5"


@pytest.mark.parametrize("net", NETS)
def test_a_press_on_the_quote_of_a_ticket_since_changed_and_never_drawn_is_never_placed(tmp_path, monkeypatch,
                                                                                        sdk_types, net):
    """Codex adversarial review of fbefbab2 (the page's side held since): a « Place order » on the quote the page showed,
    the preparation changed since and its ticket never drawn (its drawing refused), is never placed with figures the
    page did not show — nothing sent, no position."""
    s = _signed_scene(tmp_path, monkeypatch, PATH[net], "own", net=net)
    quote = _usable(_cold_ticket(s))

    def refused(_coin):
        raise B.Yielded(30)
    with monkeypatch.context() as m:
        m.setattr(s.desk, "_answer_view", refused)
        changed = _prepare(s, {"stop": "9.5"})
    assert changed["ok"] and "panel" not in changed and _draft(s).get("stop") == "9.5"
    out, _answers = _press(s, quote)
    assert not s.hl.position and not [x for x in s.hl.sent if (x.get("action") or {}).get("type") == "order"], out
    from openinterests.app import web_decide as W
    assert out == {"say": W.NEW_PRICE}, out                # its new figures shown for one press, nothing sent


@pytest.mark.parametrize("net", NETS)
def test_a_ticket_changed_past_its_page_s_minute_is_drawn_by_its_view_never_frozen(tmp_path, monkeypatch, sdk_types,
                                                                                   net):
    """Its page's reads older than GIVEN_MS (a ticket left a minute, then changed): the ticket drawn after the change
    would read its account's whole view at once — past the pages' share (187 on Testnet's path) —, not read
    (`Yielded`): answered saved, its revision and its wait (`Desk.prepare`); the page's view, asked then, draws it from
    its browser's reads, its button usable."""
    s = _signed_scene(tmp_path, monkeypatch, PATH[net], "own", net=net)
    _usable(_cold_ticket(s))
    s.tn.sc.t += RL.GIVEN_MS / 1000 + 1
    out = _prepare(s, {"stop": "9.8"})
    if net == "testnet":                                # Mainnet's path: drawn at once
        assert out["ok"] and "panel" not in out and out["wait"] and out["rev"] == _rev(s), out
        assert _draft(s).get("stop") == "9.8"
        out = _view(s)
    assert _usable(dict(out, ok=True)) and "9.8" in out["panel"]


@pytest.mark.usefixtures("r7")                 # the constant measured under R7, the dearer (below)
@pytest.mark.parametrize("market", ("own", "builder"))
@pytest.mark.parametrize("net", NETS)
def test_the_room_a_ticket_still_needs_to_complete_is_what_its_real_preparation_reads(tmp_path, monkeypatch, sdk_types,
                                                                                    net, market):
    """`candles.TICKET_ROOM`, what the proposed prices leave in the pages' share, is what the change completing a ticket
    reads on the real preparation after its first view (stop, then Target): its markets, the builders' dexes, its free
    margin — 20 on Hyperliquid's own market, 40 on a builder's (its mode and spot state given by its page's view
    since framing 74's top bar). SINCE LOT 4 OF FRAMING 74 the Target is optional: the stop completes the ticket."""
    s = _signed_scene(tmp_path, monkeypatch, PATH[net], market, net=net)
    _view(s)
    before = _spent(s, "pages")
    _usable(_prepare(s, {"stop": "10"}))
    assert _spent(s, "pages") - before == cd.ENTRY_JOURNEY[net, market]["completion"] <= cd.TICKET_ROOM


@pytest.mark.parametrize("market", ("own", "builder"))
@pytest.mark.parametrize("net", NETS)
def test_under_r8_a_ticket_completes_within_the_room_r7_measured(tmp_path, monkeypatch, sdk_types, net, market):
    """UNDER R8 (in force since 2026-11-29) a blank signed ticket shows the leverage Hyperliquid holds, read in its first
    view as a page's read (`Desk._held_leverage`): the stop that completes it reads no more than R7's completion — the
    constant kept, the dearer — and the cold ticket's whole cost is R7's (`TICKET`, the addition's test above)."""
    s = _signed_scene(tmp_path, monkeypatch, PATH[net], market, net=net)
    _view(s)
    before = _spent(s, "pages")
    _usable(_prepare(s, {"stop": "10"}))
    assert _spent(s, "pages") - before <= cd.ENTRY_JOURNEY[net, market]["completion"] <= cd.TICKET_ROOM


def _editor():
    import importlib.util
    from pathlib import Path
    spec = importlib.util.spec_from_file_location(
        "strategy_editor", Path(__file__).parents[1] / "scripts" / "machine" / "strategy_editor.py")
    editor = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(editor)
    return editor


@pytest.mark.parametrize("net", NETS)
def test_the_proposed_prices_preloaded_at_the_first_view_leave_the_ticket_its_room(tmp_path, monkeypatch, sdk_types,
                                                                                  net):
    """Codex adversarial review of 72df03e2: the proposed prices, preloaded at the page's first view (`filled` →
    `warm`), took the pages' room the ticket still needed — its Target's quote not read, its button unusable a minute.
    THE REAL PRELOAD launched after the first view, the visitors at their 40, in its own thread (its reads waiting for
    room, never refused); then the stop and the Target set apart: the ticket drawn with its button, its entry placed —
    the pages within their 150."""
    import threading
    from openinterests.ideas.strategies import manual_assist
    s = _signed_scene(tmp_path, monkeypatch, PATH[net], "own", net=net)
    _open(s)
    _visitors_full(s)
    _view(s)
    parked, release = threading.Event(), threading.Event()

    def sleep(_dt):
        parked.set()
        release.wait(30)
        raise RuntimeError("the test ended")
    pacer = _editor().assisted_pacer(s.root, clock=_clock(s), sleep=sleep)

    def post(body):
        if body["type"] == "metaAndAssetCtxs":
            return [{"universe": [{"name": s.coin, "szDecimals": 2}]}, [{"midPx": "10.5", "markPx": "10.5"}]]
        return []
    run = manual_assist.assisted(s.root, post=post, clock=_clock(s), pacer=pacer)
    preload = threading.Thread(target=lambda: run({"coin": s.coin, "unit": "1h", "reference": "price",
                                                   "direction": "long"}), daemon=True)
    preload.start()
    preload.join(2)
    __import__("time").sleep(0.3)                           # its parallel series as far as the room lets them
    try:
        _prepare(s, {"stop": "10"})
        quote = _usable(_prepare(s, {"target": "12"}))
        assert _spent(s, "pages") <= B.PAGES
        out, answers = _press(s, quote)
        assert out == {"done": True, "say": None} and s.waited == [] and not any(a.get("wait") for a in answers)
    finally:
        release.set()
        preload.join(5)


def test_a_ticket_s_proposed_prices_are_spent_in_the_pages_share(tmp_path, monkeypatch):
    """The proposed prices (`manual_assist.assisted`, served by the strategy editor's process): its market's read (20,
    each time its few seconds passed — Codex adversarial review of 5f181104: outside every share) and its three candle
    series — 26 + 34 + 22 on the 1h unit — written under « pages », in the pages' share; WHAT THAT SHARE CANNOT HOLD
    LENT BY THE BACKGROUND (`candles.PROPOSED`, Mainnet 2026-11-25: a cold opening's 102 past its 86, deferred again
    and again) within its ceiling; both full, they wait (deferred, never an error) — never under « strategy-editor ».
    Each request sent is spent."""
    import importlib.util
    from pathlib import Path
    from openinterests.ideas.strategies import manual_assist
    monkeypatch.setenv("OI_NETWORK", "testnet")
    spec = importlib.util.spec_from_file_location(
        "strategy_editor", Path(__file__).parents[1] / "scripts" / "machine" / "strategy_editor.py")
    editor = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(editor)
    now = [1_800_000_000.0]
    waits = []
    lock = __import__("threading").Lock()                   # its three series asked together, each its own thread

    def sleep(dt):
        with lock:
            waits.append(dt)
            now[0] += dt
    pacer = editor.assisted_pacer(tmp_path, clock=lambda: now[0], sleep=sleep)
    #: THE PAGES' SHARE, THE ROOM A TICKET STILL NEEDS LEFT (Codex adversarial review of 72df03e2)
    assert (pacer.who, pacer.share, pacer.budget) == ("pages", B.PAGES - cd.TICKET_ROOM, LINE)

    sent = []

    def post(body):
        sent.append(body["type"])
        if body["type"] == "metaAndAssetCtxs":
            return [{"universe": [{"name": "AVAX", "szDecimals": 2}, {"name": "BTC", "szDecimals": 5}]},
                    [{"midPx": "10", "markPx": "10"}, {"midPx": "90000", "markPx": "90000"}]]
        return []

    def ledger():
        return [json.loads(x) for p in sorted((tmp_path / "reads").glob("reads-*.jsonl"))
                for x in p.read_text().splitlines()]
    run = manual_assist.assisted(tmp_path, post=post, clock=lambda: now[0], pacer=pacer)
    #: A COLD PRELOAD'S 102 PAST ITS 86: WHAT THE PAGES' SHARE CANNOT HOLD LENT BY THE BACKGROUND, ANSWERED AT ONCE
    got = run({"coin": "AVAX", "unit": "1h"})
    assert "wait" not in got and {"entry", "stop", "target"} <= set(got) and not waits
    rows = ledger()
    assert sorted(x["w"] for x in rows if x["w"] != 20) == [22, 26, 34]
    assert {x["who"] for x in rows} == {"pages", cd.PROPOSED}
    assert 20 + 22 + 26 + 34 == cd.ENTRY_JOURNEY["testnet", "own"]["proposed"] == cd.PROPOSED_LEND   # the sizing
    assert sent.count("candleSnapshot") == 3                 # each series read once

    def within(who, ceiling):
        mine = [x for x in rows if x["who"] == who]
        return all(sum(y["w"] for y in mine if x["t"] - 60 < y["t"] <= x["t"]) <= ceiling for x in mine)
    #: NEVER PAST ITS SHARE IN ANY MINUTE (the prices and the button first), NOR PAST WHAT THE BACKGROUND LENDS
    assert within("pages", B.PAGES - cd.TICKET_ROOM) and within(cd.PROPOSED, cd.PROPOSED_LEND)
    #: BOTH FULL: DEFERRED, NOTHING SENT, THE SERIES READ KEPT, ITS REST READ WHEN ASKED AGAIN (Codex adversarial review
    #: of fbefbab2: waited for inside the request, up to the proxy's 120 s)
    run = manual_assist.assisted(tmp_path, post=post, clock=lambda: now[0], pacer=pacer)
    got, answers = run({"coin": "BTC", "unit": "1h"}), 1
    while "wait" in got:
        assert sum(waits) <= 2 * cd.PAGES_WITHIN_S and got["wait"] >= 1      # never held past its bound
        waits.clear()
        now[0] += got["wait"]
        got, answers = run({"coin": "BTC", "unit": "1h"}), answers + 1
    assert answers >= 2 and sent.count("candleSnapshot") == 6               # each series read once
    rows = ledger()
    assert within("pages", B.PAGES - cd.TICKET_ROOM) and within(cd.PROPOSED, cd.PROPOSED_LEND)
    #: REFRESHES ONLY, EACH ITS MARKET READ AGAIN ONCE ITS FEW SECONDS PASSED: each spent. ONE FINDING THE SHARE FULL
    #: (which series the first answer deferred is its threads' order: the 34 one leaves 94 for the second refresh) is
    #: DEFERRED, NOTHING SENT, then answered when asked again after its wait — as the page asks it (`asset_page`'s
    #: `assisted`, the proposed prices' and the refresh's one request; a deferred refresh once never asked again)
    markets, deferred = sent.count("metaAndAssetCtxs"), 0
    for _ in range(2):
        now[0] += manual_assist.MARKET_KEEP_S + 1
        before = sent.count("metaAndAssetCtxs")
        got = run({"coin": "AVAX", "unit": "1h", "refresh": True})
        while "wait" in got:
            assert sent.count("metaAndAssetCtxs") == before and got["wait"] >= 1      # deferred: nothing sent
            deferred += 1
            now[0] += got["wait"]
            got = run({"coin": "AVAX", "unit": "1h", "refresh": True})
        assert "refresh" in got
    assert sent.count("metaAndAssetCtxs") == markets + 2 == [x["w"] for x in ledger()].count(20) and deferred <= 1
    rows = ledger()
    assert within("pages", B.PAGES - cd.TICKET_ROOM) and within(cd.PROPOSED, cd.PROPOSED_LEND)


def test_the_proposed_prices_through_the_dashboard_s_proxy_deferred_before_its_deadline_then_read(tmp_path, monkeypatch):
    """Codex adversarial review of fbefbab2: the proposed prices' ceiling held by blocking their request — 120 s with
    the pages' share freshly taken, the dashboard's proxy (`_forward`, 120 s) answered 502 and the options never came.
    Through the real proxy and the real editor: deferred within its bound, the series it read kept, its rest read when
    the page asks again — the options at last."""
    import functools
    import importlib.util
    import threading
    import time as _time
    import http.client
    from http.server import ThreadingHTTPServer
    from pathlib import Path
    from openinterests.ideas.strategies import editor as ed, manual_assist
    monkeypatch.setenv("OI_NETWORK", "testnet")
    root, site = tmp_path / "root", tmp_path / "site"
    (root / "testnet").mkdir(parents=True)
    site.mkdir()
    (root / "testnet" / "state.json").write_text(json.dumps({"account": "0x" + "a1" * 20}))
    now, waits = [1_800_000_000.0], []

    def sleep(dt):
        waits.append(dt)
        now[0] += dt
    sent = []

    def post(body):
        sent.append(body["type"])
        if body["type"] == "metaAndAssetCtxs":
            return [{"universe": [{"name": "AVAX", "szDecimals": 2}]}, [{"midPx": "10", "markPx": "10"}]]
        return []
    pacer = _editor().assisted_pacer(root, clock=lambda: now[0], sleep=sleep)
    api = ed.handler(ed.Editor(root), assisted=manual_assist.assisted(root, post=post, clock=lambda: now[0],
                                                                      pacer=pacer))
    editor = ThreadingHTTPServer(("127.0.0.1", 0), api)
    spec = importlib.util.spec_from_file_location("dashboard_server",
                                                  Path(__file__).parents[1] / "scripts" / "machine" / "dashboard_server.py")
    dash = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(dash)
    dash.Handler.strategies_port, dash.Handler.api_port = editor.server_address[1], 9
    front = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(dash.Handler, directory=str(site)))
    for x in (editor, front):
        threading.Thread(target=x.serve_forever, daemon=True).start()

    def ask():
        c = http.client.HTTPConnection("127.0.0.1", front.server_address[1], timeout=30)
        t0 = _time.monotonic()
        c.request("POST", "/api/strategies/assisted", body=json.dumps({
            "coin": "AVAX", "unit": "1h", "reference": "price", "direction": "long"}),
            headers={"Content-Type": "application/json", "X-OI-Decide": "1"})
        r = c.getresponse()
        assert r.status == 200, (r.status, r.read())
        return json.loads(r.read()), _time.monotonic() - t0
    try:
        #: THE PAGES' SHARE FRESHLY TAKEN: a cold ticket (86) and the visitors' 40
        cd.SharedPacer(root / "reads", "pages", clock=lambda: now[0]).take(126, 1 << 62, shared=False)
        #: AND THE BACKGROUND'S CEILING, WHAT IT WOULD LEND THEM (`candles.PROPOSED`), FRESHLY TAKEN BY THE PASS
        cd.SharedPacer(root / "reads", "markets-facts", clock=lambda: now[0]).take(
            cd.background_share(root / "reads", now[0], "testnet"), 1 << 62, shared=False)
        answers = []
        got, took = ask()
        while "wait" in got:
            assert took < 30 and sum(waits) <= 2 * cd.PAGES_WITHIN_S, (took, waits)
            answers.append(got["wait"])
            waits.clear()
            now[0] += got["wait"]
            got, took = ask()
        assert answers and {"entry", "stop", "target"} <= set(got) and sent.count("candleSnapshot") == 3
    finally:
        front.shutdown()
        editor.shutdown()


@pytest.mark.parametrize("full", (False, True))
def test_the_follow_s_gap_evidence_is_read_within_the_background_s_ceiling_never_waited_for(tmp_path, monkeypatch, full):
    """Codex adversarial review of 5f181104: the follow's candles over a stream's gap were counted, never checked — four
    markets' gaps (84) passed the background's ceiling. Now admitted within it, never waited for (the stream's thread
    never held): the background at its ceiling, not read — the gap stays unproved, as a read failed."""
    from openinterests.ideas import follow_service as fs
    monkeypatch.setenv("OI_NETWORK", "testnet")
    now = [1_800_000_000.0]
    cd.touch_present(tmp_path / "reads", now[0])                            # a signed asset page open: 61
    if full:
        cd.pacer_for(tmp_path, "markets-facts", clock=lambda: now[0]).take(cd.BACKGROUND_SHARE["testnet"][1], 1 << 62)
    sent = []

    def post(body):
        sent.append(body)
        t0 = body["req"]["startTime"]
        return [{"s": "AVAX", "i": "1m", "t": t, "l": "9", "h": "11"} for t in range(t0, body["req"]["endTime"] + 1,
                                                                                       60_000)]
    svc = fs.FollowService(tmp_path, post=post, clock=lambda: now[0])
    t1 = int(now[0] * 1000) // 60_000 * 60_000
    got = svc._gap_evidence("AVAX", t1 - 5 * 60_000, t1)
    later = svc._gap_evidence("AVAX", t1 - 120 * 60_000, t1 - 60_000)     # two hours: 120 minutes, at their weight
    rows = json.loads((tmp_path / "reads" / "window.json").read_text()) if (tmp_path / "reads" / "window.json").exists() \
        else []
    if full:
        assert got is None and later is None and sent == [] and not [x for x in rows if x[2] == "follow"]
    else:
        assert got is not None and later is not None and len(sent) == 2
        assert [x[1] for x in rows if x[2] == "follow"] == [cd.weight(6), cd.weight(120)] == [21, 22]


# -- the background's ceiling and the presence ---------------------------------------------------------------------------

@pytest.mark.parametrize("who", sorted(READERS))
@pytest.mark.parametrize("net", NETS)
def test_each_background_reader_waits_at_the_one_ceiling(tmp_path, monkeypatch, net, who):
    """The pass, the capture, the editor, the follow, the engine: their reads together within the background's ceiling
    — each one alone stops there, whatever the others read; past it, it waits (deferred) and reads again once its
    spends leave the minute."""
    monkeypatch.setenv("OI_NETWORK", net)
    now = [1_800_000_000.0]
    others = [x for x in READERS if x != who][0]
    cd.pacer_for(tmp_path, others, clock=lambda: now[0]).take(100, 1 << 62)
    p, t0, n = cd.pacer_for(tmp_path, who, clock=lambda: now[0]), now[0], 0
    while now[0] < t0 + 59:                                 # its own loop: it waits what it is told, then reads
        wait = p._try(10)
        if wait is None:
            n += 1
        else:
            now[0] += min(wait, t0 + 59 - now[0] + 0.01)
    #: the ceiling reached within the minute, to the last read of 10 it holds, never past it
    assert cd.BACKGROUND_SHARE[net][0] - 10 < 100 + 10 * n <= cd.BACKGROUND_SHARE[net][0]
    now[0] = t0 + 61
    assert p._try(10) is None


@pytest.mark.parametrize("net", NETS)
def test_the_background_reads_smoothed_never_in_a_burst(tmp_path, monkeypatch, net):
    """Framing 67, « Décision consolidée » (2026-11-24): at 06:39 the Markets pass read 199 in 9 s, the oldest of them
    leaving the minute 35 s after the press. Now at most its ceiling/60 a second, one read of slack (SMOOTH_SLACK): in
    any ten seconds, a sixth of the ceiling and one read at most — its whole ceiling over the minute all the same."""
    monkeypatch.setenv("OI_NETWORK", net)
    now = [1_800_000_000.0]
    p, t0, at = cd.pacer_for(tmp_path, "markets-facts", clock=lambda: now[0], budget_per_min=600,
                             share=cd.PASS_SHARE), now[0], []
    while now[0] < t0 + 60:
        wait = p._try(21)
        if wait is None:
            at.append(now[0])
        else:
            now[0] += wait
    ceiling = cd.BACKGROUND_SHARE[net][0]
    assert all(21 * sum(1 for y in at if x <= y < x + 10) <= ceiling / 6 + cd.SMOOTH_SLACK + 21 for x in at)
    assert 21 * len(at) >= ceiling - 21 - cd.SMOOTH_SLACK            # its ceiling over the minute, near enough


def test_a_read_heavier_than_the_lower_level_waits_for_the_page_closed_never_past_the_ceiling(tmp_path, monkeypatch):
    """Codex adversarial review of 80b7ba3e: a lone read of a candle series of 5 000 (104) passed Testnet's 72 — the
    first entry's room taken. Never past the ceiling, not even alone: it waits while a signed asset page is open, and
    reads once it closed (PRESENT_S), at the level at rest."""
    monkeypatch.setenv("OI_NETWORK", "testnet")
    now = [1_800_000_000.0]
    cd.touch_present(tmp_path / "reads", now[0])
    p = cd.pacer_for(tmp_path, "strategies", clock=lambda: now[0])
    assert p._try(104) is not None and p._try(cd.BACKGROUND_SHARE["testnet"][1]) is None
    now[0] += cd.PRESENT_S
    assert p._try(104) is None


@pytest.mark.parametrize("net,rest,opened", (("testnet", 200, 61), ("mainnet", 192, 192)))
def test_the_ceiling_by_network_and_presence(tmp_path, monkeypatch, net, rest, opened):
    """Testnet's two levels by the presence of a signed asset page — open while touched within PRESENT_S, never
    written closed, there and unreadable open (the careful sense) —; Mainnet's one level, no file read; a network
    unread, the lowest."""
    folder, now = tmp_path / "reads", 1_800_000_000.0
    assert cd.background_share(folder, now, net) == rest                    # never written: closed
    cd.touch_present(folder, now)
    assert cd.background_share(folder, now + cd.PRESENT_S - 1, net) == opened
    assert cd.background_share(folder, now + cd.PRESENT_S + 1, net) == rest
    (folder / cd.PRESENT).write_text("not an instant")
    assert cd.background_share(folder, now, net) == opened                  # unreadable: open
    (folder / cd.PRESENT).write_bytes(b"\xff\xfe")
    assert cd.background_share(folder, now, net) == opened
    (folder / cd.PRESENT).write_text("nan")
    assert cd.background_share(folder, now, net) == opened
    monkeypatch.delenv("OI_NETWORK", raising=False)
    assert cd.background_share(folder, now) == 61


def test_the_presence_is_written_at_most_every_ten_seconds(tmp_path):
    folder, now = tmp_path / "reads", 1_800_000_000.0
    cd.touch_present(folder, now)
    cd.touch_present(folder, now + cd.PRESENT_EVERY_S - 1)
    assert float((folder / cd.PRESENT).read_text()) == now
    cd.touch_present(folder, now + cd.PRESENT_EVERY_S)
    assert float((folder / cd.PRESENT).read_text()) == now + cd.PRESENT_EVERY_S


# -- 7. the bounds said ------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("net", NETS)
def test_a_second_entry_in_the_minute_is_told_to_wait_nothing_read_then_placed(tmp_path, monkeypatch, sdk_types, net):
    """Outside the addition, said: the minute as a first entry left it — its reads (≈ 327 on Testnet, 273 on Mainnet),
    the pages and the background at their ceilings —: a second press told to wait, nothing read while it waits (what it
    claimed kept, the others held back), then placed — never « Busy » (framing 67, « Reprise de conception »)."""
    s = _signed_scene(tmp_path, monkeypatch, PATH[net], "own", net=net)
    _open(s)
    quote = _usable(_cold_ticket(s))
    _background_full(s)
    _visitors_full(s)
    cd.SharedPacer(s.root / "reads", "orders", clock=_clock(s)).take(327 if net == "testnet" else 273, 1 << 62)
    made, info, waiting = [], s.hl.info, []
    s.hl.info = lambda body: (made.append((len(waiting), body)), info(body))[1]
    page = _page(s)
    asked = page.prepare
    page.prepare = lambda q: (lambda x: (waiting.append(1) if x.get("wait") else None, x)[1])(asked(q))
    out = page.until(quote)
    assert out == {"done": True, "say": None} and s.hl.position > 0, out
    assert waiting and not [b for n, b in made if n < len(waiting)]          # nothing read while it waited


@pytest.mark.parametrize("after,admitted,waits", ((0, False, False), (10, True, True), (30, True, False)))
def test_testnet_a_press_seconds_after_the_page_opened_the_background_at_rest_before(tmp_path, monkeypatch, sdk_types,
                                                                                    after, admitted, waits):
    """Testnet, the background at rest having read its 200 evenly over the minute, the page opened at T0 (its pages'
    150 spent then): what the background read leaves the minute as it goes, nothing new read meanwhile (its lower
    level). An entry pressed at T0 + 0 s is told to wait (509 do not fit within its 12 s: « Busy » before framing 67's
    « Reprise de conception »), then placed; at T0 + 10 s it is admitted after a few seconds' wait, at T0 + 30 s at
    once."""
    s = _signed_scene(tmp_path, monkeypatch, "testnet", "own")
    quote = _usable(_cold_ticket(s))
    s.tn.sc.t += 61                                         # the ticket's reads gone: the minute as the scene sets it
    t0 = s.tn.sc.t
    (s.root / "reads" / "window.json").unlink()
    facts = cd.SharedPacer(s.root / "reads", "markets-facts", clock=_clock(s))
    for k in range(10):
        facts.take(20, 1 << 62, at=t0 - 57 + 6 * k)
    _open(s)
    cd.SharedPacer(s.root / "reads", "pages", clock=_clock(s)).take(B.PAGES, 1 << 62, shared=False)
    s.tn.sc.t += after
    passing = cd.pacer_for(s.root, "markets-facts", clock=_clock(s), budget_per_min=600, share=cd.PASS_SHARE)
    assert passing._try(21) is not None                     # the lower level: the background reads nothing new
    out, _answers = _press(s, quote)
    if admitted:
        assert out == {"done": True, "say": None} and s.hl.position > 0, out
        assert bool(s.waited) is waits and sum(s.waited) <= B.PRESS_WAIT_S, s.waited
    else:
        assert out == {"done": True, "say": None} and s.hl.position > 0, out
        assert any(a.get("wait") for a in _answers) and sum(a.get("wait") or 0 for a in _answers) <= 60_000


@pytest.mark.parametrize("net", NETS)
def test_the_first_entry_of_2026_11_24_06_39_is_placed_never_busy(tmp_path, monkeypatch, sdk_types, net):
    """Vincent's real journey on Testnet (4d68d41f, 06:39 UTC): the first entry refused at its press in 3 ms, « Busy —
    try again in 35 s » — the minute before it, the Markets pass 199 (at rest: the page just signed in) and the pages
    106, 305 + R0_DISCOVERY 509 = 814 past the line. Replayed: its press told to wait (what it claimed kept, the
    background and the pages held back), then placed — never « Busy » (framing 67, « Reprise de conception »)."""
    s = _signed_scene(tmp_path, monkeypatch, PATH[net], "own", net=net)
    quote = _usable(_cold_ticket(s))
    s.tn.sc.t += 61                                         # the ticket's own reads gone: the minute as the ledger said
    t0 = s.tn.sc.t
    (s.root / "reads" / "window.json").unlink()
    #: THE LEDGER OF reads-2026-11-24.jsonl, 06:38:43–06:39:27, AS READ (the press at 06:39:27): the pass's burst of
    #: 06:39:02–11 (seven of 21, two of 26: 199), the pages' reads (2 at 06:38:58, then 20, 20, 20, 20, 2, 22)
    facts = cd.SharedPacer(s.root / "reads", "markets-facts", clock=_clock(s))
    for at, w in ((-25, 21), (-23, 21), (-22, 21), (-21, 21), (-20, 21), (-19, 21), (-18, 21), (-17, 26), (-16, 26)):
        facts.take(w, 1 << 62, at=t0 + at)
    pages = cd.SharedPacer(s.root / "reads", "pages", clock=_clock(s))
    for at, w in ((-29, 2), (-11, 20), (-10, 20), (-9, 20), (-1, 20), (-1, 2), (0, 22)):
        pages.take(w, 1 << 62, shared=False, at=t0 + at)
    _open(s)                                                # its page just signed in
    assert _spent(s, cd.BACKGROUND) == 199 and _spent(s, "pages") == 106
    made, info = [], s.hl.info

    def read(body):                                         # the line never passed, the pages within their share
        assert _spent(s) <= LINE and _spent(s, "pages") <= B.PAGES, (_spent(s), _spent(s, "pages"))
        made.append(body)
        return info(body)
    s.hl.info = read
    out, answers = _press(s, quote)
    assert out == {"done": True, "say": None} and s.hl.position > 0, (out, answers)
    assert not any(str(a.get("say") or "").startswith("Busy") for a in answers)
    waited = [a["wait"] for a in answers if a.get("wait")]
    assert sum(waited) <= 60_000 and (net == "mainnet" or waited), waited          # said as a wait on Testnet
    assert made


#: THE PRESS → « ORDER PLACED » TIME OF 06:39, REPLAYED UNDER THE SCENE'S CLOCK (framing 67, « Décision consolidée »:
#: « le rejeu de 06:39 mesure le temps de l'appui au résultat »): its bound with the background smoothed, and without
BOUND_0639 = {("testnet", True): (0, 5), ("testnet", False): (30, 45), ("mainnet", True): (0, 5), ("mainnet", False): (0, 5)}


@pytest.mark.parametrize("smooth", (True, False))
@pytest.mark.parametrize("net", NETS)
def test_06_39_replayed_the_press_to_order_placed_time_with_the_background_smoothed(tmp_path, monkeypatch, sdk_types,
                                                                                   net, smooth):
    """The same minute as `test_the_first_entry_of_2026_11_24_06_39_is_placed_never_busy`, the Markets pass's nine reads
    (199) MADE BY ITS OWN LOOP from 06:39:02 (25 s before the press) — each one when its pacer lets it, the clock moved by
    what it is told to wait —, the pages' as the ledger wrote them, then « Place order » and its page's loop to its end.
    Smoothed (at most its ceiling/60 a second, SMOOTH_SLACK of slack): by the press the pass has read about half of it,
    the entry placed at once on Testnet too — 0 to 5 s. Without (SMOOTH_SLACK unbounded: the burst of the day): its
    199 read in a burst, the first entry waits for its oldest to leave the minute — 35 s on Testnet, as Vincent saw it
    (said « Busy » then, a wait now); 0 on Mainnet (R0_EXACT: 199 + 106 + 330 under the line)."""
    if not smooth:
        monkeypatch.setattr(cd, "SMOOTH_SLACK", 1 << 40)
    s = _signed_scene(tmp_path, monkeypatch, PATH[net], "own", net=net)
    quote = _usable(_cold_ticket(s))
    s.tn.sc.t += 61
    t0 = s.tn.sc.t
    (s.root / "reads" / "window.json").unlink()
    facts = cd.pacer_for(s.root, "markets-facts", clock=_clock(s), budget_per_min=600, share=cd.PASS_SHARE)
    s.tn.sc.t, read = t0 - 25, []
    for w in (21, 21, 21, 21, 21, 21, 21, 26, 26):
        while s.tn.sc.t < t0:
            wait = facts._try(w)
            if wait is None:
                read.append((round(s.tn.sc.t - t0, 1), w))
                break
            s.tn.sc.t = min(s.tn.sc.t + wait, t0)
    s.tn.sc.t = t0
    pages = cd.SharedPacer(s.root / "reads", "pages", clock=_clock(s))
    for at, w in ((-29, 2), (-11, 20), (-10, 20), (-9, 20), (-1, 20), (-1, 2), (0, 22)):
        pages.take(w, 1 << 62, shared=False, at=t0 + at)
    _open(s)
    assert (sum(w for _t, w in read) < 150) is smooth, read           # smoothed: never the whole burst before the press
    out, answers = _press(s, quote)
    took = s.tn.sc.t - t0
    assert out == {"done": True, "say": None} and s.hl.position > 0, (out, answers)
    assert not any(str(a.get("say") or "").startswith("Busy") for a in answers)
    low, high = BOUND_0639[(net, smooth)]
    print(f"06:39 {net} smoothed={smooth}: press -> placed {took:.1f} s, the pass before it {read}")
    assert low <= took <= high, (took, read, answers)


@pytest.mark.parametrize("net", ("mainnet", "testnet"))
def test_a_page_opened_reads_the_review_s_day_within_the_background_s_ceiling_never_the_entries_room(
        tmp_path, monkeypatch, sdk_types, net):
    """Pre-order review, 2026-12-23: the profile's day candles read from the signed page's opening. The background's
    minute full and the review's own room taken, the read waits; made, the compartments hold and an entry finds its own
    whole."""
    from openinterests.preorder import worker as wk
    s = _signed_scene(tmp_path, monkeypatch, PATH[net], "own", net=net)
    _open(s)
    _visitors_full(s)
    _usable(_cold_ticket(s))
    _background_full(s)
    waits = []

    def sleep(dt):
        _open(s)                                        # the page stays open
        _bounded(s)
        waits.append(dt)
        s.tn.sc.t += max(dt, 0.05)
    w = wk.Worker(s.root, clock=_clock(s), sleep=sleep)
    if net == "mainnet":                                # the review's own room taken by a page opened just before
        w.opened("ETH")
        assert w.run_once() == 0 and waits == [] and 0 < w.days.pacer.total <= 32
    before = w.weeks.pacer.total + w.days.pacer.total
    w.opened(s.coin)
    assert w.run_once() == 0 and waits
    assert (w.weeks.pacer.total + w.days.pacer.total - before) in range(1, 33) and w.reads.pacer.total == 0
    _bounded(s)
    s.waited.clear()
    out, _answers = _press(s, _usable(_prepare(s, {"target": "12.5"})))
    assert out == {"done": True, "say": None} and s.waited == [] and s.hl.position > 0
    _bounded(s)


@pytest.mark.parametrize("net,market", (("mainnet", "own"), ("mainnet", "builder")))
def test_the_review_s_day_is_read_at_once_the_background_full_and_the_ticket_and_the_entry_keep_their_room(
        tmp_path, monkeypatch, sdk_types, net, market):
    """Winston's review of the shared data, 2026-12-23: behind the background, the day's candles waited 95 s at the
    median on Mainnet's recorded reads. A trader waits for them: read in a room of their own, nobody else's taken."""
    from openinterests.preorder import worker as wk
    s = _signed_scene(tmp_path, monkeypatch, PATH[net], market, net=net)
    _open(s)
    _background_full(s)
    _visitors_full(s)
    #: ITS TICKET FIRST, as the page reads it (Mainnet, 2026-12-23, 16:52 UTC: ZEC's day read 50 s after its opening, the
    #: cold ticket in the pages' share before it)
    quote, waits = _usable(_cold_ticket(s)), []
    before = _spent(s, "pages")
    w = wk.Worker(s.root, clock=_clock(s), sleep=lambda dt: (waits.append(dt), setattr(s.tn.sc, "t", s.tn.sc.t + dt)))
    w.opened(s.coin)
    assert w.run_once() == 0 and waits == []
    assert 0 < _spent(s, "review") <= 32 and _spent(s, "pages") == before and _spent(s, wk.WHO) == 0
    _bounded(s)
    out, _answers = _press(s, quote)
    assert out == {"done": True, "say": None} and s.waited == [] and s.hl.position > 0
    _bounded(s)


@pytest.mark.parametrize("market", ("own", "builder"))
def test_a_second_page_opened_in_the_minute_never_takes_a_cold_ticket_s_room_nor_what_the_background_lends(
        tmp_path, monkeypatch, sdk_types, market):
    """The adversarial review of f15e051b (B1, B2): two pages' days, then a cold ticket. The first one has the review's
    room, the second waits for the background's or for the minute; nothing written as « proposed »; the ticket drawn at once, its
    button usable; the second day read once there is room, by itself."""
    from openinterests.preorder import worker as wk
    s = _signed_scene(tmp_path, monkeypatch, "exact", market, net="mainnet")
    _open(s)
    _background_full(s)
    _visitors_full(s)
    drawn, first = [], s.tn.sc.t

    def sleep(dt):
        if not drawn:
            assert _spent(s, cd.PROPOSED) == 0
            drawn.append(_usable(_cold_ticket(s)))
        _bounded(s)
        s.tn.sc.t += max(dt, 0.05)
    w = wk.Worker(s.root, clock=_clock(s), sleep=sleep)
    w.opened("ETH")
    assert w.run_once() == 0 and s.tn.sc.t == first and w.days.pacer.total > 0
    w.opened(s.coin)
    assert w.run_once() == 0 and drawn
    assert w._dayed[s.coin] == w._dayed["ETH"] and s.tn.sc.t - first <= 61
    _bounded(s)


def test_the_review_s_room_is_mainnet_s_margin_the_whole_addition_under_the_line_none_on_testnet(tmp_path, monkeypatch):
    """The day's candles of the longest session pair (48 h of 5 m) fit; with every compartment at its most, the
    dearest journey's early press and its entry still hold under the line."""
    monkeypatch.setenv("OI_NETWORK", "mainnet")
    room = cd.beside_room()
    assert cd.weight(48 * 12 + 1) <= room - cd.BACKGROUND_SHARE["mainnet"][1] and cd.REVIEW_MOST + cd.CAPTURE_TURN <= room
    for market in ("own", "builder"):
        j = cd.ENTRY_JOURNEY["mainnet", market]
        assert j["pages"] + room + j["early"] + j["entry"] <= LINE
    monkeypatch.setenv("OI_NETWORK", "testnet")
    assert cd.beside_room() == 0 and cd.review_pacer(tmp_path)._try(20) is not None


def test_the_margin_the_review_s_day_takes_is_given_back_by_the_background_within_seconds(tmp_path, monkeypatch,
                                                                                         sdk_types):
    """The adversarial review of e9d38674 (M1): the 15 % margin spent for a minute. The background, reading all it may,
    leaves it back as its own reads leave the minute: long before a ticket is typed and pressed."""
    from openinterests.preorder import worker as wk
    s = _signed_scene(tmp_path, monkeypatch, PATH["mainnet"], "own", net="mainnet")
    _open(s)
    _background_full(s)
    w = wk.Worker(s.root, clock=_clock(s), sleep=lambda dt: None)
    w.opened(s.coin)
    assert w.run_once() == 0
    ceiling, t0 = cd.BACKGROUND_SHARE["mainnet"][1], s.tn.sc.t
    both = lambda: _spent(s, cd.BACKGROUND) + _spent(s, "review")                             # noqa: E731
    assert both() > ceiling
    keen = cd.pacer_for(s.root, "markets-facts", clock=_clock(s), budget_per_min=600, share=cd.PASS_SHARE)
    back = None
    while s.tn.sc.t < t0 + 59:
        s.tn.sc.t += 1
        keen._try(21)                                   # the pass asks at every second
        if back is None and both() <= ceiling:
            back = s.tn.sc.t - t0
        assert back is None or both() <= ceiling
    assert back is not None and back <= 20, back


@pytest.mark.parametrize("who,w", ((cd.PROPOSED, 102), ("capture", 20)))
def test_the_review_s_day_never_delays_a_ticket_s_proposed_prices_nor_the_capture(tmp_path, monkeypatch, who, w):
    monkeypatch.setenv("OI_NETWORK", "mainnet")
    clock = lambda: 1_798_045_000.0                                                          # noqa: E731
    day = cd.review_pacer(tmp_path, clock=clock)
    assert day._try(30) is None
    room = cd.BACKGROUND_SHARE["mainnet"][1] - w
    reader = cd.SharedPacer(tmp_path / "reads", who, budget_per_min=cd.ENTRIES_LINE, clock=clock)
    spends = [[clock() - 50, room, "markets-facts"], [clock(), 30, cd.REVIEW]]
    assert reader._over_background(spends, w, clock()) == reader._over_background(spends[:1], w, clock())


#: MAINNET'S MINUTES BEHIND VINCENT'S OWN TRY, 2026-12-23, 19:57 to 20:00 UTC: what was spent when the second coin and the
#: third were opened, the days before them apart
TRIED = ({"capture": 140, "preorder": 4, cd.PROPOSED: 20, "pages": 126},
         {"markets-facts": 63, "preorder": 28, "series": 20, cd.PROPOSED: 40, "pages": 84})


def _minute(root, now, spent) -> None:
    (root / "reads").mkdir(exist_ok=True)
    (root / "reads" / "window.json").write_text(json.dumps([[now - 30, w, who] for who, w in spent.items()]))


@pytest.mark.parametrize("spent", TRIED)
def test_the_second_coin_and_the_third_opened_in_the_minute_have_their_day_at_once(tmp_path, monkeypatch, spent):
    """BTC, xyz:SPCX, xyz:GOLD opened within 80 s: the profile read at once, 28 s later, 42 s later."""
    monkeypatch.setenv("OI_NETWORK", "mainnet")
    now = 1_798_055_906.0
    _minute(tmp_path, now, {**spent, cd.REVIEW: 21})
    assert cd.review_pacer(tmp_path, clock=lambda: now)._try(21) is None


@pytest.mark.parametrize("first", ("days", "others"))
def test_however_many_days_are_read_the_background_and_they_leave_the_pages_and_an_entry_whole(tmp_path, monkeypatch,
                                                                                               first):
    """Days as long as they come, the background's readers, a ticket's prices and the capture, all asking at once, in
    either order: together never past what the line leaves beside the pages, an early press and an entry."""
    monkeypatch.setenv("OI_NETWORK", "mainnet")
    t = [1_798_055_906.0]
    kw = {"clock": lambda: t[0]}
    days = [(cd.review_pacer(tmp_path, **kw), 30)]
    others = [(cd.pacer_for(tmp_path, "capture", **kw), 20), (cd.SharedPacer(tmp_path / "reads", cd.PROPOSED, budget_per_min=LINE, **kw), 20),
              (cd.pacer_for(tmp_path, "markets-facts", **kw), 21), (cd.pacer_for(tmp_path, "preorder", **kw), 30)]
    j = cd.ENTRY_JOURNEY["mainnet", "builder"]
    left, seen = LINE - B.PAGES - j["early"] - j["entry"], 0
    for _ in range(180):
        for pacer, w in (days + others if first == "days" else others + days):
            pacer._try(w)
        spent = [s for s in json.loads((tmp_path / "reads" / "window.json").read_text()) if s[0] > t[0] - 60]
        both = sum(s[1] for s in spent if s[2] != "pages")
        seen = max(seen, both)
        assert both <= left, (both, left)
        t[0] += 1
    assert seen > cd.BACKGROUND_SHARE["mainnet"][1]


@pytest.mark.parametrize("lead", (0, 5, 15, 30))
@pytest.mark.parametrize("who,reads", (("capture", 7), (cd.PROPOSED, 5)))
def test_reviews_asked_all_along_never_delay_a_capture_nor_a_ticket_s_prices_more_than_a_full_background(
        tmp_path, monkeypatch, who, reads, lead):
    """The adversarial review of 2bb4f0b2 (C1, C2): 84 asked again every second took what the background gave back, a
    capture's seven reads ending 15 s later, near the 60 s it is killed at. As long as without any review, a read's
    turn (6 s) more at most: the reviews asked from `lead` seconds before it starts, the background full until then."""
    monkeypatch.setenv("OI_NETWORK", "mainnet")
    j = cd.ENTRY_JOURNEY["mainnet", "builder"]

    def lasts(root, reviews: bool) -> float:
        root.mkdir()
        start = 1_798_055_906.0
        t = [start - 130]
        kw = {"clock": lambda: t[0]}
        ordinary, review = cd.pacer_for(root, "markets-facts", **kw), cd.review_pacer(root, **kw)
        reader = cd.SharedPacer(root / "reads", who, budget_per_min=LINE, **kw)
        left = reads
        while left:
            if reviews and t[0] >= start - lead:
                review._try(21)                         # before it at every turn, the worst order
            if t[0] >= start:
                left -= reader._try(20) is None
            ordinary._try(21)
            both = sum(x[1] for x in json.loads((root / "reads" / "window.json").read_text()) if x[0] > t[0] - 60)
            assert both <= LINE - B.PAGES - j["early"] - j["entry"]
            t[0] += 0.5
            assert t[0] < start + 120
        return t[0] - start
    alone, beside = lasts(tmp_path / "alone", False), lasts(tmp_path / "beside", True)
    print(f"{who}, reviews from {lead} s before: {alone:.1f} s alone, {beside:.1f} s beside them")
    assert beside <= alone + 6.0


@pytest.mark.parametrize("who,reads", (("capture", 7), (cd.PROPOSED, 5)))
def test_reviews_read_in_a_burst_never_make_a_capture_last_longer_than_in_a_full_minute(tmp_path, monkeypatch, who,
                                                                                         reads):
    """The adversarial review of c77bb171 (C1 bis): a coin never read opened just before a capture, 84 at once beside a
    background of 100, and the capture ended at 58 s, killed at 60. Whatever the background holds, its reads spread over
    the minute: as in a minute it fills without any review, two seconds more at most."""
    monkeypatch.setenv("OI_NETWORK", "mainnet")

    def lasts(root, ordinary: int, reviews: bool) -> float:
        (root / "reads").mkdir(parents=True)
        t = [1_798_055_906.0]
        kw = {"clock": lambda: t[0]}
        (root / "reads" / "window.json").write_text(json.dumps(
            [[t[0] - 60 + (i + 1) * 60 / ordinary, 1, "markets-facts"] for i in range(ordinary)]))
        for w in (21, 21, 29, 21) if reviews else ():
            cd.review_pacer(root, **kw)._try(w)
        reader = cd.SharedPacer(root / "reads", who, budget_per_min=LINE, **kw)
        left, t0 = reads, t[0]
        while left and t[0] < t0 + 120:
            left -= reader._try(20) is None
            t[0] += 0.5
        return t[0] - t0
    full = lasts(tmp_path / "full", 192, False)
    got = {n: lasts(tmp_path / str(n), n, True) for n in range(0, 193, 12)}
    print(who, "full, no review:", full, "beside a burst:", got)
    assert max(got.values()) <= full + 2, (full, got)
