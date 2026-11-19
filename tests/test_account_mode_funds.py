"""AN ACCOUNT'S FREE MARGIN AND BALANCES, AS ITS MODE STATES THEM (beta Mainnet mandate §8: « Solde », « Marge libre »).

Hyperliquid, account abstraction modes: « For API users, unified account and portfolio margin show all balances and holds
in the spot clearinghouse state. Individual perp dex user states are not meaningful. » A unified account's perps
`clearinghouseState` reads `withdrawable` 0.0 whatever its USDC: read as a standard one, its free margin is $0 —
Portfolio's « free to trade » and Risk's « Free on Hyperliquid perps » said $0.00 on D1 and D2 (29.48 and 29.91 USDC).

The shapes below are REAL public Testnet answers of 2026-11-19 ~06:05 UTC (`/info`, read only), the addresses left
out: a unified account flat (D2), a unified account holding two cross positions (a public account found by
`recentTrades`), and a standard account (« disabled ») holding an isolated position. Read over two minutes, the unified
account's spot USDC `total` moved with its positions' unrealized P&L to the cent, and `portfolio`'s last
`accountValueHistory` point equalled it: on a unified account, the spot USDC total IS the account's USDC value."""
from __future__ import annotations

import json
from decimal import Decimal as D

import pytest

from openinterests.account import files as af
from openinterests.research.momentum_breakout import margin
from openinterests.app import portfolio_page as pf, profile_page, trades

pytestmark = pytest.mark.real_account
NOW = 1_795_068_316_000
ADDRESS = "0x" + "d2" * 20

_EMPTY = {"accountValue": "0.0", "totalNtlPos": "0.0", "totalRawUsd": "0.0", "totalMarginUsed": "0.0"}
#: D2, UNIFIED, FLAT: its 29.475877 USDC in spot alone; its perps state all zeros
UNIFIED_FLAT = {
    "userAbstraction": "unifiedAccount",
    "clearinghouseState": {"marginSummary": _EMPTY, "crossMarginSummary": _EMPTY, "crossMaintenanceMarginUsed": "0.0",
                           "withdrawable": "0.0", "assetPositions": [], "time": 1795068315389},
    "spotClearinghouseState": {"balances": [{"coin": "USDC", "token": 0, "total": "29.475877", "hold": "0.0",
                                             "entryNtl": "0.0"}],
                               "tokenToAvailableAfterMaintenance": [[0, "29.475877"]]}}
_UP = {"accountValue": "243.411471", "totalNtlPos": "361.97816", "totalRawUsd": "105.822771",
       "totalMarginUsed": "180.98908"}
#: A UNIFIED ACCOUNT HOLDING BTC LONG AND ETH SHORT, CROSS: its perps state says $243.41 and `withdrawable` 0.0; its spot USDC
#: 978.805157 — `portfolio`'s account value to the cent — of which 973.438971 available after maintenance
UNIFIED_HELD = {
    "userAbstraction": "unifiedAccount",
    "clearinghouseState": {"marginSummary": _UP, "crossMarginSummary": _UP, "crossMaintenanceMarginUsed": "5.366186",
                           "withdrawable": "0.0", "time": 1795068367653, "assetPositions": [
                               {"type": "oneWay", "position": {
                                   "coin": "BTC", "szi": "0.00403", "leverage": {"type": "cross", "value": 2},
                                   "entryPx": "62009.0", "positionValue": "249.78343", "unrealizedPnl": "-0.11284",
                                   "returnOnEquity": "-0.0009030947", "liquidationPx": None, "marginUsed": "124.891715",
                                   "maxLeverage": 40, "cumFunding": {"allTime": "-0.942008", "sinceOpen": "-0.208313",
                                                                     "sinceChange": "-0.208313"}}},
                               {"type": "oneWay", "position": {
                                   "coin": "ETH", "szi": "-0.0629", "leverage": {"type": "cross", "value": 2},
                                   "entryPx": "1784.3", "positionValue": "112.19473", "unrealizedPnl": "0.03774",
                                   "returnOnEquity": "0.0006725326", "liquidationPx": "16956.2267371177",
                                   "marginUsed": "56.097365", "maxLeverage": 25,
                                   "cumFunding": {"allTime": "1.516887", "sinceOpen": "0.0", "sinceChange": "0.0"}}}]},
    "spotClearinghouseState": {"balances": [{"coin": "USDC", "token": 0, "total": "978.805157", "hold": "299.299767",
                                             "entryNtl": "0.0"}],
                               "tokenToAvailableAfterMaintenance": [[0, "973.438971"]]}}
