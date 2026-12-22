"""A BETA ACCOUNT'S ASSET, TRADED BY ITS OWN SIGNATURE (trading plan, lot L2; the one switch of §2): its view and its
ticket are today's, built from its own Profile, its own free margin and Hyperliquid read now — never the trader's files —;
the figures the ticket showed are the ones an entry sends (`entry_plan`), its checks replayed at the relay
(`entry_still`); its position drawn by today's renderers, the same figures as the trader's for the same position."""
from __future__ import annotations

import re
from decimal import Decimal as D
from html import unescape

import pytest

from openinterests.orders import relay as RL
from openinterests.orders import state as ST
from openinterests.account import files as af
from openinterests.app import asset_page
from openinterests.app.web_decide import NEW_FIGURES
from tests.profile_scene import set_profile
from tests.test_asset_page import _confirmed, scene
from tests.test_orders_relay import Hyperliquid
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam

B = "0x" + "b7" * 20


def _signed_in(s, monkeypatch):
    monkeypatch.setenv("OI_ACCOUNT_MODE", "session")
    s.hl = Hyperliquid()
    s.hl.withdrawable = "1000.0"
    s.desk.trading = RL.Trading(s.root, net="testnet", signer="http://localhost:8785", hl=s.hl, clock=s.desk.clock,
                                desk=s.desk)
    s.desk.trading.budget.minute = 10 ** 9          # the double's minute is not Hyperliquid's: `test_orders_read_budget`
    with af.account(B):
        set_profile(s.root, "10000", risk=("usd", "50"))
    return s


def _enabled(s):
    ST.State(s.root, B, "testnet").set_agent({"address": "0x" + "e5" * 20, "valid_until": 2 ** 62})


def _as_b(s, call, *a, **k):
    with af.serving(B):
        return call(*a, **k)


def rows(html: str) -> dict:
    return {unescape(re.sub(r"<[^>]+>", "", k)): " ".join(unescape(re.sub(r"<[^>]+>", " ", v)).split())
            for k, v in re.findall(r'<div class="hr[^"]*"[^>]*><span>(.*?)</span><b[^>]*>(.*?)</b></div>', html)}


@pytest.mark.parametrize("unified", (False, True))
def test_a_beta_account_s_ticket_is_today_s_its_press_enable_trading_until_its_agent(tmp_path, monkeypatch, sdk_types,
                                                                                       unified):
    s = _signed_in(scene(tmp_path), monkeypatch)
    if unified:                                             # its USDC in its spot balance (mandate §8)
        s.hl.mode, s.hl.withdrawable, s.hl.spot = "unifiedAccount", "0.0", "1000.0"
    _as_b(s, s.desk.prepare, "AVAX", {"kind": "market", "stop": "10", "target": "12"})
    v = _as_b(s, s.desk.asset_view, "AVAX")
    assert 'data-signed="1"' in v["panel"] and '<button type="button" class="go" data-go="enable">Enable trading</button>' \
        in v["panel"] and "Place order" not in v["panel"]
    _enabled(s)
    v = _as_b(s, s.desk.asset_view, "AVAX")
    q = v["state"]["figures"]["quote"]
    assert f'data-go="place" data-quote="{q["id"]}">Place order</button>' in v["panel"]
    #: ITS SIZE THE QUOTE'S, IN ITS FIELD (framing 74, lot 4: typed in place)
    assert re.search(r'<span data-rv>−\$', v["panel"]) and re.search(rf'<input id="oiszi"[^>]* value="{q["qty"]}"', v["panel"])
    #: NOTHING OF THE TRADER'S: its orders and its closed trades are not this account's
    assert v["panes"]["Orders"] == "" and v["counts"]["History"] == 0
    #: ITS OWN FREE MARGIN, never the trader's: short, its button says so
    s.hl.withdrawable, s.hl.spot = "1.0", "1.0"
    assert "Insufficient margin" in _as_b(s, s.desk.asset_view, "AVAX")["panel"]
    #: THE TRADER'S ACCOUNT, IN THE SAME « SESSION » MODE: today's path, never the signed one
    from tests.momentum_testnet_double import ACCOUNT
    with af.serving(ACCOUNT):
        assert 'data-signed' not in s.desk.asset_view("AVAX")["panel"]


