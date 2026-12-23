"""THE STORE OF EXACT HYPERLIQUID POSITIONS (study 102-oi-levels, slice 1): the sweep's re-read, the order of reads,
the coverage arithmetic, the budget's bound, the states (never « none » on missing data), no address in what leaves
the collecting machine, and a replay of a recorded stream sample (public data, the accounts' addresses replaced)."""
from __future__ import annotations

import gzip
import json
import time
from pathlib import Path

import pytest

from openinterests.market import oi_levels as L
from openinterests.market import positions as P

FIXTURE = Path(__file__).parent / "fixtures" / "oi_levels" / "stream_sample.json.gz"
A, B, C = "0x" + "a" * 40, "0x" + "b" * 40, "0x" + "c" * 40
T0 = 1_797_868_000_000


def state(*positions, value=None):
    """A `clearinghouseState` answer: `(coin, szi, entry, liq)` each."""
    return {"assetPositions": [{"position": {"coin": c, "szi": str(s), "entryPx": str(e),
                                             "liquidationPx": None if q is None else str(q),
                                             "positionValue": str(abs(s) * e if value is None else value)}}
                               for c, s, e, q in positions]}


def trade(coin, px, sz, buyer, seller):
    return {"coin": coin, "side": "B", "px": str(px), "sz": str(sz), "time": T0, "users": [buyer, seller]}


# -- the sweep ------------------------------------------------------------------------------------------------------------

def test_a_re_read_replaces_the_positions_and_an_account_below_10k_is_no_longer_followed():
    s = P.Store(["BTC"])
    s.applied(A, {"": state(("BTC", 1.0, 50_000.0, 40_000.0), ("ETH", -10.0, 3_000.0, 3_500.0))}, T0)
    assert s.accounts[A]["pos"] == {"BTC": [1.0, 50_000.0, 40_000.0], "ETH": [-10.0, 3_000.0, 3_500.0]}
    assert s.accounts[A]["size"] == 80_000
    s.applied(A, {"": state(("BTC", -2.0, 51_000.0, 60_000.0))}, T0 + P.H)
    assert s.accounts[A]["pos"] == {"BTC": [-2.0, 51_000.0, 60_000.0]} and s.accounts[A]["read_ms"] == T0 + P.H
    s.applied(A, {"": state(("BTC", 0.1, 50_000.0, 1.0))}, T0 + 2 * P.H)       # $5K left: dropped
    assert A not in s.accounts


@pytest.mark.parametrize("size, wait", [(5_000_000, P.H), (300_000, 8 * P.H), (20_000, 48 * P.H), (9_000, None)])
def test_each_account_waits_by_its_dollars(size, wait):
    assert P.every(size) == wait


def test_the_seed_then_the_stream_s_large_traders_then_the_account_most_past_its_turn():
    s = P.Store(["BTC", "xyz:GOLD"])
    s.applied(A, {"": state(("BTC", 100.0, 50_000.0, 40_000.0))}, T0)                    # $5M: every hour
    s.applied(B, {"": state(("BTC", 1.0, 50_000.0, 40_000.0))}, T0)                      # $50K: every 48 hours
    s.add_seed([[C, ["xyz"]]])
    s.trade(trade("xyz:GOLD", 4_000.0, 5.0, "0x" + "d" * 40, "0x" + "e" * 40))          # $20K: both candidates
    s.trade(trade("BTC", 50_000.0, 0.001, "0x" + "f" * 40, B))                           # $50: none
    assert s.next_read(T0 + 60_000) == (C, ["", "xyz"], "seed")
    s.applied(C, {"": state(), "xyz": state()}, T0 + 60_000)                             # flat: not followed
    assert set(s.candidates) == {"0x" + "d" * 40, "0x" + "e" * 40}
    assert s.next_read(T0 + 60_000) == ("0x" + "d" * 40, ["", "xyz"], "new")
    s.candidates.clear()
    assert s.next_read(T0 + 120_000) is None                                             # no turn has come
    assert s.next_read(T0 + P.H + 120_000) == (A, [""], "turn")


def test_a_late_account_of_the_first_tier_comes_before_the_stream_s_candidates_until_read_or_failed():
    """RELECTEUR OF #1808: candidates named faster than the budget reads them held the $1M accounts past their hour.
    ADVERSARIAL DELTA REVIEW: given again until read (a candidate never takes the tokens it waits for); one that failed
    waits RETRY_MS; a seed failing SEED_TRIES times leaves the seed."""
    s = P.Store(["BTC"])
    s.applied(A, {"": state(("BTC", 100.0, 50_000.0, 40_000.0))}, T0)
    s.applied(B, {"": state(("BTC", 100.0, 50_000.0, 40_000.0))}, T0)
    s.candidates = {C: [20_000.0, [""]]}
    now = T0 + P.H
    assert s.next_read(now) == s.next_read(now) == (A, [""], "turn")      # its tokens short: asked again, never skipped
    s.failed(A, now)
    assert s.next_read(now)[0] == B
    s.failed(B, now)
    assert s.next_read(now) == (C, [""], "new")
    assert s.next_read(now + P.RETRY_MS)[0] == A
    D = "0x" + "d" * 40
    s.add_seed([[D, []]])
    for _ in range(P.SEED_TRIES):
        assert s.next_read(now)[0] == D
        s.failed(D, now)
    assert not s.seed