#: A STANDARD ACCOUNT (« disabled ») HOLDING BTC, ISOLATED: its perps state its own, `withdrawable` 54.388149; its spot
#: USDC apart (837.0), no `tokenToAvailableAfterMaintenance`
STANDARD_HELD = {
    "userAbstraction": "disabled",
    "clearinghouseState": {
        "marginSummary": {"accountValue": "59.153339", "totalNtlPos": "37.78096", "totalRawUsd": "21.372379",
                          "totalMarginUsed": "4.76519"},
        "crossMarginSummary": {"accountValue": "54.388149", "totalNtlPos": "0.0", "totalRawUsd": "54.388149",
                               "totalMarginUsed": "0.0"},
        "crossMaintenanceMarginUsed": "0.0", "withdrawable": "54.388149", "time": 1795068318267, "assetPositions": [
            {"type": "oneWay", "position": {
                "coin": "BTC", "szi": "0.00061", "leverage": {"type": "isolated", "value": 4, "rawUsd": "-33.01577"},
                "entryPx": "73790.5", "positionValue": "37.78096", "unrealizedPnl": "-7.23128",
                "returnOnEquity": "-0.6426056557", "liquidationPx": "54809.3297364598", "marginUsed": "4.76519",
                "maxLeverage": 40, "cumFunding": {"allTime": "-2.652434", "sinceOpen": "-0.758378",
                                                  "sinceChange": "-0.758378"}}}]},
    "spotClearinghouseState": {"balances": [{"coin": "USDC", "token": 0, "total": "837.0", "hold": "0.0",
                                             "entryNtl": "0.0"}]}}
#: THE MODES NOT SERVED, AND ANSWERS THAT ARE NO MODE (the switch preflight's `check_mode`, PR #1426)
REFUSED = ["portfolioMargin", "dexAbstraction", None, "", "unknownMode", 0, {"mode": "default"}]


def _free(doc):
    return margin.free_margin(doc["userAbstraction"], doc["spotClearinghouseState"], doc["clearinghouseState"])


@pytest.mark.parametrize("doc,free", [(UNIFIED_FLAT, "29.475877"), (UNIFIED_HELD, "973.438971"),
                                      (STANDARD_HELD, "54.388149")])
def test_the_free_margin_is_the_one_the_account_s_mode_states(doc, free):
    assert _free(doc) == D(free)


def test_an_account_never_choosing_a_mode_reads_as_standard():
    assert _free({**STANDARD_HELD, "userAbstraction": "default"}) == D("54.388149")


@pytest.mark.parametrize("mode", REFUSED)
def test_a_mode_not_served_is_refused_never_read_as_standard(mode):
    with pytest.raises(ValueError):
        _free({**STANDARD_HELD, "userAbstraction": mode})


def test_a_unified_account_s_balance_unread_is_unknown_never_zero():
    with pytest.raises((KeyError, TypeError)):
        margin.free_margin("unifiedAccount", {"balances": []}, UNIFIED_FLAT["clearinghouseState"])
    with pytest.raises((KeyError, TypeError)):
        margin.free_margin("unifiedAccount", None, UNIFIED_FLAT["clearinghouseState"])


class Exchange:
    """The account's public `info`, as recorded: its mode, its spot state, its perps state on the main DEX; an empty
    builder's DEX; `down` the reads that fail."""

    def __init__(self, doc, down=()):
        self.doc, self.down, self.asked = doc, set(down), []

    def __call__(self, body, **_kw):
        t = body["type"]
        self.asked.append(t)
        if t in self.down:
            raise OSError("down")
        if t == "frontendOpenOrders":
            return []
        if t == "clearinghouseState" and body.get("dex"):
            return {**UNIFIED_FLAT["clearinghouseState"], "withdrawable": "0.0"}
        return self.doc[t]


