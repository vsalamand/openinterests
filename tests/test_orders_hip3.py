"""HIP-3, SIGNED (switch plan, lot H3; Vincent 2026-11-18: « HIP-3 reste inclus dans la bêta, avec les entrées, les
protections et la gestion des trades prévues ») — a builder's market (`dex:COIN`) prepared, relayed and managed exactly as
Hyperliquid's own: its id `110000 + 10000 × its dex's rank among the builders' + its index` (official SDK 0.24.0,
`Info.__init__`), its dex's own `meta`, the account's state and orders read ON ITS DEX, isolated, its leverage capped by
its dex. Over Hyperliquid's double (`tests/test_orders_relay.Hyperliquid`), here a builder's: the account's market is
`scpe:SHAU`, the second of the dex `scpe`, third of `perpDexs` — every order sent must name 120001, every read of the
account must name its dex."""
from __future__ import annotations

import secrets
from decimal import Decimal as D

import pytest

from openinterests.orders import relay as RL
from openinterests.orders import state as ST
from tests.test_orders_limit import LimitDesk
from tests.test_orders_relay import A, Hyperliquid, call, enable, fetch, sign, t  # noqa: F401 — the fixture
from tests.test_orders_sequences import Desk, kinds

COIN, DEX, ASSET = "scpe:SHAU", "scpe", 120_001
#: TESTNET'S OWN SHAPE (`perpDexs`, read 2026-11-19): Hyperliquid's dex first, unnamed; then the builders', in their order
DEXES = [None, {"name": "test", "fullName": "test dex"}, {"name": DEX, "fullName": "scope"}]
MAIN = {"universe": [{"name": "BTC", "szDecimals": 5}, {"name": "AVAX", "szDecimals": 2, "maxLeverage": 10}]}


def _ids(a: dict) -> list:
    """Every market id an action names."""
    if a["type"] == "updateLeverage":
        return [a["asset"]]
    if a["type"] == "order":
        return [w["a"] for w in a["orders"]]
    if a["type"] == "batchModify":
        return [m["order"]["a"] for m in a["modifies"]]
    if a["type"] in ("cancel", "cancelByCloid"):
        return [c.get("a", c.get("asset")) for c in a["cancels"]]
    return []


class Builder(Hyperliquid):
    #: ITS FILLS NAME ITS MARKET, as Hyperliquid's do (`Hyperliquid._fill`)
    fill_coin = COIN
    """THE DOUBLE'S MARKET A BUILDER'S (`scpe:SHAU`, isolated only, 3× at most — as Testnet's): the account's position and
    orders on it are read only by a read naming its dex; without one, Hyperliquid's own dex — `main` its withdrawable,
    `elsewhere` a position there. An order on any other id is refused and kept (`wrong`)."""

    def __init__(self):
        super().__init__()
        self.leverage, self.reads, self.wrong, self.collateral = {"type": "isolated", "value": 3}, [], [], 0
        self.main, self.elsewhere, self.mode, self.latest, self.funded = "0.0", None, "default", [], []

    def info(self, body):
        self.reads.append(body)
        t, dex = body["type"], body.get("dex", "")
        if t == "userFillsByTime":                              # the fills since, every dex's
            return [x for x in [*self.latest, *getattr(self, "fills", ())] if x["time"] >= body["startTime"]]
        if t == "userFunding":
            return [x for x in self.funded if x["time"] >= body["startTime"]]
        if t == "perpDexs":                                     # Testnet's 287 (2026-11-20): more than the pause reads
            return DEXES + [{"name": f"t{i}"} for i in range(300)] * bool(getattr(self, "testnet_dexes", False))
        if t == "meta":
            return dict(MAIN) if not dex else {"collateralToken": self.collateral, "universe": [
                {"name": "scpe:SHCU", "szDecimals": 5, "maxLeverage": 5, "onlyIsolated": True},
                {"name": COIN, "szDecimals": 2, "maxLeverage": 3, "onlyIsolated": True, "marginMode": "strictIsolated"}]}
        if t == "clearinghouseState" and dex != DEX:
            return {"withdrawable": self.main, "marginSummary": {"accountValue": "0.0"}, "assetPositions": [
                {"type": "oneWay", "position": dict(self.elsewhere)}]
                if self.elsewhere and RL.dex_of(self.elsewhere["coin"]) == dex else []}
        if t == "frontendOpenOrders" and dex != DEX:
            return []
        got = super().info(body)
        if t == "clearinghouseState":
            for r in got["assetPositions"]:
                r["position"]["coin"] = COIN
        elif t == "frontendOpenOrders":
            got = [dict(o, coin=COIN) for o in got]
        elif t == "orderStatus" and got.get("status") == "order":
            got["order"]["order"]["coin"] = COIN
        return got

    def exchange(self, payload):
        if any(i != ASSET for i in _ids(payload["action"])):
            self.wrong.append(payload)
            return {"status": "err", "response": "Asset not found"}
        return super().exchange(payload)


