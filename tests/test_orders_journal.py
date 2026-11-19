"""A SIGNED ACCOUNT'S JOURNAL, RECONCILED READ-ONLY (trading plan, lot L8; beta Mainnet mandate rev. 3 §4.3, §6.7).
Written before the module. Each entry the relay records (`orders.state`) is journaled in the same write; its fills —
Hyperliquid's own, kept once each by trade id — are found from its entry's fill until it is flat again; its net is
`testnet.net_result`'s, « to reconcile » while its funding is unread; the hourly pass reconciles a trade filled and closed
page closed with no action; it reads `info` only; one account's journal is never another's. The fills below are the
shapes relayed on Testnet (`57-beta-mainnet-cadrage/trading/reports/l2-flat-proof-20261118T103104.json`)."""
from __future__ import annotations

import ast
import json
import threading
import time
from pathlib import Path

from openinterests.orders import journal as J
from openinterests.orders import sequences as S
from openinterests.orders import state as ST
from openinterests.research.momentum_breakout import account_files

A, B = "0x" + "a1" * 20, "0x" + "b7" * 20
NET = "testnet"
OPEN_MS, CLOSE_MS = 1794997743320, 1794997788626              # the AVAX round trip relayed on Testnet, 2026-11-18
AT = OPEN_MS - 3_000                                           # « Place order » pressed
LATER = CLOSE_MS + 3_600_000


class Hyperliquid:
    """Hyperliquid's `info`, per account: its fills (`userFills` newest first, `userFillsByTime` from `startTime`) and
    its funding; every body kept; `down` every read fails, `funding_down` the funding's only."""

    def __init__(self):
        self.fills, self.funding, self.asked, self.down, self.funding_down = {}, {}, [], False, False

    def __call__(self, body):
        self.asked.append(body)
        if self.down:
            raise OSError("down")
        rows = sorted(self.fills.get(body["user"], []), key=lambda x: x["time"])
        if body["type"] == "userFills":
            return rows[::-1]
        if body["type"] == "userFillsByTime":
            return [x for x in rows if x["time"] >= body["startTime"]]
        if body["type"] == "userFunding":
            if self.funding_down:
                raise OSError("down")
            return [x for x in self.funding.get(body["user"], []) if x["time"] >= body["startTime"]]
        raise AssertionError(f"not a read of the journal: {body}")


def fill(coin, side, px, sz, start, t, tid, fee, cloid=None):
    return {"coin": coin, "px": px, "sz": sz, "side": side, "time": t, "startPosition": start, "oid": tid, "fee": fee,
            "tid": tid, "cloid": cloid, "feeToken": "USDC", "crossed": True, "hash": "0x" + "0" * 64}


def funding(coin, usdc, t):
    return {"time": t, "hash": "0x" + "0" * 64, "delta": {"type": "funding", "coin": coin, "usdc": usdc, "szi": "1.74"}}


def enter(root, account, coin="AVAX", *, at=AT, stop="7.0", long=True, gtc=False) -> str:
    """The relay's write of an entry ended placed (`relay._put`): its record kept while it lives — its entry's cloid."""
    st = ST.State(root, account, NET)
    seq = S.entry({"coin": coin, "long": long, "qty": "1.74", "limit": "7.2", "stop": stop, "target": "7.5",
                   "leverage": 5, **({"gtc": True} if gtc else {})}, at)
    assert st.begin(seq)
    rec = {"stop": stop, "target": "7.5", "at": at, "long": long, "risk": "0.35"} | (
        {"gtc": True, "cloids": seq["cloids"], "qty": "1.74", "limit": "7.2", "leverage": 5} if gtc else {})
    assert st.put(None, was=seq, opened=(coin, rec))
    return seq["cloids"]["entry"]


def close(root, account, coin="AVAX", now=CLOSE_MS):
    """« Close » or « Cancel » ended: the record forgotten (`relay._put`)."""
    st = ST.State(root, account, NET)
    seq = S.close(coin, now)
    assert st.begin(seq)
    assert st.put(None, was=seq, say=S.CLOSED, opened=(coin, None))