def test_the_entry_is_the_ticket_s_figures_and_its_checks_are_replayed_at_the_relay(tmp_path, monkeypatch, sdk_types):
    s = _signed_in(scene(tmp_path), monkeypatch)
    _enabled(s)
    _as_b(s, s.desk.prepare, "AVAX", {"kind": "market", "stop": "10", "target": "12"})
    q = _as_b(s, s.desk.asset_view, "AVAX")["state"]["figures"]["quote"]
    plan, why = _as_b(s, s.desk.entry_plan, "AVAX", q["id"])
    assert (plan, why) == ({"long": True, "qty": str(q["qty"]), "limit": str(q["limit_px"]), "leverage": q["leverage"],
                            "stop": "10", "target": "12", "quote": q["id"], "risk": "50.00"}, "")
    assert _as_b(s, s.desk.entry_still, "AVAX", q["id"]) == ""
    assert _as_b(s, s.desk.entry_plan, "AVAX", "f" * 32) == (None, NEW_FIGURES)           # another quote
    with af.serving(B):                                       # the idea it came from ended since
        rec, sealed = s.desk._per_account("plans")[q["id"]]
        s.desk._per_account("plans")[q["id"]] = (dict(rec, idea_end_ms=1, idea_levels={"network": "mainnet"}), sealed)
        assert s.desk.entry_still("AVAX", q["id"]).startswith("Not placed — the idea ended")
        s.desk._per_account("plans")[q["id"]] = (rec, sealed)
    with af.account(B):                                       # its Profile's max risk lowered since (Codex, 4a3b40a6)
        from openinterests.account import profile
        profile.write_risk(s.root, "usd", "10", at_ms=2)
    assert "size" in _as_b(s, s.desk.entry_still, "AVAX", q["id"])
    with af.account(B):
        profile.write_risk(s.root, "usd", "50", at_ms=3)
    assert _as_b(s, s.desk.entry_still, "AVAX", q["id"]) == ""
    s.tn.book.tick("AVAX", D("9.9"))                          # the book past the stop: never opened beyond it
    assert "stop" in _as_b(s, s.desk.entry_still, "AVAX", q["id"])
    _as_b(s, s.desk.prepare, "AVAX", {"stop": "9.5"})          # the figures changed: confirmed again
    assert _as_b(s, s.desk.entry_plan, "AVAX", q["id"]) == (None, NEW_FIGURES)
    _as_b(s, s.desk.prepare, "AVAX", {"kind": "limit", "entry": "10.4"})        # a limit, resting until cancelled (L3)
    v = _as_b(s, s.desk.asset_view, "AVAX")
    q = v["state"]["figures"]["quote"]
    assert _as_b(s, s.desk.entry_plan, "AVAX", q["id"])[0] == {
        "long": True, "qty": str(q["qty"]), "limit": "10.4", "leverage": q["leverage"], "stop": "9.5", "target": "12",
        "quote": q["id"], "gtc": True, "risk": "50.00"}
    assert _as_b(s, s.desk.entry_still, "AVAX", q["id"]) == ""                 # resting: no bound by the book's ask
    #: NO ORDER ROW (Vincent, 2026-12-08, framing 88 §6: « le type d'ordre, pas besoin d'avoir ici »)
    assert "Order" not in rows(v["panel"]) and "Good till cancelled" not in v["panel"]