def test_each_market_is_dated_by_its_own_positions_reads_never_by_their_publication():
    """BOTH ADVERSARIAL PASSES OF #1808: dated by the publication, positions three days old or reads stopped were
    « read »; dated by the first tier alone, the accounts under $1M were. A market's document is current while at most
    5 % of its dollars are past their turn."""
    ctx = {"BTC": (100.0, 50_000.0)}                                                     # $5M, both sides summed
    D = "0x" + "d" * 40
    s = P.Store(["BTC"])
    s.applied(A, {"": state(("BTC", 100.0, 50_000.0, 40_000.0))}, T0)                    # $5M: every hour
    s.applied(B, {"": state(("BTC", 10.0, 50_000.0, 40_000.0))}, T0)                     # $500K: every 8 hours
    s.applied(D, {"": state(("BTC", 0.5, 50_000.0, 40_000.0))}, T0)                      # $25K: every 48 hours

    def said(store, now):
        return L.nearest(L.summary_line(store.docs(now, ctx)["BTC"]), "long_liq", now)

    assert said(s, T0 + 60_000) not in (L.STALE, L.NOT_READ)
    assert said(s, T0 + P.H + L.NOT_READ_MS + 1) == L.NOT_READ                          # the reads stopped
    later = T0 + 8 * P.H + L.NOT_READ_MS + 1
    s.applied(A, {"": state(("BTC", 100.0, 50_000.0, 40_000.0))}, later)
    assert said(s, later) == L.NOT_READ                                                  # B, 9 % of it, late
    s.applied(B, {"": state(("BTC", 10.0, 50_000.0, 40_000.0))}, later)
    assert said(s, later) not in (L.STALE, L.NOT_READ)
    assert said(s, T0 + 48 * P.H + 1_000) == L.NOT_READ                                  # A late again: an hour on
    s.applied(A, {"": state(("BTC", 100.0, 50_000.0, 40_000.0))}, T0 + 48 * P.H)
    s.applied(B, {"": state(("BTC", 10.0, 50_000.0, 40_000.0))}, T0 + 48 * P.H)
    assert said(s, T0 + 48 * P.H + 1_000) not in (L.STALE, L.NOT_READ)                  # D late, under 5 %: current
    again = P.Store(["BTC"], json.loads(json.dumps(s.to_doc())))                         # a restart, three days on
    restart = T0 + 5 * P.DAY_MS
    assert said(again, restart) == L.NOT_READ
    again.applied(A, {"": state(("BTC", 100.0, 50_000.0, 40_000.0))}, restart)
    assert said(again, restart) == L.NOT_READ                                            # the first tier is not enough
    again.applied(B, {"": state(("BTC", 10.0, 50_000.0, 40_000.0))}, restart)
    assert said(again, restart) not in (L.STALE, L.NOT_READ)
    lost = P.Store(["BTC"])                                                              # a store lost, rebuilt
    lost.applied(B, {"": state(("BTC", 10.0, 50_000.0, 40_000.0))}, restart)
    assert said(lost, restart) == L.NOT_READ                                             # 10 % of the open interest


def test_hyperliquid_away_at_the_start_is_asked_again_and_an_answer_not_understood_is_no_read(tmp_path):
    """BOTH REVIEWS OF #1808: raised at its start, five starts in a minute left the unit failed for good; a SIGTERM
    meanwhile ends the start cleanly; an error object is never « flat »."""
    clock, slept, calls = [1_800_000_000.0], [], []

    def post(body):
        calls.append(body["type"])
        if body["type"] == "perpDexs" and calls.count("perpDexs") < 3:
            raise OSError("away")
        if body["type"] == "metaAndAssetCtxs" and calls.count("metaAndAssetCtxs") < 2:
            return ["not the markets", []]
        if body["type"] == "clearinghouseState":
            return {"error": "rate limited"}
        return _ctx_post(body)

    def sleep(s):
        slept.append(s)
        clock[0] += s

    class Pacer:
        def admit(self, w):
            return True

    c = P.Collector(tmp_path, pacer=Pacer(), post=post, clock=lambda: clock[0], sleep=sleep, connect=lambda: None)
    assert c.coins == ["BTC"] and sum(slept) >= 3 * 60
    c.store.add_seed([[A, []]])
    c._read_one()
    assert c.reads == {"ok": 0, "failed": 1} and A not in c.store.accounts
    with pytest.raises(SystemExit) as stopped:
        P.Collector(tmp_path, pacer=Pacer(), post=lambda body: (_ for _ in ()).throw(OSError("away")),
                    clock=lambda: clock[0], sleep=sleep, connect=lambda: None, stopping=lambda: True)
    assert stopped.value.code == 0


