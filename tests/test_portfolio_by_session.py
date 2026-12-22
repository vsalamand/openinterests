"""PORTFOLIO AND ITS TRADE JOURNAL, RENDERED NOW FOR THE SESSION'S ACCOUNT (Testnet switch, lot P2; beta Mainnet mandate,
amendment 3.3 point 5): the minute's renderer (`portfolio_page.pages`) over the account's own reads and files — its
signed trades reconciled at the visit (lot L8) —, the trader's records for the history owner's account alone, never
another's; an unread book never « No position »."""
from __future__ import annotations

import json
import types
from decimal import Decimal as D

import pytest

from openinterests.orders import journal, state
from openinterests.account import files as af
from openinterests.app import pages, portfolio_page as pf, trades

pytestmark = pytest.mark.real_account
A, B = "0x" + "a1" * 20, "0x" + "b7" * 20
NOW = 1_795_000_000_000
OPEN_MS, CLOSE_MS = NOW - 3_600_000, NOW - 1_800_000
#: AN AVAX ROUND TRIP, +$5 closed, $0.02 of fees: its net +$4.98, its R +0.50 over a $10 risk
FILLS = [{"coin": "AVAX", "px": "10", "sz": "1", "side": "B", "time": OPEN_MS, "startPosition": "0", "dir": "Open Long",
          "closedPnl": "0", "fee": "0.01", "tid": 1, "oid": 11, "cloid": "0xc1"},
         {"coin": "AVAX", "px": "15", "sz": "1", "side": "A", "time": CLOSE_MS, "startPosition": "1",
          "dir": "Close Long", "closedPnl": "5", "fee": "0.01", "tid": 2, "oid": 12}]
#: THE TRADER'S RECORD OF THE SAME CLOSE: its strategy's name, its risk — the history owner's alone
NETS = {"i-7": {"coin": "AVAX", "exit_ms": str(CLOSE_MS), "number": "7", "origin": "a-only-strategy", "risk_usd": "10"}}


class Exchange:
    """Hyperliquid's `info`, for one account: its portfolio, fills, funding, spot, positions and orders."""

    def __init__(self, *, position=D(0), orders=(), down=(), mode="disabled", spot=None, withdrawable="90"):
        self.position, self.orders, self.down, self.asked = position, list(orders), set(down), []
        self.mode, self.spot, self.withdrawable = mode, spot or {"balances": []}, withdrawable

    def info(self, body):
        t = body["type"]
        self.asked.append(body)
        if t in self.down:
            raise OSError("down")
        if t == "portfolio":
            return [[p, {"accountValueHistory": [[NOW - 60_000, "100"], [NOW, "105"]],
                         "pnlHistory": [[NOW - 60_000, "0"], [NOW, "5"]], "vlm": "0"}]
                    for p in ("day", "week", "month", "allTime")]
        if t in ("userFills", "userFillsByTime"):
            return list(FILLS) if t == "userFills" else []
        if t == "userFunding":
            return []
        if t == "userAbstraction":
            return self.mode
        if t == "spotClearinghouseState":
            return self.spot
        if t == "clearinghouseState":
            return {"withdrawable": self.withdrawable, "marginSummary": {"accountValue": "105"}, "assetPositions": [
                {"position": {"coin": "AVAX", "szi": str(self.position), "entryPx": "10", "positionValue": "10",
                              "unrealizedPnl": "0", "marginUsed": "1", "returnOnEquity": "0", "liquidationPx": None,
                              "leverage": {"type": "isolated", "value": 5}}}] if self.position else []}
        if t == "frontendOpenOrders":
            return list(self.orders) if not body.get("dex") else []
        raise AssertionError(f"not asked of Hyperliquid here: {t}")


class Trading:
    """What the page asks of the account's signed trading (`orders.relay.Trading`): its network, its reads, whether
    its trading is enabled and its entries paused."""

    def __init__(self, exchange, *, enabled=False, paused=""):
        self.net, self._info, self._enabled, self._paused = "testnet", exchange.info, enabled, paused
        self.insights = []

    def enabled(self, account):
        return self._enabled

    def paused(self, account):
        if isinstance(self._paused, Exception):
            raise self._paused
        return self._paused

    def insights_soon(self, account, root=None):
        """The history insights' pass a view starts in the background (`test_history_insights`): recorded, not run."""
        self.insights.append((account, root))


@pytest.fixture
def root(tmp_path):
    r = tmp_path / "momentum"
    (r / "testnet").mkdir(parents=True)
    (r / "testnet" / "state.json").write_text(json.dumps({"account": A}))     # the trader's: A's history
    (r / trades.NETS_FILE).write_text(json.dumps(NETS))
    return r


def _page(root, which, who, trading):
    with af.serving(who):
        return pages.account_page(root, which, address=who, now_ms=NOW, trading=trading)


def test_b_s_journal_is_its_own_trades_never_the_trader_s_records(root):
    status, text = _page(root, "journal", B, Trading(Exchange()))
    assert status == 200 and "AVAX" in text and "+$4.98" in text
    #: the same close as the trader's record — the record A's alone: neither its strategy nor its R
    assert "a-only-strategy" not in text and "+0.50R" not in text
    assert not (af.account_root(root, A)).exists()                 # nothing read nor written in A's folder