def _book(root, doc, down=()):
    with af.serving(ADDRESS):
        return trades.book(root, ADDRESS, now_ms=NOW, post=Exchange(doc, down), funds=True)


@pytest.mark.parametrize("doc,free", [(UNIFIED_FLAT, "29.475877"), (UNIFIED_HELD, "973.438971"),
                                      (STANDARD_HELD, "54.388149")])
def test_the_book_s_free_margin_is_its_mode_s(tmp_path, doc, free):
    b = _book(tmp_path, doc)
    assert b["mode"] == doc["userAbstraction"] and b["dexes"][""]["usable"] == D(free)
    assert set(b["positions"]) == {r["position"]["coin"] for r in doc["clearinghouseState"]["assetPositions"]}


@pytest.mark.parametrize("mode", REFUSED)
def test_the_book_of_a_mode_not_served_says_no_free_margin(tmp_path, mode):
    b = _book(tmp_path, {**STANDARD_HELD, "userAbstraction": mode})
    assert b["mode"] is None and all(x["usable"] is None for x in b["dexes"].values())
    assert "BTC" in b["positions"]                                  # its positions still said


@pytest.mark.parametrize("down", ["userAbstraction", "spotClearinghouseState"])
def test_the_book_s_mode_or_balance_unread_is_no_free_margin_and_nothing_kept(tmp_path, down):
    b = _book(tmp_path, UNIFIED_HELD, down={down})
    assert b["dexes"][""]["usable"] is None and b["dexes"][""]["positions"]
    with af.serving(ADDRESS):
        kept = af.mine(tmp_path) / trades.MARGIN_FILE
    assert not kept.exists() or "usable" not in (json.loads(kept.read_text()).get("") or {})


def _spot(doc):
    return {"balances": doc["spotClearinghouseState"]["balances"], "at_ms": NOW}


def test_a_unified_account_s_balances_are_its_one_usdc_balance_and_its_free(tmp_path):
    rows = pf.balances(_book(tmp_path, UNIFIED_HELD), _spot(UNIFIED_HELD))
    assert rows == [("Spot USDC", D("978.805157"), D("973.438971"))]
    assert pf.free_to_trade(rows) == D("973.438971")
    flat = pf.balances(_book(tmp_path, UNIFIED_FLAT), _spot(UNIFIED_FLAT))
    assert pf.free_to_trade(flat) == D("29.475877")
    assert "$29.48 available to trade" in pf.balances_row(flat)


def test_a_standard_account_s_balances_are_each_dex_and_its_spot(tmp_path):
    rows = pf.balances(_book(tmp_path, STANDARD_HELD), _spot(STANDARD_HELD))
    assert rows == [("Hyperliquid perps", D("59.153339"), D("54.388149")), ("XYZ perps", D("0.0"), D("0.0")),
                    ("Spot USDC", D("837.0"), None)]
    assert pf.free_to_trade(rows) == D("54.388149")


def test_a_unified_account_s_balance_unread_is_never_a_free_figure(tmp_path):
    rows = pf.balances(_book(tmp_path, UNIFIED_HELD, down={"spotClearinghouseState"}), _spot(UNIFIED_HELD))
    assert pf.free_to_trade(rows) is None
    assert pf.balances(_book(tmp_path, UNIFIED_HELD), None)[-1] == ("Spot USDC", None, None)


@pytest.mark.parametrize("doc,free", [(UNIFIED_FLAT, "29.475877"), (STANDARD_HELD, "54.388149")])
def test_risk_s_free_margin_is_the_book_s_its_mode_s(tmp_path, doc, free):
    """Risk's « Available to trade » reads what Portfolio's book last kept (`profile_page.free_margin`) — one name in
    both modes, Portfolio's (scene S-A, Vincent 2026-11-19: « Available to trade » in Risk instead of « Free on
    Hyperliquid perps », « available to trade » in Portfolio instead of « free to trade »: « ok pour tout »)."""
    with af.serving(ADDRESS):
        _book(tmp_path, doc)
        got = profile_page.free_margin(tmp_path, now_ms=NOW)
        assert got == D(free)
    card = profile_page.risk_cards(alloc=None, dd=None, risk=None, account=None, free=got)
    assert f'Available to trade</span><span class="pv">{profile_page.cents(got)}' in card
    rows = pf.balances(_book(tmp_path, doc), _spot(doc))
    assert f"{pf._usd(got)} available to trade" in pf.balances_row(rows)
    assert "Free on" not in card and "free to trade" not in pf.balances_row(rows)