def test_a_followed_account_trading_on_a_new_dex_has_it_read_at_its_next_turn():
    s = P.Store(["xyz:GOLD"])
    s.applied(A, {"": state(("BTC", 100.0, 50_000.0, 40_000.0))}, T0)
    s.trade(trade("xyz:GOLD", 4_000.0, 1.0, A, B))
    assert s.next_read(T0 + 2 * P.H) == (A, ["", "xyz"], "turn")


# -- the budget ---------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("rate", [P.RATE, P.SEED_RATE])
def test_the_budget_never_spends_more_than_its_rate_and_burst_over_an_hour(rate):
    b = P.Budget(rate, P.BURST, 0.0)
    spent, t = 0, 0.0
    while t < 3600:
        while b.take(P.STATE_WEIGHT, t):
            spent += P.STATE_WEIGHT
        t += 0.25
    assert rate * 60 - P.STATE_WEIGHT <= spent <= rate * 60 + P.BURST


def _ctx_post(body):
    if body["type"] == "metaAndAssetCtxs":
        return [{"universe": [{"name": "BTC"}]}, [{"openInterest": "20", "markPx": "50000", "dayNtlVlm": "1"}]]
    if body["type"] == "perpDexs":
        return [None]
    return state(("BTC", 1.0, 50_000.0, 40_000.0))


def test_the_collector_reads_through_the_bucket_and_the_shared_minute_and_gives_way_to_a_signed_page(tmp_path):
    """The collector's own loop, without its stream: an hour of turns spends at most RATE × 60 + BURST, each spend
    also admitted by the machine's shared minute; a refusal there reads nothing; a signed page open reads nothing."""
    clock = [1_800_000_000.0]
    asked = []

    class Pacer:
        refuse = False

        def admit(self, w):
            asked.append(w)
            return not self.refuse

    pacer, open_page = Pacer(), []
    c = P.Collector(tmp_path, pacer=pacer, post=_ctx_post, clock=lambda: clock[0], sleep=lambda s: None,
                    connect=lambda: None, present=lambda: bool(open_page))
    assert c.coins == ["BTC"]
    c.store.candidates = {"0x%040x" % i: [20_000.0, [""]] for i in range(10_000)}
    start = sum(asked)
    for _ in range(3600 * 4):
        clock[0] += 0.25
        c._read_one()
    spent = sum(asked) - start
    assert P.RATE * 55 < spent <= P.RATE * 60 + P.BURST
    pacer.refuse, before = True, c.reads["ok"]
    for _ in range(400):
        clock[0] += 0.25
        c._read_one()
    assert c.reads["ok"] == before
    pacer.refuse, open_page[:] = False, [1]
    n = len(asked)
    for _ in range(400):
        clock[0] += 0.25
        c._read_one()
    assert len(asked) == n


def test_the_collector_runs_on_hl_flow_s_one_connection_and_its_trades_name_the_accounts(tmp_path):
    """The whole loop on a stand-in connection: `hl_flow`'s subscription and status, the store's candidates from the
    trades' `users`, one read between two turns of the stream, the files written, the state saved at the end."""
    clock = [1_800_000_000.0]

    class Conn:
        sent, queue = [], [{"channel": "trades", "data": [trade("BTC", 50_000.0, 1.0, A, B)]}]

        def subscribe_to(self, sub):
            self.sent.append(sub)

        def ping(self):
            pass

        def recv(self, timeout):
            clock[0] += 0.5
            return self.queue.pop(0) if self.queue else None

        def _ready(self, timeout):
            return bool(self.queue)

        def close(self):
            pass

    class Pacer:
        def admit(self, w):
            return True

    def sleep(s):
        clock[0] += s

    conn = Conn()
    c = P.Collector(tmp_path, pacer=Pacer(), post=_ctx_post, clock=lambda: clock[0], sleep=sleep,
                    connect=lambda: conn)
    c.run(stop=lambda: clock[0] > 1_800_000_060.0)
    assert conn.sent and all(s == {"type": "trades", "coin": "BTC"} for s in conn.sent)      # again at each reconnection
    assert A in c.store.accounts and B in c.store.accounts and c.reads["ok"] == 2
    assert (tmp_path / "markets-ws" / "hl-flow-status.json").exists() and (tmp_path / "status.json").exists()
    assert (tmp_path / "public" / "oi-levels" / "BTC.json").exists()
    assert A in gzip.decompress((tmp_path / "state.json.gz").read_bytes()).decode()