@pytest.fixture
def s(t):  # noqa: F811
    t.hl = t.hl_ = Builder()
    t.desk = Desk()
    enable(t)
    t.hl_.sent.clear()
    return t


def go(t, gesture, **body):
    """One turn of the page's loop (`oiWallet.run`) on the builder's market."""
    body = {"coin": COIN, "gesture": gesture, "quote": "q1", **body}
    pending = getattr(t, "pending_", {})
    x = pending.pop(body["gid"], None)
    if x is None:
        status, x, _ = call(t, RL.PREPARE_PATH, body)
        if status != 200 or x.get("done") or "wait" in x:
            return status, x
    status, got, _h = fetch(t, x["id"])
    if status != 200:
        return 200, {}
    status, r, _ = call(t, RL.RELAY_PATH, {"id": x["id"], "signature": sign(t, x["id"])})
    if status == 200 and r.get("id"):
        t.pending_ = dict(pending, **{body["gid"]: r})
    return status, r


def play(t, gesture, **body):
    body.setdefault("gid", secrets.token_hex(16))
    for _ in range(24):
        status, r = go(t, gesture, **body)
        if status != 200 or r.get("done"):
            return status, r
        t.clock_.t += max(r.get("wait", 0), 1) / 1000
    raise AssertionError("no end")


def _on_its_dex(s) -> None:
    """Every read of the account's state or orders named its dex, or Hyperliquid's own — every dex's state for the pause
    (`unprotected`)."""
    mine = [b for b in s.hl_.reads if b["type"] in ("clearinghouseState", "frontendOpenOrders")]
    assert mine and all(b.get("dex", "") in ("", DEX) or b["type"] == "clearinghouseState" for b in mine)
    assert {b.get("dex") for b in mine} >= {DEX}


def test_its_id_is_its_dex_s_offset_and_its_index_its_facts_read_on_its_dex(s):
    f = s._facts(A, COIN)
    assert (f["asset"], f["szd"], f["top"], f["leverage"], f["listed"]) == (ASSET, 2, 3, (3, False), {})
    assert {"type": "meta", "dex": DEX} in s.hl_.reads and {"type": "perpDexs"} in s.hl_.reads
    assert {"type": "clearinghouseState", "user": A, "dex": DEX} in s.hl_.reads
    assert {"type": "frontendOpenOrders", "user": A, "dex": DEX} in s.hl_.reads
    #: HYPERLIQUID'S OWN MARKETS UNTOUCHED: AVAX the main dex's second, read without a dex
    assert s._facts(A, "AVAX")["asset"] == 1 and s.universe(COIN)[1]["name"] == COIN


@pytest.mark.parametrize("case", ("a dex not listed", "the first not Hyperliquid's", "a market of another dex",
                                  "a dex listed twice", "a name of two dexes", "a dex unnamed"))