@pytest.mark.parametrize("then,down", [("portfolioMargin", ()), ("unifiedAccount", ("spotClearinghouseState",)),
                                       ("disabled", ("userAbstraction",))])
def test_a_free_margin_once_read_is_gone_when_the_mode_no_longer_states_it(tmp_path, then, down):
    """Codex adversarial review of e3ef38d0: after a good read, a mode refused or unread, or a unified balance unread,
    left the last free margin kept — Risk said $54.39 for three minutes."""
    _book(tmp_path, STANDARD_HELD)
    with af.serving(ADDRESS):
        assert profile_page.free_margin(tmp_path, now_ms=NOW) == D("54.388149")
    _book(tmp_path, {**STANDARD_HELD, "userAbstraction": then}, down=down)
    with af.serving(ADDRESS):
        assert profile_page.free_margin(tmp_path, now_ms=NOW) is None


@pytest.mark.parametrize("then,down", [("portfolioMargin", ("clearinghouseState",)),
                                       ("disabled", ("clearinghouseState", "userAbstraction"))])
def test_a_perps_read_failing_never_brings_back_a_free_margin_its_mode_does_not_state(tmp_path, then, down):
    """Codex adversarial re-pass on 2acea961: the perps read failing too, the last free margin came back as the dex's
    « last read » — under a mode refused, or unread."""
    _book(tmp_path, STANDARD_HELD)
    b = _book(tmp_path, {**STANDARD_HELD, "userAbstraction": then}, down=down)
    assert b["dexes"][""]["usable"] is None and not b["dexes"][""]["read"]
    with af.serving(ADDRESS):
        assert profile_page.free_margin(tmp_path, now_ms=NOW) is None


def test_a_perps_read_failing_under_a_mode_served_keeps_its_last_figure_dated(tmp_path):
    """The book's rule kept (« the last usable margin read and its instant »): the mode read now and served."""
    _book(tmp_path, STANDARD_HELD)
    b = _book(tmp_path, STANDARD_HELD, down=("clearinghouseState",))
    assert b["dexes"][""]["usable"] == D("54.388149") and b["dexes"][""]["at_ms"] == NOW


@pytest.mark.parametrize("doc,down", [({**STANDARD_HELD, "userAbstraction": "portfolioMargin"}, ()),
                                      ({**STANDARD_HELD, "userAbstraction": "dexAbstraction"}, ()),
                                      (UNIFIED_HELD, ("userAbstraction",))])
def test_balances_of_a_mode_unread_or_not_served_never_read_its_perps_state_as_standard(tmp_path, doc, down):
    """Codex adversarial review of e3ef38d0: a mode refused, or a unified account's mode unread, showed its perps state
    as a standard account's (« Hyperliquid perps $243.41 » beside its USDC)."""
    rows = pf.balances(_book(tmp_path, doc, down=down), _spot(doc))
    assert [r for r in rows if r[0].endswith(" perps")] == [("Hyperliquid perps", None, None), ("XYZ perps", None, None)]
    assert pf.free_to_trade(rows) is None


class Builders(Exchange):
    """The same account trading a builder's dex too (lot H3, `scpe`): its own `withdrawable` there, 12.5."""

    def __call__(self, body, **_kw):
        if body["type"] == "clearinghouseState" and body.get("dex") == "scpe" and "clearinghouseState" not in self.down:
            self.asked.append("clearinghouseState")
            return {**UNIFIED_FLAT["clearinghouseState"], "withdrawable": "12.5",
                    "marginSummary": {**_EMPTY, "accountValue": "15.0"}}
        return super().__call__(body)