def test_a_beta_account_s_position_reads_as_the_trader_s_same_position(tmp_path, monkeypatch, sdk_types):
    """Mockup 07, « no change »: the same position — Hyperliquid's figures, its stop and Target resting — reads the same
    on both paths, WITH THE SAME GESTURES (lot L4: its Stop and Target windows, « Reduce », « Close position »); only its
    fees wait for lot L8."""
    s = scene(tmp_path)
    _confirmed(s)
    s.fill_at("10.2")
    trader = s.desk.asset_view("AVAX")
    _signed_in(s, monkeypatch)
    double = s.tn.book.http
    s.hl.resting = {1: {"c": "0x" + "a1" * 16, "tpsl": "sl", "px": "10", "b": False},
                    2: {"c": "0x" + "a2" * 16, "tpsl": "tp", "px": "12", "b": False}}
    fake = s.hl.info
    s.hl.info = lambda body: double(body) if body["type"] == "clearinghouseState" else fake(body)
    ST.State(s.root, B, "testnet").set_opened("AVAX", {"stop": "10", "target": "12", "at": 1, "long": True})
    beta = _as_b(s, s.desk.asset_view, "AVAX")
    mine, theirs = rows(beta["panel"].split("<template")[0]), rows(trader["panel"])
    assert mine.pop("Fees") == mine.pop("Funding") == "—" and theirs.pop("Fees") and theirs.pop("Funding")   # C18
    assert mine == theirs and len(mine) == 7 and "Liq. price" in mine and "Risk" not in mine, (mine, theirs)
    strip = lambda h: " ".join(unescape(re.sub(r"<[^>]+>", " ", h)).split())             # noqa: E731
    assert strip(beta["panes"]["Positions"]) == strip(trader["panes"]["Positions"])
    assert 'data-go="close">Close position</button><template data-oi-close>' in beta["panel"]
    controls = lambda h: re.findall(r'(data-(?:menu|wz|go)="[^"]+")', h)                  # noqa: E731
    assert controls(beta["panel"]) == controls(trader["panel"]) == [
        'data-menu="stop"', 'data-menu="target"', 'data-wz="reduce"', 'data-go="close"']
    assert trader["panes"]["Orders"] and beta["panes"]["Orders"] == ""           # the trader's orders never B's


def test_a_signed_position_s_fees_and_funding_so_far_are_read_never_unknown(tmp_path, monkeypatch, sdk_types):
    """Scene S-A rehearsal, 2026-11-19: an open position's « Fees · Funding » said « unknown » — mockup UX-B1 07 waits for
    the figures and shows them. Read: its fees the fills of the position since it opened (its entry's, by the cloid its
    record keeps — the account's fills since its entry, its page reads with its view, `Desk._signed_asset`), its funding Hyperliquid's
    `cumFunding.sinceOpen`; a fill of an earlier trade on the market never counted. Not read: « unknown », as before."""
    s = _signed_in(scene(tmp_path), monkeypatch)
    _enabled(s)
    s.hl.position, s.hl.entry, s.hl.mid = D("2"), D("10.2"), D("10.5")
    s.hl.resting = {1: {"c": "0x" + "a1" * 16, "tpsl": "sl", "px": "10", "b": False}}
    #: ITS RECORD AS A MARKET ENTRY PLACED WRITES IT (`relay.opened_record`; scene S-A, 2026-11-19: a record written by
    #: hand here named a cloid the real one never kept, and the live page stayed « unknown »)
    from openinterests.orders import sequences as SQ
    at = s.desk.trading._ms() - 60_000
    record = RL.opened_record(SQ.entry({"coin": "AVAX", "long": True, "qty": "2", "limit": "10.6", "stop": "10",
                                        "target": "12", "leverage": 3, "quote": "q"}, at))
    cloid = record["cloid"]
    ST.State(s.root, B, "testnet").set_opened("AVAX", record)
    fill = lambda side, sz, start, t, tid, fee, c=None: {                                     # noqa: E731
        "coin": "AVAX", "px": "10.2", "sz": sz, "side": side, "time": t, "startPosition": start, "oid": tid, "fee": fee,
        "tid": tid, "cloid": c, "feeToken": "USDC", "crossed": True, "hash": "0x" + "0" * 64}
    from openinterests.execution import margin
    from openinterests.app.web_decide import _fills_since
    pause = s.desk.trading.pause_reads(B) + [_fills_since(B, record)]

    def fees(given_fills):
        """The view as its browser gives its reads (lot H3: its position, its orders and the pause's)."""
        #: AND THE ACCOUNT'S MODE AND SPOT STATE, THE TOP BAR'S AVAILABLE (framing 74, lot 1, `Trading.account_read`)
        #: AND ITS ORDERS ON EACH OF PORTFOLIO'S DEXES, THE BUTTON'S « Open orders » (framing 88, C21)
        bodies = [margin.state_query(B, "AVAX"), margin.orders_query(B, "AVAX")] + pause + [
            margin.mode_query(B), {"type": "spotClearinghouseState", "user": B},
            {"type": "frontendOpenOrders", "user": B, "dex": "xyz"}]
        reads = [[b, given_fills if b["type"] == "userFillsByTime" else s.hl.info(b)] for b in bodies]
        v = _as_b(s, s.desk.shown_view, "AVAX", reads=reads)
        assert "reads" not in v                         # never a read asked for this figure alone (Codex, 3273ce2b)
        got = rows(v["panel"].split("<template")[0])
        return f"{got['Fees']} · {got['Funding']}"                 # two rows (framing 106, lot 6)
    entry = fill("B", "2", "0.0", at + 1_000, 3, "0.0092", cloid)
    assert fees([fill("B", "1", "0.0", at - 600_000, 1, "0.40"), fill("A", "1", "1", at - 500_000, 2, "0.40"),
                 entry]) == "−$0.01 · $0.00"
    assert fees([dict(entry, cloid="0x" + "99" * 16)]) == "— · —"                              # not its entry's
    assert fees([]) == "— · —"                                                                 # not among them
    #: CODEX ADVERSARIAL REVIEW OF 3273ce2b: A PAGE AT HYPERLIQUID'S CAP may miss a fill of the position — unknown
    assert fees([entry] + [dict(fill("B", "1", "0.0", at + 2_000 + n, 10 + n, "0.1"), coin="BTC")
                           for n in range(1999)]) == "— · —"
    #: A VIEW THE SERVER READS ITSELF (Codex re-pass on d87fc19e): the fills since its entry read once with the view
    s.hl.fills, asked, info = [entry], [], s.hl.info
    s.hl.info = lambda body: (asked.append(body["type"]), info(body))[1]
    assert rows(_as_b(s, s.desk.asset_view, "AVAX")["panel"].split("<template")[0])["Fees"] == "−$0.01"
    assert asked.count("userFillsByTime") == 1