def round_trip(hl, account, cloid, coin="AVAX"):
    hl.fills.setdefault(account, []).extend([
        fill(coin, "B", "7.1399", "1.74", "0.0", OPEN_MS, 703117342338946, "0.00559", cloid),
        fill(coin, "A", "7.1323", "1.74", "1.74", CLOSE_MS, 428243494101692, "0.005584", "0x" + "37" * 16)])
    hl.funding.setdefault(account, []).extend([
        funding(coin, "-0.01", OPEN_MS + 1_000), funding("BTC", "-5", OPEN_MS + 2_000), funding(coin, "-9", LATER)])


def test_a_trade_filled_and_closed_page_closed_is_reconciled_by_the_hourly_pass_alone(tmp_path):
    hl = Hyperliquid()
    round_trip(hl, A, enter(tmp_path, A))                  # the stop or the Target filled at Hyperliquid, page closed
    stop = threading.Event()
    thread = J.hourly(tmp_path, NET, stop=stop, clock=lambda: LATER / 1000, read=hl)
    for _ in range(100):
        if J.trades(tmp_path, A, NET).get(f"AVAX@{AT}", {}).get("status") == J.RECONCILED:
            break
        time.sleep(0.05)
    stop.set()
    thread.join(5)
    got = J.trades(tmp_path, A, NET)[f"AVAX@{AT}"]
    #: BY HAND: gross 1.74 × (7.1323 − 7.1399) − fees 0.011174 = −0.024398 → −0.02; funding inside the trade −0.01 (the
    #: BTC row and the row after its exit left out); net −0.03; risk 1.74 × (7.1399 − 7.0) = 0.243426 → R −0.12
    assert {k: got[k] for k in ("status", "fees_usd", "funding_usd", "pnl_usd", "net_usd", "r_net", "entry_ms",
                                "exit_ms")} == {"status": "reconciled", "fees_usd": "0.0112", "funding_usd": "-0.01",
                                                "pnl_usd": "-0.02", "net_usd": "-0.03", "r_net": "-0.12",
                                                "entry_ms": OPEN_MS, "exit_ms": CLOSE_MS}
    assert got["tids"] == [428243494101692, 703117342338946]
    assert {b["type"] for b in hl.asked} <= set(J.READS) and {b["user"] for b in hl.asked} == {A}


def test_an_entry_closed_by_our_close_before_any_pass_is_still_journaled(tmp_path):
    hl = Hyperliquid()
    round_trip(hl, A, enter(tmp_path, A))
    close(tmp_path, A)                                     # its record gone from `opened` in the same minute
    relay_file = account_files.account_root(tmp_path, A, NET) / ST.FILE
    before = relay_file.read_bytes()
    assert J.reconcile(tmp_path, A, NET, now_ms=LATER, read=hl)[f"AVAX@{AT}"]["status"] == J.RECONCILED
    assert relay_file.read_bytes() == before               # the relay's state: read, never written


def test_a_limit_rests_unfilled_fills_in_two_parts_page_closed_and_a_cancelled_one_is_not_filled(tmp_path):
    hl = Hyperliquid()
    cloid = enter(tmp_path, A, gtc=True)
    assert J.reconcile(tmp_path, A, NET, now_ms=OPEN_MS, read=hl)[f"AVAX@{AT}"]["status"] == J.UNFILLED
    #: TWO PARTS IN ONE MILLISECOND, LISTED IN EITHER ORDER, then its stop: one trade, both parts
    hl.fills[A] = [fill("AVAX", "B", "7.2", "0.74", "1.0", OPEN_MS, 2, "0.002", cloid),
                   fill("AVAX", "B", "7.2", "1.0", "0.0", OPEN_MS, 1, "0.003", cloid)]
    got = J.reconcile(tmp_path, A, NET, now_ms=OPEN_MS + 120_000, read=hl)[f"AVAX@{AT}"]
    assert got["status"] == J.OPEN and got["tids"] == [1, 2]
    hl.fills[A].append(fill("AVAX", "A", "7.0", "1.74", "1.74", CLOSE_MS, 3, "0.005", None))
    assert J.reconcile(tmp_path, A, NET, now_ms=LATER, read=hl)[f"AVAX@{AT}"]["status"] == J.RECONCILED
    #: ANOTHER LIMIT, CANCELLED UNFILLED: « not filled » only on fills read after its record left
    at2 = LATER + 1_000
    enter(tmp_path, A, at=at2, gtc=True)
    assert J.reconcile(tmp_path, A, NET, now_ms=at2 + 1, read=hl)[f"AVAX@{at2}"]["status"] == J.UNFILLED
    close(tmp_path, A, now=at2 + 2)
    assert J.reconcile(tmp_path, A, NET, now_ms=at2 + 30_000, read=hl)[f"AVAX@{at2}"]["status"] == J.UNFILLED
    assert J.reconcile(tmp_path, A, NET, now_ms=at2 + 90_000, read=hl)[f"AVAX@{at2}"]["status"] == J.NOT_FILLED


