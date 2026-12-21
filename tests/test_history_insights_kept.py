"""THE HISTORY INSIGHTS ON VINCENT'S KEPT MAINNET DATA (epic history report, S1: HR-REQ-27, HR-REQ-28; OKR-1). His
account 0x2e50…6ba7's fills, funding and order history, read from Hyperliquid on 2026-12-16, and its product journal
(`journal.json`, read only from the Mainnet machine), kept in the private reviews repository — never in this public one
(`epic-history-report/kept/`). Skipped, with its reason, only where that clone is absent (CI); present but incomplete,
it fails."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from decimal import Decimal as D
from pathlib import Path

import pytest

from openinterests.account import insights as I
from openinterests.app import history_figures as hf

ACCOUNT = "0x2e50af7fca1a68c990c8292b3ef8155ec76c6ba7"
REVIEWS = Path.home() / ".cache" / "openinterests" / "reviews-repo"
KEPT = REVIEWS / "bmad" / "initiative-trading-agent" / "tickets" / "epic-history-report" / "kept"
#: THE JOURNAL'S CLOSES THE MATCH COVERS, UTC days included
FROM_MS = int(datetime(2026, 11, 25, tzinfo=timezone.utc).timestamp() * 1000)
TO_MS = int(datetime(2026, 12, 12, tzinfo=timezone.utc).timestamp() * 1000) - 1

pytestmark = pytest.mark.skipif(not REVIEWS.is_dir(), reason=f"the private reviews clone is absent ({REVIEWS}): "
                                                              "Vincent's kept Mainnet data is read on his Mac only")


def _kept(name: str):
    path = KEPT / f"{name}-{ACCOUNT}.json"
    assert path.is_file(), f"the reviews clone is present but {path.name} is missing from {KEPT}"
    return json.loads(path.read_text())


@pytest.fixture(scope="module")
def kept():
    fills, funding, orders = (_kept(n)["rows"] for n in ("fills", "funding", "historical-orders"))
    journal = _kept("journal")["trades"]
    assert fills and funding and orders and journal, "a kept read is empty"
    trades = I.trades_of(fills, funding)
    assert I.stops(trades, journal, orders), "both stop sources read"
    return {"fills": fills, "funding": funding, "journal": journal, "trades": trades}


def test_each_product_trade_has_the_journal_s_r_to_a_hundredth_and_they_sum_to_minus_3_57(kept):
    """HR-REQ-27: the 21 trades of the product closed 2026-11-25 to 2026-12-11, each matched on its market and its last
    exit fill, carry the journal's `r_net` within 0.01 R; their R, each rounded to 0.01, sum to −3.57 R."""
    records = [r for r in kept["journal"].values()
               if r.get("status") == "reconciled" and FROM_MS <= int(r["exit_ms"]) <= TO_MS]
    assert len(records) == 21
    mismatches, total = [], D(0)
    for r in sorted(records, key=lambda r: int(r["exit_ms"])):
        found = [t for t in kept["trades"] if t["coin"] == r["coin"] and t["closed_ms"] == int(r["exit_ms"])]
        got = found[0]["r"] if found else None
        if got is None or abs(got - D(r["r_net"])) > D("0.01"):
            mismatches.append((r["coin"], r["exit_ms"], r["r_net"], got, found and found[0]["stop_status"]))
            continue
        total += got
    assert not mismatches, f"trades whose R is not the journal's: {mismatches}"
    assert total == D("-3.57")


def test_each_product_trade_s_funding_is_the_journal_s_unless_a_day_s_row_was_shared(kept):
    """The funding each trade is given, against the journal's (`funding_usd`, read hourly when the trade ended): to the
    cent, but where Hyperliquid has since compacted a day the market was held by several positions into one row
    (`funding_shared`: split by the size held, each hour's payment no longer served)."""
    off = []
    for r in kept["journal"].values():
        if r.get("status") != "reconciled":
            continue
        [t] = [t for t in kept["trades"] if t["coin"] == r["coin"] and t["closed_ms"] == int(r["exit_ms"])]
        if abs(t["funding"] - D(r["funding_usd"])) >= D("0.005"):
            off.append((r["coin"], r["exit_ms"], r["funding_usd"], str(t["funding"]), t["funding_shared"]))
    #: ZEC of 2026-12-02/03 today: five ZEC positions on 2026-12-03
    assert all(shared for *_x, shared in off), f"funding not the journal's, no shared day to explain it: {off}"