def test_an_entry_interrupted_with_its_protections_resting_says_so_and_continue_removes_them(tmp_path, monkeypatch,
                                                                                               sdk_types):
    """Codex adversarial review of 112eec14 (UX-B1, 11): « Cancel not finished », « Continue »."""
    from openinterests.orders import sequences as SQ
    s = _signed_in(scene(tmp_path), monkeypatch)
    _enabled(s)
    seq = SQ.entry({"coin": "AVAX", "long": True, "qty": "2", "limit": "10.6", "stop": "10", "target": "12",
                    "leverage": 3, "quote": "q"}, 0)
    own = ST.State(s.root, B, "testnet")
    #: UNDER WAY, ANY REDRAW: the button carries the wait, no line of steps (Vincent, 2026-11-18: « Ça fait bricolage »)
    own.begin(dict(seq, step=SQ.ENTRY, placed=[seq["cloids"]["stop"]], until=2 ** 62))
    panel = _as_b(s, s.desk.asset_view, "AVAX")["panel"]
    assert '<button type="button" class="go" aria-busy="true" disabled><span class="oisp"></span>Placing order…</button>' \
        in panel and 'class="cif' not in panel
    own.put(dict(own.sequence(), until=0), was=own.sequence())
    panel = _as_b(s, s.desk.asset_view, "AVAX")["panel"]
    assert '<em class="amb">Cancel not finished</em>' in panel and 'data-go="place">Continue</button>' in panel
    assert f'data-tip="Until removed, its stop acts on any AVAX position"' in panel