def test_a_market_is_never_numbered_on_another_dex_s_count(s, case):
    """CROSS-DEX CONFUSION, REFUSED: an id is only ever made from the dex the market's name gives, its rank read in
    `perpDexs` with Hyperliquid's own first, every market of its `meta` its own — else nothing is prepared."""
    coin = {"a market of another dex": COIN, "a dex not listed": "zzz:SHAU", "a name of two dexes": "a:b:SHAU",
            "a dex unnamed": ":SHAU"}.get(case, COIN)
    info = s.hl_.info

    def changed(body):
        got = info(body)
        if case == "the first not Hyperliquid's" and body["type"] == "perpDexs":
            return DEXES[1:]
        if case == "a dex listed twice" and body["type"] == "perpDexs":
            return [None, {"name": DEX}] + DEXES[1:]                # listed twice, the first not its rank
        if case == "a market of another dex" and body == {"type": "meta", "dex": DEX}:
            return dict(got, universe=[{"name": "xyz:TSLA", "szDecimals": 3}] + got["universe"])
        if case == "a dex not listed" and body.get("dex") == "zzz":
            return {"universe": [{"name": "zzz:SHAU", "szDecimals": 2}]}
        return got
    s.hl_.info = changed
    status, out = play(s, "enter", coin=coin)
    assert (status, s.hl_.sent, s.hl_.wrong) == (400, [], []) and ST.State(s.root, A, "testnet").sequence() is None, out


def test_the_first_signed_action_is_its_leverage_as_held_on_its_id(t):  # noqa: F811
    t.hl = t.hl_ = Builder()
    enable(t)
    status, out, _ = call(t, RL.PREPARE_PATH, {"coin": COIN})
    assert status == 200 and out["shown"] == ["updateLeverage", ASSET, 3, False]
    assert fetch(t, out["id"])[1]["action"] == {"type": "updateLeverage", "asset": ASSET, "isCross": False, "leverage": 3}


def test_place_order_then_every_gesture_of_a_position_and_close_on_its_id_isolated(s):
    assert play(s, "enter") == (200, {"done": True, "say": None})
    assert kinds(s) == ["order/positionTpsl", "order/na"]          # its leverage already 3×, isolated: nothing to send
    assert s.hl_.position == D("1.5") and s.hl_.leverage["type"] == "isolated"
    assert play(s, "move_stop", price="10.2") == (200, {"done": True, "say": "Stop updated"})
    assert play(s, "move_target", price="12.5") == (200, {"done": True, "say": "Target updated"})
    s.hl_.position = D("4")
    assert play(s, "reduce", part="0.25", shown="4") == (200, {"done": True, "say": "Reduced"})
    assert play(s, "close") == (200, {"done": True, "say": "Closed"})
    assert kinds(s) == ["order/positionTpsl", "order/na", "batchModify", "batchModify", "order/na", "order/na"]
    assert s.hl_.wrong == [] and all(set(_ids(p["action"])) == {ASSET} for p in s.hl_.sent)
    assert s.hl_.position == 0 and s.hl_.resting == {}
    _on_its_dex(s)


def test_its_leverage_is_set_isolated_and_capped_by_its_dex(s):
    s.hl_.leverage = {"type": "isolated", "value": 2}
    assert play(s, "enter") == (200, {"done": True, "say": None})
    assert s.hl_.sent[0]["action"] == {"type": "updateLeverage", "asset": ASSET, "isCross": False, "leverage": 3}
    #: ITS DEX'S CAP (3×) IS THE ONE THE TICKET'S FIGURES MEET (`facts.top`, `margin.leverage`)
    assert s._facts(A, COIN)["top"] == 3