def test_the_dollars_of_the_reads_are_the_trades_and_each_named_gap(kept):
    """HR-REQ-28, over the whole of the reads (the period 2026-11-25 to 2026-12-11 within): Σ closedPnl − Σ fee + Σ
    funding — Hyperliquid's own Trades, Fees and Funding — equal the trades' nets plus the positions cut at the start,
    those still open, spot, and the funding outside every trade, to the cent. The funding's part holds by construction
    (outside = all − the trades'); what each trade is given is checked against the journal above."""
    fills, rows, trades = kept["fills"], kept["funding"], kept["trades"]
    read = sum((D(x["closedPnl"]) - D(x["fee"]) for x in fills), D(0)) \
        + sum((D(e["delta"]["usdc"]) for e in rows if e["delta"].get("type", "funding") == "funding"), D(0))
    gaps = hf.left_out(fills)
    named = {"trades": sum((t["net_usd"] for t in trades), D(0)),
             "cut": sum(gaps["cut"].values(), D(0)), "open": sum(gaps["open"].values(), D(0)), "spot": gaps["spot"],
             "funding outside trades": sum((D(e["delta"]["usdc"]) for e in rows), D(0))
             - sum((t["funding"] for t in trades), D(0))}
    residual = read - sum(named.values(), D(0))
    assert abs(residual) < D("0.01"), (read, {k: str(v.quantize(D("0.000001"))) for k, v in named.items()}, residual)
    #: THE FILLS ALONE: every closedPnl and fee in a trade, a cut, an open position or spot — none lost, none twice
    fills_only = sum((D(x["closedPnl"]) - D(x["fee"]) for x in fills), D(0))
    assert abs(fills_only - sum((t["net"] for t in trades), D(0)) - named["cut"] - named["open"] - named["spot"]) \
        < D("0.01")


# -- S2: the profiles read at each trade's date, on his kept market data -----------------------------------------------
#: `candles-<account>.json`: his markets' closed Daily and 4h candles, the hourly candles inside his losing trades and
#: each entry hour's funding rate, read once from Hyperliquid's public `info` by `account.context.read` itself (public
#: market data, 2026-12-16), with Hyperliquid's own asset types of his markets (`perpCategories`, what the pass reads
#: from the capture)

@pytest.fixture(scope="module")
def tagged(kept):
    from openinterests.account import context as C
    doc = _kept("candles")
    got = {"store": {k: doc[k] for k in ("candles", "hours", "funding")}, "missing": {}}
    return {"doc": doc, "got": got,
            "values": C.tag(kept["trades"], got, now_ms=doc["now_ms"], categories=doc["categories"])}