def test_fills_in_one_millisecond_never_merge_two_trades_and_an_unserved_history_is_never_not_filled(tmp_path):
    """Codex adversarial review of ca5a0f84: fills ordered by where each starts, never by a sort; history unknown."""
    hl = Hyperliquid()
    enter(tmp_path, A), enter(tmp_path, A, at=AT + 1)
    path = account_files.account_root(tmp_path, A, NET) / ST.FILE      # two records with no cloid to name a fill
    doc = json.loads(path.read_text())
    doc["journal"] = {k: {f: v for f, v in r.items() if f != "cloid"} for k, r in doc["journal"].items()}
    path.write_text(json.dumps(doc))
    hl.fills[A] = [fill("AVAX", "B", "7.1", "1.74", "0.0", OPEN_MS, 3, "0.01"),
                   fill("AVAX", "B", "7.0", "1.74", "0.0", OPEN_MS, 1, "0.01"),
                   fill("AVAX", "A", "7.2", "1.74", "1.74", OPEN_MS, 4, "0.01"),
                   fill("AVAX", "A", "7.2", "1.74", "1.74", OPEN_MS, 2, "0.01")]
    got = J.reconcile(tmp_path, A, NET, now_ms=LATER, read=hl)
    for k in (f"AVAX@{AT}", f"AVAX@{AT + 1}"):
        #: TWO CLOSES ALIKE IN ONE MILLISECOND: each trade its own entry, never both, never a figure
        assert got[k]["status"] == J.TO_RECONCILE and len(got[k]["tids"]) == 1 and got[k]["missing"] == "ambiguous"
    #: Codex adversarial re-pass of ee9d5f6a: a fill that turns the position, two that could come next — never figures
    for n, (coin, end, xs) in enumerate((("BTC", "turned", [fill("BTC", "A", "110", "2", "1", OPEN_MS, 6, "0.1")]),
                                         ("ETH", "ambiguous", [fill("ETH", "A", "110", "0.5", "1", OPEN_MS, 7, "0.1"),
                                                               fill("ETH", "B", "110", "0.5", "0.5", OPEN_MS, 8, "0.1"),
                                                               fill("ETH", "A", "110", "1", "1", OPEN_MS, 9, "0.1")]))):
        hl.fills[A] += [fill(coin, "B", "100", "1", "0.0", OPEN_MS, 10 + n, "0.1", enter(tmp_path, A, coin))] + xs
        got = J.reconcile(tmp_path, A, NET, now_ms=LATER + 120_000 * (n + 1), read=hl)[f"{coin}@{AT}"]
        assert got["status"] == J.TO_RECONCILE and got["missing"] == end and "pnl_usd" not in got
    unserved = J._judge({"at": AT}, [], False, live=False, fresh=True, funding=None, complete_ms=AT + 1, now_ms=LATER)
    assert unserved["status"] == J.UNFILLED