@pytest.mark.usefixtures("r7")                 # R7's pause, pinned (tests/conftest.py)
def test_a_limit_on_the_book_modified_then_cancelled_and_set_stop_on_its_id(s):
    s.desk = LimitDesk()
    assert play(s, "enter") == (200, {"done": True, "say": None})
    assert kinds(s) == ["order/positionTpsl", "order/normalTpsl"]
    assert play(s, "modify", key="entry", price="10.25")[1]["say"] == "Order updated"
    assert play(s, "cancel") == (200, {"done": True, "say": "Cancelled"})
    assert s.hl_.resting == {} and s.hl_.position == 0
    #: A POSITION WITHOUT A STOP ON ITS DEX, OPENED SINCE (its fill): new entries paused on every market; « Set stop »
    s.hl_.position, s.hl_.entry = D("1"), D("10.5")
    s.hl_.latest = [{"coin": COIN, "time": _now_ms(s), "side": "B", "sz": "1", "px": "10.5"}]
    s.desk = Desk()
    assert s.unprotected(A) == [COIN]
    assert play(s, "enter", coin="AVAX")[1]["say"] == RL.PAUSED
    assert play(s, "stop", price="10") == (200, {"done": True, "say": "Stop set"})
    assert s.hl_.wrong == [] and all(set(_ids(p["action"])) == {ASSET} for p in s.hl_.sent)


def test_the_pause_reads_the_account_on_every_dex_its_orders_only_where_it_holds_a_position(s):
    """The architecture review of 2026-11-20, G-f: the account's state on every dex `perpDexs` lists (2 each), its orders
    only on a dex where it holds a position — exact where its fills and funding guessed, and cheaper."""
    s.hl_.reads.clear()
    assert s.unprotected(A) == []
    assert sorted((b["type"], b.get("dex", "")) for b in s.hl_.reads if b.get("user")) == [
        ("clearinghouseState", ""), ("clearinghouseState", DEX), ("clearinghouseState", "test")]
    assert play(s, "enter") == (200, {"done": True, "say": None})
    s.hl_.reads.clear()
    s.hl_.resting.clear()                                           # its stop gone, elsewhere
    assert s.unprotected(A) == [COIN]
    assert sorted((b["type"], b.get("dex", "")) for b in s.hl_.reads if b.get("user")) == [
        ("clearinghouseState", ""), ("clearinghouseState", DEX), ("clearinghouseState", "test"),
        ("frontendOpenOrders", DEX)]


@pytest.mark.usefixtures("r7")                 # R7's pause, pinned (tests/conftest.py)
def test_a_position_on_a_builder_s_dex_never_traded_here_pauses_new_entries(s):
    """No fill nor funding of it read, no record of it here: its dex's state read all the same — entries paused."""
    s.hl_.elsewhere = {"coin": "test:ABC", "szi": "1", "entryPx": "1"}
    assert s.unprotected(A) == ["test:ABC"]
    assert play(s, "enter", coin="AVAX") == (409, {"say": RL.PAUSED}) and s.hl_.sent == []


def test_with_more_dexes_than_it_reads_the_pause_finds_them_by_fills_and_funding(s):
    """More builder dexes than DEXES_READ (Testnet: 287): no read names every dex — Hyperliquid's own and each builder's
    dex this account traded here are read, and each its latest fills or funding name."""
    s.hl_.testnet_dexes = True
    assert s.unprotected(A) == []
    assert not any(b.get("dex") for b in s.hl_.reads if b["type"] == "clearinghouseState")
    assert play(s, "enter") == (200, {"done": True, "say": None})
    s.hl_.reads.clear()
    s.hl_.resting.clear()                                           # its stop gone, elsewhere
    assert s.unprotected(A) == [COIN]
    assert {(b["type"], b.get("dex")) for b in s.hl_.reads} == {
        ("clearinghouseState", None), ("frontendOpenOrders", None), ("clearinghouseState", DEX),
        ("frontendOpenOrders", DEX), ("userFillsByTime", None), ("userFunding", None)}
    #: A POSITION ON HYPERLIQUID'S OWN WITHOUT A STOP: named beside it
    s.hl_.elsewhere = {"coin": "AVAX", "szi": "1", "entryPx": "10"}
    assert s.unprotected(A) == ["AVAX", COIN]