def test_a_signed_limit_reads_on_the_book_then_in_part_then_unprotected_and_pauses_new_orders(tmp_path, monkeypatch,
                                                                                              sdk_types):
    """Trading plan, lot L3 (UX-B1 08 « no change », 09, 10): the limit resting, today's order on the book and « Cancel
    order »; filled in part, today's partial block, its stop waiting for the entry's end and its Target for the full fill,
    « Cancel the rest »; no stop resting, « Set stop » in its place; and every ticket « New orders paused »."""
    s = _signed_in(scene(tmp_path), monkeypatch)
    _enabled(s)
    c = {k: "0x" + n * 32 for k, n in (("entry", "1"), ("stop", "2"), ("target", "3"))}
    ST.State(s.root, B, "testnet").set_opened("AVAX", {"stop": "10", "target": "12", "at": 1, "long": True, "gtc": True,
                                                       "cloids": c, "qty": "2", "limit": "10.2", "leverage": 3})
    s.hl.resting = {1: {"c": c["stop"], "tpsl": "sl", "px": "10", "b": False, "pos": True},
                    2: {"c": c["entry"], "px": "10.2", "b": True, "sz": "2", "orig": "2"},
                    3: {"c": c["target"], "tpsl": "tp", "px": "12", "b": False, "pos": False, "sz": "2", "parent": 2}}
    panel = _as_b(s, s.desk.asset_view, "AVAX")["panel"]
    assert '<span class="sumh"><em class="pos">Long</em><i> · </i><span>Limit</span></span>' in panel and 'data-signed="1"' in panel
    assert rows(panel) == {"Entry": "$10.200", "Stop": "$10.000", "Target": "$12.000", "RR": "9.0", "Risk": "−$0.40",
                           "Size": "2 AVAX $20", "Leverage": "3× isolated"}
    #: « MODIFY ORDER » (lot L4): each price its window, as today's order on the book — never the trader's order route
    assert all(f'data-menu="{k}"' in panel for k in ("entry", "stop", "target")) and "data-order" not in panel
    s.hl.resting[1]["px"] = "9.9"                             # a change half applied: the stop as Hyperliquid holds it
    assert rows(_as_b(s, s.desk.asset_view, "AVAX")["panel"])["Stop"] == "$9.9000"
    s.hl.resting[1]["px"] = "10"
    assert 'data-go="cancel-order">Cancel order</button>' in panel
    s.hl.fill_rest(D("0.5"))
    panel = _as_b(s, s.desk.asset_view, "AVAX")["panel"]
    got = rows(panel)
    assert '<em class="pos">Long</em><i> · </i><span>partly filled</span>' in panel and got["Order"].startswith("1.5 at $10.200")
    assert got["Target"] == "+$0.75 $12.000" and f'data-tip="{asset_page.AFTER_ENTRY}"' in panel
    assert 'data-wz="cancel-rest">Cancel the rest' in panel and 'data-wz="reduce" disabled>' in panel
    assert 'data-menu="stop"' not in panel and 'data-menu="target"' in panel               # « Move target » offered
    s.hl.fill_rest(D("1.5"))
    s.hl.resting = {}                                         # its stop removed elsewhere
    panel = _as_b(s, s.desk.asset_view, "AVAX")["panel"]
    assert '<button type="button" class="set" data-menu="stop">Set stop<i>›</i></button>' in panel
    assert 'data-go="close">Close position</button>' in panel
    s.hl.position = D(0)
    s.desk.trading.paused = lambda account: RL.PAUSED          # a position elsewhere without a stop (`Trading.paused`)
    panel = _as_b(s, s.desk.asset_view, "AVAX")["panel"]
    assert '<button type="button" class="go" disabled>New orders paused</button>' in panel
    assert f'data-tip="{asset_page.NO_STOP}"' not in panel               # no ⓘ in the ticket (framing 88, C17)


def test_an_entry_s_checks_read_its_balance_together_the_markets_kept_and_the_book_last(tmp_path, monkeypatch,
                                                                                       sdk_types):
    """The Testnet rehearsal of 2026-11-18: an entry's checks replayed in 1.5 s, five reads one after another — the
    balance's reads sent together, Hyperliquid's markets as the account's trading keeps them (no `meta`, no
    `metaAndAssetCtxs`), the book read last (Codex adversarial re-pass on 69f34794)."""
    s = _signed_in(scene(tmp_path), monkeypatch)
    _enabled(s)
    _as_b(s, s.desk.prepare, "AVAX", {"kind": "market", "stop": "10", "target": "12"})
    q = _as_b(s, s.desk.asset_view, "AVAX")["state"]["figures"]["quote"]
    reader, info, seen = s.desk.service._reader, s.hl.info, []
    s.desk.service._reader = lambda body: (seen.append(body["type"]), reader(body))[1]
    s.hl.info = lambda body: (seen.append(body["type"]), info(body))[1]
    assert _as_b(s, s.desk.entry_still, "AVAX", q["id"]) == ""
    assert "meta" not in seen and "metaAndAssetCtxs" not in seen
    #: ITS MODE KEPT A MINUTE (`relay.MODE_MS`): read by the view just before, its balances read again
    assert "userAbstraction" not in seen and seen.index("l2Book") > seen.index("spotClearinghouseState")


def test_the_view_of_a_beta_account_reads_its_last_read_back(tmp_path, monkeypatch, sdk_types):
    """The view asked right after a gesture draws the position and orders its last relay read back (`Trading.reading`,
    the account's own)."""
    s = _signed_in(scene(tmp_path), monkeypatch)
    _enabled(s)
    asked, reading = [], s.desk.trading.reading
    s.desk.trading.reading = lambda account=None: (asked.append(account), reading(account))[1]
    _as_b(s, s.desk.asset_view, "AVAX")
    assert B in asked