def _builders(root, doc, down=()):
    x = Builders(doc, down)
    with af.serving(ADDRESS):
        return trades.book(root, ADDRESS, dexes=("scpe",), now_ms=NOW, post=x, funds=True), x


@pytest.mark.parametrize("doc,free", [(UNIFIED_HELD, {"": "973.438971", "xyz": "973.438971", "scpe": "973.438971"}),
                                      (STANDARD_HELD, {"": "54.388149", "xyz": "0.0", "scpe": "12.5"})])
def test_a_builder_s_dex_free_margin_is_its_mode_s_its_mode_and_spot_read_once(tmp_path, doc, free):
    """THE MODE AND THE DEX TOGETHER (#1429 rebased on lot H3): standard, each dex its own `withdrawable` (« separate DEX
    balances »); unified, the one spot USDC for every dex (« individual perp dex user states are not meaningful »). The
    mode and the spot state read once for the page, whatever its dexes."""
    b, x = _builders(tmp_path, doc)
    assert {d: v["usable"] for d, v in b["dexes"].items()} == {d: D(v) for d, v in free.items()}
    assert x.asked.count("userAbstraction") == 1 and x.asked.count("spotClearinghouseState") == 1
    rows = pf.balances(b, _spot(doc))
    if doc is UNIFIED_HELD:
        assert rows == [("Spot USDC", D("978.805157"), D("973.438971"))]
        assert pf.free_to_trade(rows) == D("973.438971")
    else:
        assert [r for r in rows if r[0].endswith(" perps")] == [
            ("Hyperliquid perps", D("59.153339"), D("54.388149")), ("XYZ perps", D("0.0"), D("0.0")),
            ("SCPE perps", D("15.0"), D("12.5"))]
        assert pf.free_to_trade(rows) == D("54.388149") + D("12.5")


@pytest.mark.parametrize("mode", REFUSED)
def test_a_mode_not_served_is_refused_on_every_dex(tmp_path, mode):
    b, _x = _builders(tmp_path, {**STANDARD_HELD, "userAbstraction": mode})
    assert set(b["dexes"]) == {"", "xyz", "scpe"} and all(v["usable"] is None for v in b["dexes"].values())
    rows = pf.balances(b, _spot(STANDARD_HELD))
    assert all(r[1] is None and r[2] is None for r in rows if r[0].endswith(" perps"))
    assert pf.free_to_trade(rows) is None


@pytest.mark.parametrize("before,then", [(UNIFIED_HELD, "disabled"), (STANDARD_HELD, "unifiedAccount"),
                                         (STANDARD_HELD, "default")])
def test_a_perps_read_failing_never_carries_a_free_margin_across_modes(tmp_path, before, then):
    """Codex adversarial review of deea6ecd: the last figure kept under one served mode came back, the perps read
    failing, under another — a unified account's spot USDC said as a standard one's perps margin, or the reverse. The
    figure kept names its mode; a mode other than the one read now drops it (an entry naming none too)."""
    _book(tmp_path, before)
    with af.serving(ADDRESS):
        assert profile_page.free_margin(tmp_path, now_ms=NOW) is not None
    b = _book(tmp_path, {**before, "userAbstraction": then}, down=("clearinghouseState",))
    same = {"disabled": "standard", "default": "standard"}.get(then) == {"disabled": "standard"}.get(
        before["userAbstraction"])
    assert (b["dexes"][""]["usable"] is not None) is same
    with af.serving(ADDRESS):
        assert (profile_page.free_margin(tmp_path, now_ms=NOW) is not None) is same


def test_a_figure_kept_without_its_mode_is_never_said(tmp_path):
    """An entry written before the figure named its mode: unknown which mode it was, never brought back."""
    with af.serving(ADDRESS):
        kept = af.mine(tmp_path) / trades.MARGIN_FILE
        kept.parent.mkdir(parents=True, exist_ok=True)
        kept.write_text(json.dumps({"": {"usable": "900", "at_ms": NOW}}))
    b = _book(tmp_path, STANDARD_HELD, down=("clearinghouseState",))
    assert b["dexes"][""]["usable"] is None