@pytest.mark.parametrize("unified", (False, True))
def test_its_free_margin_is_its_dex_s_or_the_unified_balance(s, unified):
    """Standard: each dex its own balance (Hyperliquid's docs, « separate DEX balances ») — the dex's `withdrawable`,
    never the main one's. Unified: the USDC of the spot balance, every dex's."""
    s.hl_.withdrawable, s.hl_.main = "40.0", "900.0"
    if unified:
        s.hl_.mode, s.hl_.spot = "unifiedAccount", "70.0"
    assert s.free(A, COIN) == D("70.0" if unified else "40.0")
    assert s.free(A) == D("70.0" if unified else "900.0")


@pytest.mark.parametrize("mode", ("portfolioMargin", "dexAbstraction", None, "", "unknownMode"))
def test_a_mode_not_served_is_refused_on_a_builder_s_dex_too(s, mode):
    """The account's mode decides on every dex (`margin.free_margin`, #1429 rebased on H3): a mode not served is refused
    on a builder's as on Hyperliquid's own — never its dex's `withdrawable` read as a standard account's, never 0."""
    s.hl_.withdrawable, s.hl_.main, s.hl_.mode, s.hl_.spot = "40.0", "900.0", mode, "70.0"
    for coin in (COIN, ""):
        with pytest.raises(ValueError):
            s.free(A, coin)


def test_a_standard_account_reads_its_builder_s_dex_own_balance(s):
    s.hl_.withdrawable, s.hl_.main, s.hl_.mode, s.hl_.spot = "40.0", "900.0", "disabled", "70.0"
    assert (s.free(A, COIN), s.free(A)) == (D("40.0"), D("900.0"))


def test_a_dex_whose_collateral_is_not_usdc_is_not_entered_its_exits_stay(s):
    """A dex may take any quote token as collateral (HIP-3); the ticket's risk and margin are in dollars: no entry, its free
    margin never computed in another token — Close and the gestures of a position stay."""
    s.hl_.collateral = 3168                                         # Testnet's `goy` (2026-11-19)
    status, out = play(s, "enter")
    assert (status, s.hl_.sent) == (409, []) and out["say"] == RL.NOT_USDC
    with pytest.raises(ValueError):
        s.free(A, COIN)
    s.hl_.position, s.hl_.entry = D("1"), D("10.5")
    assert play(s, "close") == (200, {"done": True, "say": "Closed"})


def test_a_view_of_a_builder_s_position_keeps_the_read_back_of_its_dex(s):
    """THE VIEW ASKED RIGHT AFTER A GESTURE (`reading`): the account's state and orders the relay read back ON ITS DEX."""
    assert play(s, "enter") == (200, {"done": True, "say": None})
    kept = s._kept[A][1]                                            # its orders not read back: its position decides
    assert sorted(kept) == [RL.json.dumps({"type": "clearinghouseState", "user": A, "dex": DEX}, sort_keys=True)]


def test_one_name_one_dex():
    """`dex:COIN` names one builder's dex; Hyperliquid's own has no prefix; any other name is refused before any read."""
    assert (RL.dex_of("AVAX"), RL.dex_of(COIN)) == ("", DEX)
    for bad in ("a:b:SHAU", ":SHAU", "SHAU:", ":", "", None, 7):
        with pytest.raises(ValueError):
            RL.dex_of(bad)


def _now_ms(s) -> int:
    return int(s.clock_.t * 1000)


@pytest.mark.usefixtures("r7")                 # R7's pause, pinned (tests/conftest.py)
@pytest.mark.parametrize("seen", ("its opening fill", "its hourly funding"))
def test_a_builder_s_position_opened_elsewhere_pauses_new_entries_on_every_market(s, seen):
    """Codex adversarial review of c10fa18a: no read names every dex, and nothing of it here — a position opened in
    Hyperliquid's app is found by the account's latest fills (its opening) or its funding of the last hours (paid every
    hour while it lives), and pauses new entries on every market, at the press as before the entry leaves (more dexes
    than the pause reads, Testnet's)."""
    s.hl_.testnet_dexes = True
    s.hl_.position, s.hl_.entry = D("1"), D("10.5")                # on scpe, without a stop, nothing of it here
    at = _now_ms(s) - (60_000 if seen == "its opening fill" else 3_000_000)
    if seen == "its opening fill":
        s.hl_.latest = [{"coin": COIN, "time": at, "side": "B", "sz": "1", "px": "10.5"}]
    else:
        s.hl_.funded = [{"time": at, "delta": {"type": "funding", "coin": COIN, "usdc": "-0.01", "szi": "1"}}]
    assert s.unprotected(A) == [COIN]
    assert play(s, "enter", coin="AVAX") == (409, {"say": RL.PAUSED}) and s.hl_.sent == []