def test_to_reconcile_while_an_event_is_missing_never_a_figure(tmp_path):
    hl = Hyperliquid()
    round_trip(hl, A, enter(tmp_path, A))
    #: HELD ACROSS AN HOUR OF FUNDING (`J.no_funding_hour`): its close an hour on, the funding of that hour paid
    held = CLOSE_MS + 3_000_000                              # before the row of the hour after (`LATER`)
    hl.fills[A][1]["time"] = held
    close(tmp_path, A)
    #: EVERY READ DOWN, ITS RECORD GONE: unknown — never « not filled », never flat
    hl.down = True
    assert J.reconcile(tmp_path, A, NET, now_ms=held + 1_000, read=hl)[f"AVAX@{AT}"]["status"] == J.UNFILLED
    hl.down, hl.funding_down = False, True
    got = J.reconcile(tmp_path, A, NET, now_ms=held + 61_000, read=hl)[f"AVAX@{AT}"]
    assert got["status"] == J.TO_RECONCILE and got["missing"] == "funding" and "net_usd" not in got
    assert got["fees_usd"] == "0.0112"                       # the fills' own figures known
    hl.funding_down = False
    #: AN EXIT TOO RECENT FOR ITS FUNDING TO BE READ PAST IT: still to reconcile
    got = J.reconcile(tmp_path, A, NET, now_ms=held + 122_000, read=hl)[f"AVAX@{AT}"]
    assert got["status"] == J.TO_RECONCILE and "net_usd" not in got
    assert J.reconcile(tmp_path, A, NET, now_ms=held + 3_600_000, read=hl)[f"AVAX@{AT}"]["net_usd"] == "-0.03"


#: THE S-A REHEARSAL'S AVAX TRADE (Testnet, 2026-11-19, 08:36 → 08:44 UTC), as `userFills` states it
S_A_AT, S_A_OPEN, S_A_CLOSE = 1795077361562, 1795077365813, 1795077843043