# -- the documents: coverage, states, no address ------------------------------------------------------------------------

def test_the_coverage_is_the_dollars_read_over_both_sides_of_the_open_interest():
    #: HYPERLIQUID'S `openInterest` IS BOTH SIDES SUMMED: every position of a market read covers all of it, never half
    whole = L.aggregate("BTC", [(2.0, 100.0, 80.0, T0), (-2.0, 101.0, 130.0, T0)], mark=100.0, oi=4.0, now_ms=T0)
    assert whole["coverage"]["share"] == 1.0 and L.state(whole, T0)[0] != L.NOT_READ
    positions = [(2.0, 100.0, 80.0, T0), (-1.0, 102.0, None, T0 + 5), (-1.0, 101.0, 130.0, T0 + 9)]
    d = L.aggregate("BTC", positions, mark=100.0, oi=20.0, now_ms=T0 + 60_000)
    cov = d["coverage"]
    assert cov["oi_usd"] == 2_000 and cov["held_usd"] == 400 and cov["share"] == 0.2
    assert (cov["long_usd"], cov["short_usd"], cov["no_liq_usd"], cov["no_liq_accounts"], cov["accounts"]) == \
        (200, 200, 100, 1, 3)
    assert (cov["read_from_ms"], cov["read_to_ms"]) == (T0, T0 + 9)
    assert sum(r[2] + r[3] for r in d["entries"]) == 400 and sum(r[4] for r in d["entries"]) == 3
    assert [r[2:] for r in d["long_liq"]] == [[200, 1]] and d["long_liq"][0][0] <= 80.0 < d["long_liq"][0][1]
    assert [r[2:] for r in d["short_liq"]] == [[100, 1]]
    line = L.summary_line(d)
    assert line["long_liq"]["usd"] == 200 and line["long_liq"]["distance_pct"] < 0
    assert line["short_liq"]["usd"] == 100 and line["short_liq"]["distance_pct"] > 0
    assert line["largest_entry"]["usd"] == 200 and line["floor_usd"] == 20 and line["share"] == 0.2


def test_an_unread_open_interest_says_no_share_and_judges_clusters_on_the_dollars_read():
    d = L.aggregate("BTC", [(2.0, 100.0, 80.0, T0)], mark=100.0, oi=None, now_ms=T0)
    assert d["coverage"]["share"] is None and d["coverage"]["oi_usd"] is None
    assert L.summary_line(d)["floor_usd"] == 2


def test_a_stale_or_missing_document_is_never_none_for_a_consumer():
    line = L.summary_line(L.aggregate("BTC", [(2.0, 100.0, None, T0)], mark=100.0, oi=1.5, now_ms=T0))
    assert line["long_liq"] is None and line["share"] > L.MIN_SHARE
    assert L.nearest(line, "long_liq", T0 + 60_000) == "none"
    assert L.nearest(line, "long_liq", T0 + L.READ_MS + 1) == L.STALE
    assert L.nearest(line, "long_liq", T0 + L.NOT_READ_MS + 1) == L.NOT_READ
    assert L.nearest(None, "long_liq", T0) == L.NOT_READ
    assert L.nearest({"coin": "BTC"}, "short_liq", T0) == L.NOT_READ
    #: A FEW ACCOUNTS OF A LARGE MARKET, OR ITS OPEN INTEREST UNREAD (adversarial delta review): never « none »
    for oi in (10.0, None):
        thin = L.summary_line(L.aggregate("BTC", [(2.0, 100.0, None, T0)], mark=100.0, oi=oi, now_ms=T0))
        assert L.nearest(thin, "long_liq", T0) == L.NOT_READ


def test_nothing_public_may_carry_an_address():
    s = P.Store(["BTC"])
    s.applied(A, {"": state(("BTC", 1.0, 50_000.0, 40_000.0))}, T0)
    docs = s.docs(T0 + 1_000, {"BTC": (5.0, 50_000.0)})
    assert not L.ADDRESS.search(json.dumps(docs)) and L.public(docs) is docs
    with pytest.raises(ValueError):
        L.public({"docs": {"BTC": {"note": f"held by {A}"}}})
    with pytest.raises(ValueError):
        L.public({A: 1})


