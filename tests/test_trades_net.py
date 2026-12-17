"""THE JOURNAL'S NET, TRADE BY TRADE — the swing product mandate, revision 4, lot 4: the fills Testnet gave, their
fees, and the funding Hyperliquid's `userFunding` says the account really paid between the first entry fill and the
last exit fill. Written before the change, on AAVE #3's real Testnet fills (in at 181.57, out at the stop at 177.82,
fees 0.041 + 0.040). Funding unread leaves the net unknown, never the gross; the reads are kept and not repeated."""
from __future__ import annotations

import json
from decimal import Decimal as D
from pathlib import Path

from openinterests.app import trades

DATA = Path(__file__).parent / "fixtures" / "momentum" / "web" / "data"
AAVE = json.loads((DATA / "mbs-AAVE-2026100308-2026100316.json").read_text())
FILLS = json.loads((DATA / "testnet-fills-AAVE.json").read_text())
KNOWN = {}
for x in FILLS:
    KNOWN.setdefault(x["oid"], []).append(x)

IN_MS, OUT_MS = 1791093878468, 1791148826000
ORDERS = [{"intent": "open", "oid": 61797978783}, {"intent": "protect", "oid": 61797981097}]


def row(t, usdc, coin="AAVE"):
    return {"time": t, "delta": {"type": "funding", "coin": coin, "usdc": usdc}}


def test_the_funding_is_read_page_by_page_once_and_kept(tmp_path):
    calls = []
    full = [row(1000 + i, "-0.001") for i in range(500)]
    #: the next page starts AT the last row's time, that row served again and kept once (history report S4)
    pages = {0: full, 1499: [full[-1], row(IN_MS + 3_600_000, "-0.02")]}

    def read(address, start_ms):
        calls.append(start_ms)
        return pages.get(start_ms, [])
    got = trades.funding(tmp_path, "0xabc", until_ms=OUT_MS, now_ms=OUT_MS + 1000, read=read)
    assert len(got) == 501 and calls == [0, 1499]
    assert trades.funding(tmp_path, "0xabc", until_ms=OUT_MS, now_ms=OUT_MS + 9000, read=read) == got
    assert calls == [0, 1499]


def test_an_unreadable_funding_is_unknown_never_zero(tmp_path):
    def broken(address, start_ms):
        raise OSError("down")
    assert trades.funding(tmp_path, "0xabc", until_ms=OUT_MS, now_ms=OUT_MS + 1000, read=broken) is None


def test_a_trade_closed_after_the_last_read_reads_on_from_where_it_stopped(tmp_path):
    calls = []

    def read(address, start_ms):
        calls.append(start_ms)
        return [row(IN_MS, "-0.01")] if start_ms == 0 else [row(OUT_MS, "-0.02")]
    trades.funding(tmp_path, "0xabc", until_ms=IN_MS, now_ms=IN_MS + 1000, read=read)
    got = trades.funding(tmp_path, "0xabc", until_ms=OUT_MS, now_ms=OUT_MS + 1000, read=read)
    #: read on from its newest row's UTC day (history report S4)
    assert calls == [0, IN_MS // 86_400_000 * 86_400_000] and [x["delta"]["usdc"] for x in got] == ["-0.01", "-0.02"]


def test_a_closed_trade_s_net_is_its_fills_less_fees_and_the_funding_inside_it(tmp_path):
    got = trades.net_of(dict(AAVE), ORDERS, KNOWN, [row(IN_MS + 3_600_000, "-0.05"), row(IN_MS - 1, "-9"),
                                                    row(IN_MS + 3_600_000, "-7", coin="ETH")])
    #: 0.5 × (177.82 − 181.57) = −1.875; fees −0.081; funding −0.05 → −2.006
    assert got["pnl_usd"] == D("-1.96") and got["funding_usd"] == D("-0.05") and got["net_usd"] == D("-2.01")
    risk = D("0.5") * (D("181.57") - D(AAVE["initial_stop"]))
    assert got["r_net"] == (D("-2.006") / risk).quantize(D("0.01"))


def test_a_closed_trade_without_its_funding_read_has_no_net(tmp_path):
    got = trades.net_of(dict(AAVE), ORDERS, KNOWN, None)
    assert got["net_usd"] is None and got["r_net"] is None and got["pnl_usd"] == D("-1.96")


def test_a_closed_trade_without_its_fills_has_no_net(tmp_path):
    got = trades.net_of(dict(AAVE), ORDERS, {}, [])
    assert got is None