def test_an_entry_s_book_is_read_after_its_idea_s_check_never_before_it(tmp_path, monkeypatch, sdk_types):
    """Codex adversarial review of ed181fac: the idea's prices read beside the book let a slow idea check approve an
    entry on a book read before it — the market fallen past the stop meanwhile. The book is read once the idea is
    checked: past the stop, refused."""
    import threading
    from openinterests.ideas import idea_dead
    s = _signed_in(scene(tmp_path), monkeypatch)
    _enabled(s)
    _as_b(s, s.desk.prepare, "AVAX", {"kind": "market", "stop": "10", "target": "12"})
    q = _as_b(s, s.desk.asset_view, "AVAX")["state"]["figures"]["quote"]
    read, reader = threading.Event(), s.desk.service._reader
    s.desk.service._reader = lambda body: (read.set() if body["type"] == "l2Book" else None, reader(body))[1]

    def slow_check(*a, **k):
        read.wait(1)                                         # a book read meanwhile, if any
        s.tn.book.tick("AVAX", D("9.9"))                     # the market past the stop while the idea is checked
        return None
    monkeypatch.setattr(idea_dead, "why", slow_check)
    assert "stop" in _as_b(s, s.desk.entry_still, "AVAX", q["id"])


def test_a_view_s_ideas_read_testnet_s_markets_as_a_display_never_afresh(tmp_path, monkeypatch, sdk_types):
    """The Testnet rehearsal of 2026-11-18, the view after each gesture 0.8–1.5 s — its ideas' cards read Testnet's markets
    (`meta`, `metaAndAssetCtxs`: 0.47 + 0.7 s) afresh, outside the view's display scope: read as the display's few-seconds
    read (`_order_mark`'s own rule), as the rest of the view."""
    s = _signed_in(scene(tmp_path), monkeypatch)
    _enabled(s)
    reader, seen = s.desk.service._reader, []
    s.desk.service._reader = lambda body: (seen.append(body["type"]), reader(body))[1]
    _as_b(s, s.desk.asset_view, "AVAX", ideas=True)
    seen.clear()
    _as_b(s, s.desk.asset_view, "AVAX", ideas=True)            # within the few seconds: nothing read again
    assert "meta" not in seen and "metaAndAssetCtxs" not in seen, seen


def test_an_entry_s_book_is_read_after_its_balance_never_before_it(tmp_path, monkeypatch, sdk_types):
    """Codex adversarial re-pass on 69f34794: the book read beside the balance let a slow balance read approve an entry
    on a book read before it — the market fallen past the stop meanwhile. The book is read last: past the stop,
    refused."""
    import threading
    s = _signed_in(scene(tmp_path), monkeypatch)
    _enabled(s)
    _as_b(s, s.desk.prepare, "AVAX", {"kind": "market", "stop": "10", "target": "12"})
    q = _as_b(s, s.desk.asset_view, "AVAX")["state"]["figures"]["quote"]
    read, reader, info = threading.Event(), s.desk.service._reader, s.hl.info
    s.desk.service._reader = lambda body: (read.set() if body["type"] == "l2Book" else None, reader(body))[1]

    def slow_balance(body):
        if body["type"] == "spotClearinghouseState":       # its mode kept a minute (`relay.MODE_MS`), its balance read
            read.wait(1)                                     # a book read meanwhile, if any
            s.tn.book.tick("AVAX", D("9.9"))                 # the market past the stop while the balance is read
        return info(body)
    s.hl.info = slow_balance
    assert "stop" in _as_b(s, s.desk.entry_still, "AVAX", q["id"])