def test_the_collector_publishes_aggregates_only_keeps_the_addresses_private_and_180_days_of_hours(tmp_path):
    clock = [1_800_000_000.0]

    class Pacer:
        def admit(self, w):
            return True

    c = P.Collector(tmp_path, pacer=Pacer(), post=_ctx_post, clock=lambda: clock[0], sleep=lambda s: None,
                    connect=lambda: None)
    c.store.add_seed([[A, []], [B, []]])
    for _ in range(40):
        clock[0] += 1
        c._read_one()
    public = tmp_path / "public" / "oi-levels"
    old = public / "hours" / "2020-01-01.jsonl.gz"
    old.parent.mkdir(parents=True)
    old.write_bytes(b"")
    kept = [public / "hours" / (time.strftime("%Y-%m-%d", time.gmtime(clock[0] - d * 86_400)) + ".jsonl.gz") for d in (8, 180)]
    past = public / "hours" / (time.strftime("%Y-%m-%d", time.gmtime(clock[0] - 182 * 86_400)) + ".jsonl.gz")
    for p in (*kept, past):
        p.write_bytes(b"")
    c.publish(c.now_ms())
    clock[0] += 3600
    c.publish(c.now_ms())
    c.save(c.now_ms())
    #: THE HOURS OF THE LAST 180 DAYS STAY, those past them go (spotting is replayed on them)
    assert all(p.exists() for p in kept) and not past.exists() and not old.exists()
    for p in kept:
        p.unlink()
    files = sorted(p.relative_to(public).as_posix() for p in public.rglob("*") if p.is_file())
    assert files[0] == "BTC.json" and files[1].startswith("hours/") and files[2:] == ["latest.json.gz", "summary.json"]
    for p in public.rglob("*"):
        raw = p.read_bytes() if p.is_file() else b""
        assert not L.ADDRESS.search((gzip.decompress(raw) if p.suffix == ".gz" else raw).decode()), p
    assert A in gzip.decompress((tmp_path / "state.json.gz").read_bytes()).decode()
    assert (tmp_path / "state.json.gz").stat().st_mode & 0o077 == 0
    doc = json.loads((public / "BTC.json").read_text())
    assert doc["coverage"]["accounts"] == 2 and doc["coverage"]["share"] == 0.1
    #: THE CLOSED HOUR KEEPS WHO HOLDS EACH SIDE, BY ACCOUNT SIZE: the only record of who changes side
    hour = json.loads(gzip.decompress((public / files[1]).read_bytes()))["docs"]["BTC"]
    assert hour["sides"] == doc["sides"] and sum(r[3] + r[4] for r in hour["sides"]) == 2
    #: DATED BY ITS READS ($50K each, within their 48 hours: current now); 10 % OF THE OPEN INTEREST: « not read »
    summary = json.loads((public / "summary.json").read_text())
    assert doc["as_of_ms"] == summary["as_of_ms"] == summary["published_ms"] == c.now_ms()
    assert L.state(doc, doc["as_of_ms"]) == (L.NOT_READ, "covers 10% of the open interest")


def test_each_market_s_longs_and_shorts_by_account_size_add_up_to_its_coverage():
    """EPIC POSITIONING, S1: an account's size is all it holds, on every market; the same accounts and dollars as the
    coverage, the four sizes always there."""
    s = P.Store(["BTC", "ETH"])
    D = "0x" + "d" * 40
    s.applied(A, {"": state(("BTC", 10.0, 50_000.0, 40_000.0), ("ETH", -4_000.0, 3_000.0, None))}, T0)   # $12.5M held
    s.applied(B, {"": state(("BTC", -2.0, 50_000.0, 60_000.0))}, T0)                                     # $100K exactly
    s.applied(C, {"": state(("BTC", 0.5, 50_000.0, 40_000.0))}, T0)                                      # $25K
    s.applied(D, {"": state(("BTC", 1.0, 50_000.0, 40_000.0))}, T0)                                      # $50K
    docs = s.docs(T0, {"BTC": (13.5, 60_000.0), "ETH": (4_000.0, 3_000.0)})
    #: from, long $, short $, long accounts, short accounts, the largest long, the largest short: at the mark
    assert docs["BTC"]["sides"] == [[10_000, 90_000, 0, 2, 0, 60_000, 0], [100_000, 0, 120_000, 0, 1, 0, 120_000],
                                    [1_000_000, 0, 0, 0, 0, 0, 0], [10_000_000, 600_000, 0, 1, 0, 600_000, 0]]
    assert docs["ETH"]["sides"][3] == [10_000_000, 0, 12_000_000, 0, 1, 0, 12_000_000]
    for doc in docs.values():
        cov = doc["coverage"]
        assert (sum(r[1] for r in doc["sides"]), sum(r[2] for r in doc["sides"]),
                sum(r[3] + r[4] for r in doc["sides"])) == (cov["long_usd"], cov["short_usd"], cov["accounts"])