def test_a_trade_held_between_two_funding_hours_is_reconciled_at_once_its_funding_zero(tmp_path):
    """Scene S-A rehearsal, 2026-11-19: an AVAX trade of 08:36 → 08:44 UTC stayed « to reconcile », `missing: funding`,
    its R « — » in the Journal. Hyperliquid pays funding on the hour (its rows stamped tens of ms after it): no hour in
    the holding, its funding is zero, known — reconciled as soon as its close is read, the funding's read down or not
    yet past its exit."""
    hl = Hyperliquid()
    st = ST.State(tmp_path, A, NET)
    seq = S.entry({"coin": "AVAX", "long": True, "qty": "1.78", "limit": "7.11", "stop": "6.88", "target": "7.52",
                   "leverage": 10}, S_A_AT)
    assert st.begin(seq)
    assert st.put(None, was=seq, opened=("AVAX", {"stop": "6.88", "target": "7.52", "at": S_A_AT, "long": True,
                                                  "risk": "0.40"}))
    hl.fills[A] = [fill("AVAX", "B", "7.0936", "1.78", "0.0", S_A_OPEN, 937157113127292, "0.005681",
                        seq["cloids"]["entry"]),
                   fill("AVAX", "A", "7.0864", "1.78", "1.78", S_A_CLOSE, 228734976896991, "0.005676",
                        "0x9eb21d79c6b2f061fa79f670313e5be2")]
    hl.funding_down = True
    got = J.reconcile(tmp_path, A, NET, now_ms=S_A_CLOSE + 10_000, read=hl)[f"AVAX@{S_A_AT}"]
    #: BY HAND: gross 1.78 × (7.0864 − 7.0936) = −0.012816, fees 0.011357 → −0.024173 → −0.02; funding 0; net −0.02;
    #: risk 1.78 × (7.0936 − 6.88) = 0.380208 → 0.38; R −0.02 / 0.380208 = −0.053 → −0.05
    assert {k: got.get(k) for k in ("status", "missing", "fees_usd", "funding_usd", "pnl_usd", "net_usd", "risk_usd",
                                    "r_net")} == {"status": J.RECONCILED, "missing": None, "fees_usd": "0.0114",
                                                  "funding_usd": "0.00", "pnl_usd": "-0.02", "net_usd": "-0.02",
                                                  "risk_usd": "0.38", "r_net": "-0.05"}
    #: AN HOUR WITHIN, OR A MINUTE OF ONE ON EITHER SIDE: funding paid or may be — its read awaited
    assert not J.no_funding_hour(S_A_OPEN, S_A_OPEN // 3_600_000 * 3_600_000 + 3_600_000)
    assert not J.no_funding_hour(S_A_OPEN // 3_600_000 * 3_600_000 + 30_000, S_A_CLOSE)
    assert not J.no_funding_hour(S_A_OPEN, S_A_OPEN // 3_600_000 * 3_600_000 + 3_600_000 - 30_000)
    assert J.no_funding_hour(S_A_OPEN, S_A_CLOSE)


def test_idempotent_each_fill_once_by_its_trade_id(tmp_path):
    hl = Hyperliquid()
    round_trip(hl, A, enter(tmp_path, A))
    hl.fills[A] += [dict(hl.fills[A][0])]                    # a fill given twice
    J.reconcile(tmp_path, A, NET, now_ms=LATER, read=hl)
    path = account_files.account_root(tmp_path, A, NET) / J.FILE
    first = path.read_bytes()
    J.reconcile(tmp_path, A, NET, now_ms=LATER + 3_600_000, read=hl)
    assert path.read_bytes() == first and len(json.loads(first)["trades"][f"AVAX@{AT}"]["tids"]) == 2
    asked = len(hl.asked)
    J.reconcile(tmp_path, A, NET, now_ms=LATER + 7_200_000, read=hl)
    assert len(hl.asked) == asked                            # nothing left to reconcile: no read at all


def test_one_accounts_journal_is_never_read_nor_written_for_another(tmp_path):
    hl = Hyperliquid()
    round_trip(hl, A, enter(tmp_path, A))
    enter(tmp_path, B)
    hl.fills[B] = [fill("AVAX", "B", "7.5", "2.0", "0.0", OPEN_MS, 555000555, "0.01", "0x" + "99" * 16)]
    #: A PASS RUN WHILE ANOTHER ACCOUNT IS NAMED IN THIS THREAD writes each account's files under its own folder
    with account_files.account(B):
        J.run(tmp_path, NET, now_ms=LATER, read=hl)
    a, b = J.trades(tmp_path, A, NET)[f"AVAX@{AT}"], J.trades(tmp_path, B, NET)[f"AVAX@{AT}"]
    assert a["status"] == J.RECONCILED and a["tids"] == [428243494101692, 703117342338946]
    #: B'S ENTRY FILL CARRIES ANOTHER CLOID THAN ITS ORDER'S: never taken for its own
    assert b["status"] == J.UNFILLED and b.get("tids", []) == []
    kept = {who: "".join(p.read_text() for p in account_files.account_root(tmp_path, who, NET).rglob("*.json"))
            for who in (A, B)}
    assert "555000555" in kept[B] and "555000555" not in kept[A]
    assert "703117342338946" in kept[A] and "703117342338946" not in kept[B]
    assert B[2:] not in kept[A] and A[2:] not in kept[B]
    assert {b["user"] for b in hl.asked} == {A, B}


def test_a_hip3_trade_is_reconciled_with_its_own_funding(tmp_path):
    """LOT H3: a builder's market's funding is in the account's `userFunding`, named `dex:COIN` (read on Mainnet
    2026-11-19: `xyz:XYZ100`, `xyz:NVDA` rows beside `BTC`'s) — its trade reconciled as any, its funding its market's only:
    another dex's market of the same name (`abc:XYZ100`) and Hyperliquid's own never counted."""
    hl = Hyperliquid()
    round_trip(hl, A, enter(tmp_path, A, "xyz:XYZ100"), coin="xyz:XYZ100")
    hl.fills[A].append(fill("xyz:TSLA", "B", "300", "1", "0.0", OPEN_MS, 77, "0.1"))   # not ours: never attributed
    hl.funding[A] += [funding("abc:XYZ100", "-3", OPEN_MS + 3_000), funding("XYZ100", "-4", OPEN_MS + 4_000)]
    got = J.reconcile(tmp_path, A, NET, now_ms=LATER, read=hl)[f"xyz:XYZ100@{AT}"]
    assert {k: got[k] for k in ("status", "fees_usd", "funding_usd", "pnl_usd", "net_usd", "r_net")} == {
        "status": "reconciled", "fees_usd": "0.0112", "funding_usd": "-0.01", "pnl_usd": "-0.02", "net_usd": "-0.03",
        "r_net": "-0.12"} and "missing" not in got
    assert 77 not in got["tids"]


#: THE S-A REHEARSAL'S scpe:SHAU TRADE (Testnet, 2026-11-19, 08:51:25 → 08:52:43 UTC), as `userFills` states it
SHAU_AT, SHAU_OPEN, SHAU_CLOSE = 1795078281113, 1795078285233, 1795078363274


def test_a_hip3_close_read_after_its_open_closes_its_trade_on_the_next_minute_s_read(tmp_path):
    """Scene S-A rehearsal, 2026-11-19: `scpe:SHAU@1795078281113` stayed `open`, its tids the opening fill only, though
    `userFills` held its « Close Long » 0.0156 — the journal reads the account's fills once a minute by the clock it is
    given, from where it stopped (`account_history.account_fills`), and the local scene's clock stood still (the
    scene's instant, `scripts/wallet/serve_local.py`): never read again. On the real shapes: the open read, then the
    close, read the next minute — reconciled, no funding hour within (`no_funding_hour`)."""
    hl = Hyperliquid()
    st = ST.State(tmp_path, A, NET)
    seq = S.entry({"coin": "scpe:SHAU", "long": True, "qty": "0.0156", "limit": "803", "stop": "778", "target": "850",
                   "leverage": 10}, SHAU_AT)
    assert st.begin(seq)
    assert st.put(None, was=seq, opened=("scpe:SHAU", {"stop": "778", "target": "850", "at": SHAU_AT, "long": True,
                                                       "risk": "0.40"}))
    hl.fills[A] = [fill("scpe:SHAU", "B", "801.92", "0.0156", "0.0", SHAU_OPEN, 816857659170137, "0.001125",
                        seq["cloids"]["entry"])]
    key, t = f"scpe:SHAU@{SHAU_AT}", SHAU_OPEN + 2_000
    assert J.reconcile(tmp_path, A, NET, now_ms=t, read=hl)[key]["status"] == J.OPEN
    hl.fills[A].append(fill("scpe:SHAU", "A", "801.55", "0.0156", "0.0156", SHAU_CLOSE, 328206135628923, "0.001125",
                            "0x832280256d206c11d79645722eff9ede"))
    #: THE SAME INSTANT AGAIN (a clock standing still): the minute's read not due — the close unread, still open
    assert J.reconcile(tmp_path, A, NET, now_ms=t, read=hl)[key]["status"] == J.OPEN
    got = J.reconcile(tmp_path, A, NET, now_ms=SHAU_CLOSE + 60_000, read=hl)[key]
    #: BY HAND: gross 0.0156 × (801.55 − 801.92) = −0.005772, fees 0.00225 → 0.0022 (half to even), net of fees −0.008022 → −0.01; funding 0
    assert {k: got.get(k) for k in ("status", "tids", "fees_usd", "funding_usd", "pnl_usd", "exit_ms")} == {
        "status": J.RECONCILED, "tids": [328206135628923, 816857659170137], "fees_usd": "0.0022", "funding_usd": "0.00",
        "pnl_usd": "-0.01", "exit_ms": SHAU_CLOSE}


def test_the_journal_never_writes_to_hyperliquid():
    """Plan L8's proof: no import of what signs or sends, no `/exchange` in its source."""
    source = Path(J.__file__).read_text()
    names = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            names |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            names |= {node.module or ""} | {f"{node.module}.{a.name}" for a in node.names}
    banned = ("relay", "actions", "sequences", "signer", "hl_transport", "hyperliquid", "eth_account", "exchange")
    assert not [n for n in names if any(b in n.split(".") for b in banned)], names
    assert "exchange" not in source.lower()


def test_the_decisions_service_starts_the_hourly_pass_when_it_trades(tmp_path, monkeypatch):
    from tests.test_l4_service import Scene
    started = []
    monkeypatch.setattr(J, "hourly", lambda root, net, **_k: started.append((root, net)))
    scene = Scene(tmp_path)
    service = scene.demarrer()
    scene.double.fin = service.demander_l_arret
    service.web.trading = type("T", (), {"net": NET})()
    assert service.executer(signaux=()) == 0
    assert started == [(service._momentum, NET)]