@pytest.mark.usefixtures("r7")                 # R7's pause, pinned (tests/conftest.py)
def test_a_builder_s_market_its_ticket_on_its_dex_s_margin_and_cap_its_position_read_on_its_dex(tmp_path, monkeypatch,
                                                                                                  sdk_types):
    """LOT H3: a HIP-3 market (`dex:COIN`) on a beta account's page, as Hyperliquid's own — its ticket sized on ITS DEX'S
    free margin and capped by its dex's leverage (3× on `scpe:SHAU`), never the main dex's; its position and orders read
    on its dex, its gestures today's."""
    from openinterests.market import capture
    from openinterests.app.web_decide import Desk, Sessions
    from tests.manual_scene import Manual
    from tests.test_orders_hip3 import COIN, DEX, Builder
    s = Manual(tmp_path, mark="10.5", coin=COIN)
    s.tn.book.max_leverage[COIN] = 3                        # its dex's cap, as Testnet's
    capture.append(s.root, {"t_ms": s.now_ms() - 60_000, "ctx": {COIN: ["2000000", "10.5", "10.5", "-0.00001", "5e7"]},
                            "prev_day": {COIN: "10"}})
    s.desk = Desk(s.tn.sc.service, Sessions(s.root / "sessions.json", clock=lambda: s.tn.sc.t))
    _signed_in(s, monkeypatch)
    s.hl = s.desk.trading.hl = Builder()
    s.hl.withdrawable, s.hl.main = "1000.0", "0.0"
    _enabled(s)
    _as_b(s, s.desk.prepare, COIN, {"kind": "market", "stop": "10", "target": "12"})
    v = _as_b(s, s.desk.asset_view, COIN)
    q = v["state"]["figures"]["quote"]
    assert f'data-go="place" data-quote="{q["id"]}">Place order</button>' in v["panel"] and q["leverage"] <= 3
    assert {"type": "clearinghouseState", "user": B, "dex": DEX} in s.hl.reads
    plan, why = _as_b(s, s.desk.entry_plan, COIN, q["id"])
    assert why == "" and plan["leverage"] == q["leverage"] and _as_b(s, s.desk.entry_still, COIN, q["id"]) == ""
    #: ITS DEX'S BALANCE SHORT, THE MAIN ONE'S FULL: insufficient — never the main dex's margin
    s.hl.withdrawable, s.hl.main = "1.0", "1000.0"
    assert "Insufficient margin" in _as_b(s, s.desk.asset_view, COIN)["panel"]
    #: A POSITION ON ITS DEX, ITS STOP RESTING THERE: drawn with today's gestures, protected
    s.hl.position, s.hl.entry = D("2"), D("10.5")
    s.hl.resting = {1: {"c": "0x" + "a1" * 16, "tpsl": "sl", "px": "10", "b": False}}
    v = _as_b(s, s.desk.asset_view, COIN)
    assert 'data-go="close">Close position</button>' in v["panel"] and 'data-menu="stop"' in v["panel"]
    assert {"type": "frontendOpenOrders", "user": B, "dex": DEX} in s.hl.reads
    assert "New orders paused" not in v["panel"]
    #: THE ACCOUNT'S DEXES NOT ALL READ (2000 fills in the hours read; Codex adversarial re-pass on 9608f53a): its position
    #: and its gestures still drawn, as its browser reads it; flat, its new entries paused — never a view refused
    from tests.test_orders_protections import _browser
    now, s.info_ = int(s.desk.clock() * 1000), s.hl.info
    s.hl.testnet_dexes, s.desk.trading._perp = True, None    # more dexes than the pause reads: found by the fills
    s.hl.latest = [{"coin": "AVAX", "time": now - i, "side": "B", "sz": "1", "px": "10"} for i in range(2000)]
    v = _browser(s, s.desk.shown_view, COIN)[0]
    assert 'data-go="close">Close position</button>' in v["panel"] and "nostop" not in v
    s.hl.position, s.hl.resting = D(0), {}
    assert '<button type="button" class="go" disabled>New orders paused</button>' in _as_b(
        s, s.desk.asset_view, COIN)["panel"]


def test_the_ticket_s_entry_names_the_idea_its_plan_came_from(tmp_path, monkeypatch, sdk_types):
    """« Use this plan »: the entry keeps its idea, what takes the idea on the signed path (`ideas.taken`)."""
    s = _signed_in(scene(tmp_path), monkeypatch)
    _enabled(s)
    origin = {"idea": "an-idea", "strategy": "s", "name": "n", "version": 1, "close_ms": 1, "sha256": "0" * 64,
              "parts": [{"role": "setup"}]}
    _as_b(s, s.desk.prepare, "AVAX", {"kind": "market", "stop": "10", "target": "12", "origin": origin})
    q = _as_b(s, s.desk.asset_view, "AVAX")["state"]["figures"]["quote"]
    plan, why = _as_b(s, s.desk.entry_plan, "AVAX", q["id"])
    assert why == "" and plan["idea"] == "an-idea"