def test_every_kept_trade_is_tagged_from_data_before_its_first_fill_only(kept, tagged):
    """HR-REQ-30: each trade's values, given only the candles closed before its first fill and its entry hour's funding,
    are the values the whole store gives — nothing after a first fill moves a value; every dimension read where its
    data reaches (the size from his sixth trade on)."""
    from openinterests.account import context as C
    doc, trades = tagged["doc"], kept["trades"]
    for t in trades:
        at = t["opened_ms"]
        cut = {"candles": {}, "hours": {}, "funding": {}}
        for coin, ivs in doc["candles"].items():
            for iv, k in ivs.items():
                step = C.STEP[iv]
                closed_by = at if iv == "1d" else at // C.H * C.H
                cut["candles"].setdefault(coin, {})[iv] = dict(k, rows=[r for r in k["rows"] if r[0] + step <= closed_by],
                                                               to_ms=at)
        hour = str(at // C.H * C.H)
        cut["funding"][t["coin"]] = {hour: doc["funding"][t["coin"]][hour]}
        alone = C.tag(trades, {"store": cut, "missing": {}}, now_ms=doc["now_ms"], categories=doc["categories"])
        assert alone[C.key(t)]["values"] == tagged["values"][C.key(t)]["values"], C.key(t)
    read = {d: sum(1 for v in tagged["values"].values() if v["values"][d] is not None) for d in tagged["values"][
        C.key(trades[0])]["values"]}
    assert read["size"] == len(trades) - 5 and all(n == len(trades) for d, n in read.items() if d != "size"), read


def test_the_kept_account_s_lists_follow_the_rules_and_count_the_groupings_tried(kept, tagged):
    """HR-REQ-38 to HR-REQ-53, HR-REQ-57, HR-REQ-82 to HR-REQ-86 on his 30 trades: every name built from the table's short
    names; from 2 trades, never more than half of the account, alone or as a pair's term; costs below zero, pays above;
    no two kept profiles nested, near duplicates or sibling pairs; ranked by sample then dollars; the marks of an
    account of 10 trades or more; the groupings tried every profile of one or two values holding a trade."""
    import itertools
    from openinterests.account import context as C, profiles as P
    trades = kept["trades"]
    rows = [{"key": C.key(t), "values": tagged["values"][C.key(t)]["values"], "net": t["net_usd"],
             "closed_ms": t["closed_ms"], "r": t["r"] if t["stop_status"] == I.STOP_KNOWN else None} for t in trades]
    rep = P.report(rows)
    n = len(trades)
    assert n >= 10 and rep["costs"] and rep["pays"]
    tried = set()
    for r in rows:
        vals = sorted((d, v) for d, v in r["values"].items() if v is not None)
        tried |= {(v,) for v in vals} | set(itertools.combinations(vals, 2))
    assert rep["tried"] == len(tried)
    big = {(d, v) for d, v in {x for k in tried for x in k}
           if sum(1 for r in rows if r["values"].get(d) == v) * 2 > n}
    for sign, lst in ((-1, rep["costs"]), (1, rep["pays"])):
        assert [p["dollars"] * sign > 0 for p in lst] == [True] * len(lst)
        assert [(p["n"] < 10, -abs(p["dollars"])) for p in lst] == sorted((p["n"] < 10, -abs(p["dollars"])) for p in lst)
        for p in lst:
            assert p["name"] == P.name(p["values"]) and all(w for w in p["name"].split(" · "))
            assert 2 <= p["n"] <= n // 2 and not ({tuple(v) for v in p["key"]} & big and len(p["key"]) == 2)
            assert p["mark"] is None if p["n"] < 10 else p["mark"] in ("steady", "mixed") or "from one trade" in p["mark"]
            assert (p["r"] is not None) == rep["r_shown"]
        for p, q in itertools.combinations(lst, 2):
            a, b = {tuple(v) for v in p["key"]}, {tuple(v) for v in q["key"]}
            assert not (a <= b or b <= a) and not (len(a) == len(b) == 2 and a & b)
            assert len(set(p["trades"]) & set(q["trades"])) * 2 <= max(p["n"], q["n"])


# -- S3: his record drawn as « Your trades » and the Trade journal's filters, without a browser (the browser lane of the
# full proof refuses a skip, and its CI has no reviews clone) ----------------------------------------------------------

def vincent_record() -> dict:
    """HIS RECORD AS THE PASS WRITES IT, FROM HIS KEPT READS: S1's trades and results, S2's profiles and 1 % read from
    the kept candles (`account.context.tag`, `one_percent`, `profiles.report`)."""
    from openinterests.account import context as C, profiles as P
    fills, funding, orders = (_kept(n)["rows"] for n in ("fills", "funding", "historical-orders"))
    trades = I.trades_of(fills, funding)
    r_read = I.stops(trades, _kept("journal")["trades"], orders)
    doc = _kept("candles")
    got = {"store": {k: doc[k] for k in ("candles", "hours", "funding")}, "missing": {}}
    tagged = C.tag(trades, got, now_ms=doc["now_ms"], categories=doc["categories"])
    rows = [{"key": C.key(t), "values": tagged[C.key(t)]["values"], "net": t["net_usd"], "closed_ms": t["closed_ms"],
             "r": t["r"] if t.get("stop_status") == I.STOP_KNOWN else None}
            for t in sorted(trades, key=lambda t: t["closed_ms"])]
    rep = P.report(rows, r_read=r_read)
    gone = C.one_percent(trades, got, now_ms=doc["now_ms"])

    def k(p):
        return dict(p, dollars=str(p["dollars"].quantize(D("0.01"))), r=None if p["r"] is None else str(p["r"]))
    rec = {"last": {"status": I.COMPLETE, "results": I._results(trades, r_read, doc["now_ms"], None)},
           "trades": I.kept_trades(trades),
           "profiles": {"tried": rep["tried"], "r_shown": rep["r_shown"], "costs": [k(p) for p in rep["costs"]],
                        "pays": [k(p) for p in rep["pays"]],
                        "per_trade": {key: dict(v, names=P.names(v["values"]), two=P.two(v["values"]))
                                      for key, v in tagged.items()},
                        "one_percent": dict(gone, dollars=str(gone["dollars"]))}}
    return json.loads(json.dumps(rec, default=str))


def test_the_kept_account_s_block_and_each_filter_open_on_journal_rows_that_exist(kept):
    import re

    from openinterests.app import portfolio_page as pf, your_trades as Y
    rec = vincent_record()
    now = max(t["closed_ms"] for t in rec["trades"]) + 2 * 3_600_000
    got = Y.block(rec, now_ms=now)
    account = [t for t in re.findall(r'<a class="mdc itile" href="[^"]*" data-t="([^"]+)">', got) if t in ("month", "all")]
    assert account[-1] == "all"                     # « All trades » last of the account's tiles
    assert got.index(">What costs") < got.index(">What pays")
    assert not re.search(r"≈|≤|not read|Not available", got)
    #: EVERY FILTER OPENS ON ROWS THE JOURNAL HOLDS: the journal's rows are `netted` over the same kept reads
    rows = {pf.trade_href(t) for t in hf.netted(kept["fills"], kept["funding"])}
    filters = Y.filters(rec, now_ms=now)
    listed = rec["profiles"]["costs"] + rec["profiles"]["pays"]
    assert listed and all(Y.profile_id(p) in filters for p in listed)
    for ident, f in filters.items():
        assert f["hrefs"] and set(f["hrefs"]) <= rows, ident
        #: A PROFILE'S CHIP IN ROUND 9'S WORDS (value measure 2.2: « XRP (10) »), the others as served
        n = len(f["hrefs"])
        assert f["chip"].endswith(f" ({n})" if ident.startswith("p-") else f" · {n}"), ident


# -- The value measure (epic value measure, S1): his month ends, on a controlled clock ------------------------------

@pytest.fixture(scope="module")
def month_ends(kept, tagged, tmp_path_factory):
    """His month ends to 1 January 2027 from his kept trades and their profiles' rows, as a complete pass computes
    them (`month_ends.update`), in an account folder of a fresh root."""
    from openinterests.account import context as C, files as af, month_ends as M
    rows = [{"key": C.key(t), "values": tagged["values"][C.key(t)]["values"], "net": t["net_usd"],
             "closed_ms": t["closed_ms"], "r": t["r"] if t["stop_status"] == I.STOP_KNOWN else None}
            for t in sorted(kept["trades"], key=lambda t: t["closed_ms"])]
    root = tmp_path_factory.mktemp("month-ends")
    now = int(datetime(2027, 1, 1, 0, 5, tzinfo=timezone.utc).timestamp() * 1000)
    with af.account(ACCOUNT):
        said = M.update(root, "mainnet", kept["trades"], rows=rows, complete_from_ms=None, now_ms=now)
        return {"said": said, "months": M.load(root, "mainnet")["months"]}


def test_each_of_his_month_ends_is_last_30_on_the_trades_closed_before_it(kept, month_ends):
    """VM-REQ-48, VM-REQ-02, VM-REQ-03 (AD-23): each month end's R and dollar sums are the history insights' own
    `last_30` on the trades closed before it."""
    assert list(month_ends["months"]) == ["2026-09", "2026-10", "2026-11", "2026-12"]
    for month, entry in month_ends["months"].items():
        want = I._kept(I.last_30([t for t in kept["trades"] if t["closed_ms"] < entry["end_ms"]]))
        res = entry["current"]
        assert (res["dollars"]["dollars"], res["dollars"]["trades"], res["r"]["r"], res["r"]["trades"]) == (
            want["dollars"], want["trades"], want["r"], want["r_trades"]), month
    dec = month_ends["months"]["2026-12"]["current"]
    assert (dec["dollars"]["dollars"], dec["r"]["r"], dec["r"]["trades"]) == ("-17.87", "-5.19", 28)
    assert dec["flags_status"] == "complete"


def test_his_month_end_of_1_december_holds_5_trades_4_with_an_r_no_error_no_band(month_ends):
    """VM-REQ-04, VM-REQ-11, VM-REQ-14: fewer than 30, all of them with their number; under 10 R trades, no standard
    error, no SQN, no band."""
    res = month_ends["months"]["2026-11"]["current"]
    assert (res["dollars"]["trades"], res["r"]["trades"], res["r"]["r"]) == (5, 4, "0.25")
    assert (res["se"], res["sqn"], res["band"], res["shows_r"]) == (None, None, None, False)


def test_his_five_zec_trades_sharing_a_day_row_are_counted_with_their_r_bound(month_ends):
    """VM-REQ-44 (AD-29): the 5 ZEC trades of 2026-12-03 whose funding is a share of a day row, counted in the 1 January
    2027 month end's windows with their summed R bound, at most 0.01 R."""
    res = month_ends["months"]["2026-12"]["current"]
    assert res["r"]["funding_shared"] == 5 and res["dollars"]["funding_shared"] == 5
    assert D(0) < D(res["r"]["funding_r_bound"]) <= D("0.01")
    print(f"\nhis month ends: {month_ends['said']}")