def portfolio(pnl, week_vlm):
    """Hyperliquid's `portfolio`, the two windows read."""
    return [["day", {}], ["perpWeek", {"vlm": str(week_vlm), "pnlHistory": [[T0, "0.0"]]}],
            ["perpAllTime", {"vlm": "1.0", "pnlHistory": [[T0 - 1, "0.0"], [T0, str(pnl)]]}]]


def test_top_traders_whales_and_retail_are_told_apart_and_market_makers_are_in_none():
    """VINCENT, 2026-12-23: « T'es sûr que tu confonds pas whales et market makers ? » — 109 accounts of 1,089 turned the
    side on 17 markets of 76. A top trader is told by its closed profit, the gain still open left out."""
    s = P.Store(["BTC"])
    maker, hedged, small, won = ("0x" + x * 40 for x in "def0")
    M = 1_000_000.0

    def btc(szi, entry=50_000.0):
        return {"": state(("BTC", szi, entry, None), value=abs(szi) * 50_000.0)}
    s.applied(A, btc(40.0, 26_250.0), T0)                               # $2M long, $950K of its profit still open
    s.applied(B, btc(-30.0), T0)                                        # $1.5M short, $400K closed
    s.applied(won, btc(-4.0), T0)                                       # $200K short, $100K closed
    s.applied(maker, btc(-60.0), T0)                                    # $3M, traded ten times over a day
    s.applied(small, btc(1.0), T0)                                      # $50K
    s.applied(hedged, {"": state(*[(f"C{i}", 1.0 if i % 2 else -1.0, 50_000.0, None) for i in range(39)],
                                 ("BTC", -1.0, 50_000.0, None))}, T0)   # $2M on forty markets, its sides even
    ctx = {"BTC": (200.0, 50_000.0), **{f"C{i}": (2.0, 50_000.0) for i in range(39)}}
    got = s.docs(T0, ctx)["BTC"]["groups"]
    #: NO PORTFOLIO READ: nobody is a top trader, and the share known says so
    assert got["known"] == 0 and got["top"] == [0, 0, 0, 0, 0, 0] and got["whales"][2:4] == [1, 2]
    for a, pnl, week in ((A, M, 7 * M), (B, 400_000.0, M), (won, 100_000.0, 0.0), (maker, 9 * M, 7 * 30 * M),
                         (hedged, 5 * M, M)):
        s.ported(a, portfolio(pnl, week), T0, ctx)
    got = s.docs(T0, ctx)["BTC"]["groups"]
    assert got == {"top": [0, 1_700_000, 0, 2, 0, 1_500_000], "whales": [2_000_000, 1_500_000, 1, 1, 2_000_000, 1_500_000],
                   "retail": [50_000, 0, 1, 0, 50_000, 0], "known": 1.0}
    again = P.Store(["BTC"], json.loads(json.dumps(s.to_doc())))         # a restart
    assert again.docs(T0, ctx)["BTC"]["groups"] == got
    again.applied(B, btc(-30.0), T0 + 1)                                 # its positions read again keep what is known of it
    assert again.docs(T0 + 1, ctx)["BTC"]["groups"] == got


def test_a_trader_out_of_a_large_position_is_no_market_maker_and_a_portfolio_long_unread_is_not_known():
    """ADVERSARIAL REVIEW OF #1865: the week's volume over what is left of the position made a maker of whoever sold, on
    the day a top trader gets out."""
    s, M, ctx = P.Store(["BTC"]), 1_000_000.0, {"BTC": (200.0, 50_000.0)}
    s.applied(A, {"": state(("BTC", 60.0, 50_000.0, None))}, T0)                          # $3M, then $150K left
    s.applied(A, {"": state(("BTC", 3.0, 50_000.0, None))}, T0 + P.DAY_MS)
    s.ported(A, portfolio(M, 5.85 * M), T0 + P.DAY_MS, ctx)
    got = s.docs(T0 + P.DAY_MS, ctx)["BTC"]["groups"]
    assert got["top"][2] == 1 and got["known"] == 1.0
    assert s.docs(T0 + 8 * P.DAY_MS, ctx)["BTC"]["groups"]["known"] == 0
    s.applied(A, {"": state(("BTC", 0.3, 50_000.0, None))}, T0 + 2 * P.DAY_MS)            # $15K: small, whatever it traded
    assert s.docs(T0 + 2 * P.DAY_MS, ctx)["BTC"]["groups"]["retail"][2] == 1