def test_the_history_owner_s_journal_carries_the_trader_s_records(root):
    """After the switch, Vincent's account takes this path (lot B): its trades made by the trader keep their strategy's
    name and their R — nothing lost."""
    status, text = _page(root, "journal", A.upper().replace("0X", "0x"), Trading(Exchange()))
    assert status == 200 and "a-only-strategy" in text and "+0.50R" in text


def test_b_s_signed_trade_reconciled_at_the_visit_gets_its_r(root):
    """Lot L8: its entry journaled by the relay, its fills read at the visit — reconciled, its R its recorded risk's."""
    st = state.State(root, B, "testnet")
    seq = {"kind": "entry", "coin": "AVAX", "cloids": {"entry": "0xc1"}}
    assert st.put(seq, was=None)
    assert st.put(None, was=seq, opened=("AVAX", {"stop": "8", "target": "15", "at": OPEN_MS - 1000, "long": True,
                                                    "risk": "10"}))
    st.set_opened("AVAX", None)                                     # closed since
    status, text = _page(root, "journal", B, Trading(Exchange()))
    assert journal.trades(root, B, "testnet")["AVAX@%d" % (OPEN_MS - 1000)]["status"] == journal.RECONCILED
    assert status == 200 and "+$4.98" in text and "+0.50R" in text


def test_b_s_position_and_its_limit_are_the_app_s_never_not_managed(root):
    """Its entry placed through our relay: the position the app's, its rest « Partly filled » among its orders."""
    st = state.State(root, B, "testnet")
    seq = {"kind": "entry", "coin": "AVAX", "cloids": {"entry": "0xc9"}}
    assert st.put(seq, was=None)
    assert st.put(None, was=seq, opened=("AVAX", {"stop": "8", "target": "15", "at": NOW - 1000, "long": True,
                                                    "gtc": True, "cloids": {"entry": "0xc9"}, "qty": "2",
                                                    "limit": "10", "leverage": 5, "risk": "4"}))
    rest = {"coin": "AVAX", "oid": 5, "cloid": "0xc9", "side": "B", "limitPx": "10", "sz": "1", "reduceOnly": False,
            "isTrigger": False, "orderType": "Limit", "triggerPx": "0.0"}
    status, text = _page(root, "portfolio", B, Trading(Exchange(position=D(1), orders=[rest])))
    assert status == 200 and "AVAX" in text and "Not managed" not in text
    assert "Open orders<em>1</em>" in text and "Partly filled" in text
    assert pf.history_owner(root) == A.lower() and "a-only-strategy" not in text


def test_an_unread_book_is_never_no_position(root):
    status, text = _page(root, "portfolio", B, Trading(Exchange(down={"clearinghouseState"})))
    assert status == 200 and "No open positions" not in text


@pytest.mark.parametrize("enabled,paused,pill", [(False, "", False), (True, "", False),
                                                   (True, "New orders paused", True), (True, OSError("down"), True)])
@pytest.mark.usefixtures("r7")                 # R7's pause, pinned (tests/conftest.py)
def test_new_orders_paused_is_the_account_s_own_never_the_trader_s(root, enabled, paused, pill):
    """The trader's state (open or not) is not this account's: its own pause, read now; unread, paused."""
    (root / "testnet" / "state.json").write_text(json.dumps({"account": A, "open": True, "at_ms": NOW}))
    status, text = _page(root, "portfolio", B, Trading(Exchange(), enabled=enabled, paused=paused))
    assert status == 200 and ("New orders paused" in text) is pill


def test_without_signed_trading_new_orders_are_never_said_open(root, monkeypatch):
    monkeypatch.setattr(trades, "_post", Exchange().info)
    status, text = _page(root, "portfolio", B, None)
    assert status == 200 and "New orders paused" in text


@pytest.mark.parametrize("which", ("risk", "settings", "", "trade"))
def test_another_page_is_not_found(root, which):
    assert _page(root, which, B, Trading(Exchange()))[0] == 404


def test_a_session_s_portfolio_is_the_minute_s_renderer_with_nothing_of_the_trader_s_files(root, monkeypatch):
    """One renderer (`trades.pages`), the trader's files never read for another account: no root given it."""
    seen = []
    real = trades.pages
    monkeypatch.setattr(trades, "pages", lambda *a, **k: seen.append(k) or real(*a, **k))
    for which in ("portfolio", "journal"):
        assert _page(root, which, B, Trading(Exchange()))[0] == 200
    assert len(seen) == 2 and all(k["root"] is None and k["address"] == B for k in seen)


@pytest.mark.parametrize("ident,owner_gets", [("7", 200), ("7-avax", 200), ("7-eth", 404), ("8", 404), ("x", 404),
                                              ("", 404)])