@pytest.mark.usefixtures("r7")                 # R7's pause, pinned (tests/conftest.py)
def test_a_builder_s_position_opened_while_an_entry_goes_is_seen_before_it_leaves(s):
    entry_still = s.desk.entry_still

    def opened_elsewhere(coin, quote):
        #: ANOTHER BUILDER'S POSITION WITHOUT A STOP, OPENED IN HYPERLIQUID'S APP WHILE THE DESK REPLAYS ITS CHECKS
        s.hl_.elsewhere = {"coin": "test:ABC", "szi": "1", "entryPx": "1"}
        s.hl_.latest = [{"coin": "test:ABC", "time": _now_ms(s), "side": "B", "sz": "1", "px": "1"}]
        return entry_still(coin, quote)
    s.desk.entry_still = opened_elsewhere
    assert play(s, "enter")[1]["say"] == RL.PAUSED
    #: ITS STOP AND TARGET IN ONE CANCEL (framing 66, revision 3)
    assert kinds(s) == ["order/positionTpsl", "cancel"] and s.hl_.position == 0 and s.hl_.wrong == []
    assert len(s.hl_.sent[1]["action"]["cancels"]) == 2


@pytest.mark.parametrize("cut", ("fills", "funding"))
def test_a_discovery_cut_short_is_never_not_paused(s, cut):
    """Hyperliquid's latest fills are 2000 at most, its funding 500 a page: a read full to its cap that does not reach
    back over the hours read may miss a dex — unread, never « not paused »: entries refused, nothing sent (Testnet's
    dexes, found by them)."""
    s.hl_.testnet_dexes = True
    t = _now_ms(s)
    if cut == "fills":
        s.hl_.latest = [{"coin": "AVAX", "time": t - i, "side": "B", "sz": "1", "px": "10"} for i in range(2000)]
    else:
        s.hl_.funded = [{"time": t - 1000 - i, "delta": {"type": "funding", "coin": "AVAX", "usdc": "0", "szi": "1"}}
                        for i in range(500)]
    with pytest.raises(RL.Unseen):
        s.unprotected(A)
    assert play(s, "enter", coin="AVAX")[0] == 502 and s.hl_.sent == []


def test_the_dexes_read_stay_within_what_a_view_s_browser_may_give(s):
    """Codex adversarial re-pass on 9608f53a: the pause reads two bodies a dex, a view's browser gives at most MAX_SHOWN —
    DEXES_READ builder dexes at most, read whole; one more, the account's dexes are not all read (`Unseen`): its new
    entries refused, never a view refused (Testnet's dexes, found by fills)."""
    s.hl_.testnet_dexes = True
    t, names = _now_ms(s), [f"d{i}" for i in range(RL.DEXES_READ)]
    s.hl_.latest = [{"coin": f"{d}:X", "time": t, "side": "B", "sz": "1", "px": "1"} for d in names]
    bodies = s.pause_reads(A) + RL._books(A, names)
    assert len(bodies) + 8 <= RL.MAX_SHOWN                         # with an asset's own reads
    with s.shown(A, [[b, s.hl_.info(b)] for b in bodies]) as got:
        assert s.unprotected(A) == [] and got["wanted"] == []
    s.hl_.latest.append({"coin": "d99:X", "time": t, "side": "B", "sz": "1", "px": "1"})
    with pytest.raises(RL.Unseen):
        s.unprotected(A)
    assert play(s, "enter", coin="AVAX")[0] == 502 and s.hl_.sent == []