def test_no_portfolio_is_read_while_a_position_s_turn_waits_for_the_budget(tmp_path):
    """ADVERSARIAL REVIEW OF #1865: a turn the budget refused was dropped until the next minute, and a portfolio took the
    weight: the accounts under $1M, which the levels served are read from, fell behind."""
    clock, asked = [T0 / 1000], []

    class Pacer:
        def admit(self, w):
            return True

    def post(body):
        asked.append(body["type"])
        return portfolio(0, 0) if body["type"] == "portfolio" else state(("BTC", 4.0, 50_000.0, None)) \
            if body["type"] == "clearinghouseState" else _ctx_post(body)
    c = P.Collector(tmp_path, pacer=Pacer(), post=post, clock=lambda: clock[0], sleep=lambda s: None, connect=lambda: None)
    for i in range(40):
        c.store.applied(f"0x{i:040x}", {"": state(("BTC", 4.0, 50_000.0, None))}, T0 - 9 * P.H)
    c.ctx_at = {d: T0 for d in c.dexes}
    asked.clear()
    c.budget.tokens = 0.0
    for _ in range(3000):                                                # a hundred steps a second, as the stream drives it
        clock[0] += 0.02
        c._read_one()
    assert asked[:40] == ["clearinghouseState"] * 40 and "portfolio" in asked[40:]


def test_portfolios_are_read_whales_first_each_day_then_every_three_days_and_never_for_retail():
    s = P.Store(["BTC"])
    s.applied(C, {"": state(("BTC", 1.0, 50_000.0, None))}, T0)          # $50K
    s.applied(B, {"": state(("BTC", 4.0, 50_000.0, None))}, T0)          # $200K
    s.applied(A, {"": state(("BTC", 40.0, 50_000.0, None))}, T0)         # $2M
    assert s.next_portfolio(T0) == A
    s.ported(A, portfolio(0, 0), T0, {})
    assert s.next_portfolio(T0) == B
    with pytest.raises(ValueError):
        s.ported(B, {"error": "no"}, T0, {})
    s.unported(B, T0)                                                   # unanswered: later, never in the way
    assert s.next_portfolio(T0) is None and s.next_portfolio(T0 + P.RETRY_MS) == B
    s.ported(B, portfolio(0, 0), T0 + P.RETRY_MS, {})
    assert s.next_portfolio(T0 + P.DAY_MS - 60_000) is None and s.next_portfolio(T0 + P.DAY_MS) == A
    s.ported(A, portfolio(0, 0), T0 + 3 * P.DAY_MS, {})
    assert s.next_portfolio(T0 + 3 * P.DAY_MS + P.RETRY_MS) == B


def test_a_side_is_said_only_from_enough_accounts_none_above_half_and_the_large_ones_read():
    doc = {"groups": {"top": [300, 700, 5, 5, 200, 400], "whales": [300, 700, 5, 5, 200, 501], "retail": [600, 400, 6, 3, 90, 80],
                      "known": 0.9}}
    got = L.held(doc)
    assert got["top"] == {"long": 0.3, "pct": 30, "long_usd": 300, "short_usd": 700, "long_n": 5, "short_n": 5}
    assert got["whales"] is None and got["retail"] is None                                # one account over half; nine accounts
    doc["groups"].update(known=0.79, retail=[600, 400, 6, 4, 90, 80])
    got = L.held(doc)                                                                     # the profits not read enough
    assert got["top"] is None and got["whales"] is None and got["retail"]["long"] == 0.6
    #: ONE ROUNDING FOR EVERY SCREEN: 56.5 % is 57 %, as Markets says it
    doc["groups"]["retail"] = [565, 435, 6, 4, 90, 80]
    assert L.held(doc)["retail"]["pct"] == 57
    assert L.held({}) is None and L.held({"groups": "x"}) is None


# -- a replay of a recorded stream --------------------------------------------------------------------------------------

def test_a_recorded_stream_and_its_reads_give_the_index_and_the_documents():
    """Recorded from the Mac on 2026-12-21, public data, read only: 12 markets' trades for about four minutes and 60
    accounts read twice (their addresses replaced by stand-ins). The stream names the large traders as candidates; the
    reads applied give each market's document equal to the positions read; nothing published carries an address."""
    sample = json.loads(gzip.decompress(FIXTURE.read_bytes()))
    s = P.Store(sample["coins"])
    for t in sample["trades"]:
        s.trade(t)
    large = {u for t in sample["trades"] if float(t["px"]) * float(t["sz"]) >= P.LARGE_USD for u in t["users"]}
    assert set(s.candidates) == large and len(large) >= 5
    for a, r in sample["after"].items():
        s.applied(a, r["states"], r["resp_ms"])
    ctx = {"BTC": (10_000.0, 45_000.0)}
    docs = s.docs(T0, ctx)
    held = [(float(p["position"]["szi"]), float(p["position"]["entryPx"])) for a, r in sample["after"].items()
            if a in s.accounts for p in r["states"][""]["assetPositions"] if p["position"]["coin"] == "BTC"]
    btc = docs["BTC"]["coverage"]
    assert btc["accounts"] == len(held) and len(held) >= 10
    assert btc["held_usd"] == pytest.approx(sum(abs(z) for z, _e in held) * s.marks["BTC"], rel=1e-6)
    assert not L.ADDRESS.search(json.dumps([docs, [L.summary_line(d) for d in docs.values()]]))