def test_a_trade_page_is_the_history_owner_s_closed_trade_on_its_asset_and_nobody_else_s(root, ident, owner_gets):
    """The trader's numbering, A's: its closed trade's History on its asset's page; B, whatever the number, not found —
    the answer A's unknown number gets."""
    status, text = pages.account_page(root, "trade", trade=ident, address=A, now_ms=NOW)
    assert status == owner_gets and (owner_gets != 200 or "/asset/avax/?trade=7" in text)
    assert pages.account_page(root, "trade", trade=ident, address=B, now_ms=NOW) == (404, pages.NOT_FOUND)


def test_the_asset_s_history_names_the_trader_s_record_for_the_history_owner_alone(root):
    from openinterests.account import history as AH
    from openinterests.app import asset_page
    for who in (A, B):
        with af.serving(who):
            AH.account_fills(root, "testnet", who, now_ms=NOW, read=Exchange().info)
    with af.serving(A):
        assert asset_page.closed_of(root, "AVAX", "testnet")[1][0][3] == "a-only-strategy"
    with af.serving(B):
        trips, numbers = asset_page.closed_of(root, "AVAX", "testnet")
        assert trips and numbers == []


@pytest.mark.parametrize("recorded", (True, False))
def test_orders_unread_are_never_no_open_order(root, recorded):
    """Codex adversarial reviews of f647c6a1 and 7ae23e3c: the positions read, the orders' read failed — with a live
    limit recorded or without, the orders load, uncounted, never « No open order » (« No position » is read: flat)."""
    if recorded:
        st = state.State(root, B, "testnet")
        seq = {"kind": "entry", "coin": "AVAX", "cloids": {"entry": "0xc9"}}
        assert st.put(seq, was=None)
        assert st.put(None, was=seq, opened=("AVAX", {"stop": "8", "target": "15", "at": NOW - 1000, "long": True,
                                                        "gtc": True, "cloids": {"entry": "0xc9"}, "qty": "2",
                                                        "limit": "10", "leverage": 5, "risk": "4"}))
    status, text = _page(root, "portfolio", B, Trading(Exchange(down={"frontendOpenOrders"})))
    assert status == 200 and "No open orders" not in text and "Open orders<em>" not in text
    order = text.split('<div data-ptab="ord">')[1].split("data-ptab")[0]
    assert order.count('class="jnr pfo8"') == 1 and "oi-sk" in order


#: D2'S SPOT STATE AS READ ON 2026-11-19 (`test_account_mode_funds`): unified, its 29.475877 USDC its one balance
D2_SPOT = {"balances": [{"coin": "USDC", "token": 0, "total": "29.475877", "hold": "0.0", "entryNtl": "0.0"}],
           "tokenToAvailableAfterMaintenance": [[0, "29.475877"]]}


@pytest.mark.parametrize("mode,spot,withdrawable,free", [("unifiedAccount", D2_SPOT, "0.0", "<i>Available</i><b>$29.48</b>"),
                                                         ("disabled", None, "90", "<b>$90.00</b>")])
def test_a_session_s_free_to_trade_is_the_one_its_mode_states(root, mode, spot, withdrawable, free):
    """Beta Mainnet mandate §8 (« Marge libre »): a unified account's perps state reads `withdrawable` 0.0 whatever its
    USDC — its Portfolio said « $0.00 free to trade » on D1 and D2 —; its free margin is its one USDC balance's."""
    status, text = _page(root, "portfolio", B, Trading(Exchange(mode=mode, spot=spot, withdrawable=withdrawable)))
    assert status == 200 and free in text and "<i>Available</i><b>$0.00</b>" not in text


def test_the_session_s_portfolio_and_journal_draw_its_own_history_record_a_fresh_account_s_loading(root):
    """History report S3: the served path (`account_page` → `portfolio_page.scope`) draws « Your trades » and the
    journal's filters from B's own record; an account with no record yet, its pass started by the view, loading."""
    from openinterests.account import history as AH, insights as I
    from tests.test_your_trades import karim, record
    with af.account(B):
        AH._keep(AH.folder(root, "testnet") / I.FILE, record(karim()))
    status, text = _page(root, "portfolio", B, Trading(Exchange()))
    assert status == 200 and 'id="iyou"' in text and "All trades" in text and "oi-sk" not in text.split('id="iyou"')[1].split('<aside class="pfside">')[0]
    status, text = _page(root, "journal", B, Trading(Exchange()))
    assert status == 200 and 'id="oiyf"' in text
    fresh = "0x" + "c9" * 20
    status, text = _page(root, "portfolio", fresh, Trading(Exchange()))
    assert status == 200 and 'id="iyou"' in text and 'aria-busy="true"' in text.split('id="iyou"')[1]


@pytest.mark.parametrize("which", ("portfolio", "journal"))
def test_each_account_view_starts_the_history_insights_pass_once_with_its_own_root(root, which):
    """Epic history report, S1: the account's view starts its history pass (`Trading.insights_soon`), its account's and
    on the view's root — where its page will read the record."""
    trading = Trading(Exchange())
    status, _text = _page(root, which, A, trading)
    assert status == 200 and trading.insights == [(A, root)]