# -- the levels the asset page shows (framing 104's rule, framing 106 lot 7) -------------------------------------------
H4 = 4 * 3_600_000
T0 = 1_800_000_000_000 // H4 * H4 + 60_000


def _doc(positions, mark=100.0, oi=1000.0, at=T0):
    return L.aggregate("BTC", [(*p, at) for p in positions], mark=mark, oi=oi, now_ms=at)


def test_the_levels_are_each_side_s_fullest_row_within_the_rule_s_window_and_over_its_floor():
    """Over 1 % from the mark and at least 0.5 % of the open interest: the fullest row at the price is never a level."""
    doc = _doc([(50.0, 100.2, None), (20.0, 95.0, None), (-6.0, 95.01, None), (9.0, 97.0, 91.0), (-30.0, 106.0, 108.0),
                (4.0, 103.0, None), (90.0, 80.0, 70.0)])
    got = L.levels(doc)
    below, above = got["wall_below"], got["wall_above"]
    assert below["low"] <= 95.0 < below["high"] and below["usd"] == 2600 and below["accounts"] == 2
    assert (below["longs"], below["top"]) == (0.769, 0.769) and abs(below["price"] - 95.0023) < 1e-3
    assert (above["price"], above["longs"], above["top"]) == (106.0, 0.0, 1.0)
    assert got["liq_below"]["price"] == 91.0 and got["liq_above"]["price"] == 108.0
    #: under the floor (0.5 % of 1,000 coins: 5), no level; an open interest unread, no reading at all
    assert L.levels(_doc([(4.0, 95.0, None)]))["wall_below"] is None
    assert L.levels(_doc([(40.0, 95.0, None)], oi=None)) is None


def test_a_level_shown_stays_as_the_price_reaches_it_until_a_4h_candle_closes_beyond():
    held = [(20.0, 95.0, None), (10.0, 90.0, None)]
    first = _doc(held)
    first["levels"] = L.levels(first)

    def then(before, mark, at):
        d = _doc(held, mark=mark, at=at)
        d["levels"] = L.levels(d, before)
        return d
    price = lambda d: (d["levels"]["wall_below"] or {}).get("price")            # noqa: E731
    near = then(first, 95.5, T0 + 300_000)
    assert price(near) == 95.0 and L.levels(_doc(held, mark=95.5))["wall_below"]["price"] == 90.0
    crossed = then(near, 93.0, T0 + 600_000)
    assert price(crossed) == 95.0                                               # the candle is still open
    assert crossed["levels"]["wall_above"] is None                              # never the same wall on both sides
    #: THE CANDLE IS THE MARK'S, not the reads' date, late here
    before = {**crossed, "as_of_ms": T0 - 600_000, "mark_ms": T0 + 600_000}
    late = {**_doc(held, mark=93.0, at=T0 + 60_000), "mark_ms": T0 + 900_000}
    assert L.levels(late, before)["wall_below"]["price"] == 95.0
    assert price(then(crossed, 95.6, T0 + H4)) == 95.0                          # it closed back above
    assert price(then(crossed, 93.0, T0 + H4)) == 90.0                          # it closed beyond
    #: the positions gone, the level goes at once
    gone = _doc([(10.0, 90.0, None)], mark=95.5, at=T0 + 600_000)
    assert L.levels(gone, near)["wall_below"]["price"] == 90.0


def test_the_page_reads_its_rows_its_age_and_never_a_level_from_missing_data():
    doc = _doc([(400.0, 95.0, 91.0), (-400.0, 106.0, 108.0), (100.0, 100.2, None)])
    got = L.page(doc, T0 + 60_000)
    assert got["state"] == "read" and got["age_min"] == 1 and got["wall_below"]["price"] == 95.0
    assert [r[2:] for r in got["heat"]] == [[40000, 0], [0, 40000]] and [r[2:] for r in got["liq"]] == [[40000, 0], [0, 40000]]
    assert L.page(doc, T0 + 45 * 60_000)["state"] == "stale" and L.page(doc, T0 + 45 * 60_000)["age_min"] == 45
    assert L.page(doc, T0 + 7 * 3_600_000) == {"state": "na"}
    old = {k: v for k, v in doc.items() if k != "rows"}                          # a collector not updated yet
    for d in (None, old, _doc([(1.0, 95.0, None)])):                             # absent, or under half the open interest
        assert L.page(d, T0) == {"state": "none"}
