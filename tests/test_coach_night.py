"""THE NIGHT AND THE WEEK (epic-pre-order-review, technical design 2.3.0, AD-81, AD-83; PRD 4.5, PO-REQ-98, PO-REQ-109;
Story S3.5): a night on a fixture tree writes the sessions' outcomes, the register, a version and the week's and month's
files per account; a session is written once in the register; dated at its end; the digest prints the lines; no order
path imported."""
from __future__ import annotations

import datetime as dt
import json
import subprocess
import sys
from decimal import Decimal as D
from pathlib import Path

import pytest

from openinterests.coach import measure, night, outcomes, week
from openinterests.preorder import record

NET = "testnet"
A = "0x" + "a" * 40
B = "0x" + "b" * 40
M15, H, DAY = 15 * 60_000, 3_600_000, 86_400_000


def _ms(*args) -> int:
    return int(dt.datetime(*args, tzinfo=dt.timezone.utc).timestamp() * 1000)


#: WEDNESDAY 9 DECEMBER 2026, 10:00 UTC: the week of 7 to 13 Dec, the digest's Monday 14 Dec
T = _ms(2026, 12, 9, 10)
MONDAY = _ms(2026, 12, 14, 0, 20)


def _drawn(t_ms, coin="BTC", *, entry="100", stop="95", target="110", shown=("I1",)):
    return {"kind": record.DRAWN, "v": 1, "t_ms": t_ms, "coin": coin, "net": NET, "base": "x",
            "ticket": {"side": "long", "type": "market", "entry": entry, "stop": stop, "target": target, "size": "1"},
            "horizon": {"value": "swing", "reason": "target_far"},
            "facts": [{"id": f, "fired": True, "colour": "amber", "applicable": True, "read": True, "values": {}}
                      for f in shown],
            "shown": [{"id": f, "colour": "amber", "left": "x", "right": "y"} for f in shown], "dropped": []}


def _tree(tmp_path) -> Path:
    """Account A: one review session with a flag, settled, no entry sent (abandoned once its hour passed); account B:
    a record only. Both Vincent's (`person.json`)."""
    root = tmp_path / "root"
    a = root / NET / "accounts" / A
    lines = [_drawn(T), {"kind": record.HELD, "v": 1, "t_ms": T + 3000, "coin": "BTC", "session": f"BTC@{T}",
                         "hash": "h"}]
    (a / "preorder").mkdir(parents=True)
    (a / "preorder" / "reviews-2026-12.jsonl").write_text("".join(json.dumps(x) + "\n" for x in lines))
    (root / NET / "accounts" / B).mkdir(parents=True)
    (root / NET / "accounts" / B / "history-insights.json").write_text("{}")
    (tmp_path / "person.json").write_text(json.dumps({"person": "vincent", "accounts": [A, B]}))
    return root


def _candles(lows):
    return [{"t": T + i * M15, "o": D(100), "h": D(101), "l": D(lo), "c": D(100)} for i, lo in enumerate(lows)]


def _readers(read, now_ms, sessions):
    #: THE STOP HIT IN THE THIRD CANDLE: an exit at 10:45, no funding hour held
    return (lambda coin, at: _candles([99, 99, 94]), lambda coin: {})


#: A COMPLETE PASS AS THE NIGHT COUNTS ONE: S1 and its context
COMPLETE = {"status": "complete", "context": {"status": "complete"}}


def _pass(root, net, address, **kw):
    """The insights pass's double: a complete record without trades, as `insights.run` writes it."""
    (Path(root) / net / "accounts" / address / "history-insights.json").write_text(
        json.dumps({"last": COMPLETE, "trades": []}))


def _night(tmp_path, root, now_ms, readers=_readers):
    return night.run(root, NET, now_ms=now_ms, read=None, person_path=tmp_path / "person.json",
                     insights_run=_pass, readers_of=readers, log=None)


def test_a_night_writes_the_outcome_the_register_a_version_and_the_week_s_file_per_account(tmp_path):
    root = _tree(tmp_path)
    got = _night(tmp_path, root, MONDAY)
    assert got["persons"]["vincent"]["ended"] == 1, got
    #: THE SESSION'S OUTCOME IN THE ACCOUNT'S RECORD, abandoned: no entry within the hour after its settled state
    lines = outcomes.review_lines(root / NET / "accounts" / A, T - DAY, MONDAY)
    assert [x["outcome"] for x in lines if x["kind"] == record.OUTCOME] == [record.ABANDONED]
    #: THE REGISTER: one line, the person's, dated at its replayed exit (10:45), its effect a loser avoided
    person = root / NET / "coach" / "vincent"
    [line] = outcomes.register_all(person)
    taker = D("0.00045") * (D(100) + D(95))
    assert (line["account"], line["outcome"], line["end_ms"], line["shown"], line["replayed"]["exit"]) == (
        A, "abandoned", T + 3 * M15, ["I1"], "stop")
    assert D(line["effect"]["usd"]) == (D(5) + taker).quantize(D("0.01")) and line["one_r"] == "5.00"
    assert (person / "outcomes-2026-12.jsonl").is_file()
    #: A VERSION (the person's first, on the packaged base)
    current = json.loads((person / "catalogue" / "current.json").read_text())
    assert current["version"] == got["persons"]["vincent"]["version"]
    #: THE WEEK'S FILE, PER ACCOUNT: 7 to 13 Dec
    doc = json.loads((person / "week-2026-W50.json").read_text())
    assert sorted(doc["accounts"]) == [A, B]
    fa = doc["accounts"][A]
    assert (fa["orders"], fa["flagged"], fa["measure"]["all"]["dropped"], fa["measure"]["all"]["would_have_lost"]) \
        == (1, 1, 1, 1)
    assert doc["accounts"][B]["measure"] == {} and doc["accounts"][B]["orders"] == 0
    assert doc["lines"][:2] == ["Review, 7 to 13 Dec, 0xaaaa:",
                                "  1 order, 1 flagged: 1 dropped, would have lost, +$5.09 (1.02R)"]
    #: A WEEK ACROSS TWO MONTHS NAMES BOTH
    across = dict(doc, start_ms=_ms(2026, 12, 28, 0, 0), end_ms=_ms(2027, 1, 4, 0, 0))
    assert week.week_lines(across)[0] == "Review, 28 Dec to 3 Jan, 0xaaaa:"


def test_the_night_counts_a_simple_fact_apart_from_its_combined_fact(tmp_path):
    """Technical design 2.6.0, AD-106 (Mary's count on D4): D4 fired with D1 in the same review is in neither group."""
    root = _tree(tmp_path)

    def trade(k, r, fired, ran=()):
        return {"k": k, "coin": "ETH", "review": "reviewed", "r": r, "net": r, "closed_ms": T - DAY,
                "opened_ms": T - 2 * DAY,
                "reviews": [{"cloid": k, "horizon": "swing", "fired": list(fired), "ran": list(ran), "colours": {}}]}

    def with_trades(root_, net, address, **kw):
        trades = [trade("a", "-1", ["D1", "D4"]), trade("b", "-1", ["D4"]), trade("c", "1", [], ["D4"])]
        (Path(root_) / net / "accounts" / address / "history-insights.json").write_text(
            json.dumps({"last": COMPLETE, "trades": trades if address == A else []}))
    got = night.run(root, NET, now_ms=MONDAY, read=None, person_path=tmp_path / "person.json",
                    insights_run=with_trades, readers_of=_readers, log=None)
    assert "version" in got["persons"]["vincent"], got
    current = json.loads((root / NET / "coach" / "vincent" / "catalogue" / "current.json").read_text())
    assert (current["effects"]["D4@swing"]["n1"], current["effects"]["D4@swing"]["n0"]) == (1, 1)
    assert current["effects"]["D1@swing"]["n1"] == 1


def test_a_session_is_written_once_in_the_register_and_one_still_running_is_replayed_again(tmp_path):
    root = _tree(tmp_path)
    #: THE CANDLES NOT READ: it stays running, never ended by a guess
    got = _night(tmp_path, root, MONDAY, readers=lambda *a: (lambda coin, at: [], lambda coin: {}))
    assert got["persons"]["vincent"]["ended"] == 0 and got["persons"]["vincent"]["running"] == 1
    person = root / NET / "coach" / "vincent"
    assert outcomes.register_all(person) == []
    _night(tmp_path, root, MONDAY + DAY)
    _night(tmp_path, root, MONDAY + 2 * DAY)
    assert len(outcomes.register_all(person)) == 1
    #: AN ABANDONED ORIGINAL IS REPLAYED A WEEK PAST ITS 22 DAYS (an exit on its 22nd day written by a later night,
    #: review of b1193d08), THEN NO LONGER
    lines = outcomes.review_lines(root / NET / "accounts" / A, T - DAY, T + 30 * DAY)
    assert len(outcomes.running(lines, [], A, T + 28 * DAY)) == 1
    assert outcomes.running(lines, [], A, T + 30 * DAY) == []


def test_an_account_whose_insights_pass_failed_leaves_its_sessions_waiting_and_is_said(tmp_path):
    """Adversarial review of b1193d08: its rows old or none, a session is never ended on them; the failure said."""
    root = _tree(tmp_path)

    def broken(root_, net, address, **kw):
        if address == A:
            raise RuntimeError("Hyperliquid unread")
        _pass(root_, net, address)
    got = night.run(root, NET, now_ms=MONDAY, read=None, person_path=tmp_path / "person.json", insights_run=broken,
                    readers_of=_readers, log=None)
    assert got["persons"]["vincent"]["waiting"] == [A] and got["persons"]["vincent"]["ended"] == 0
    assert outcomes.register_all(root / NET / "coach" / "vincent") == []
    assert night.failures(got) == [f"account {A[:10]}: RuntimeError: Hyperliquid unread"]
    #: A PASS THAT RETURNS BUT RECORDS ITSELF PARTIAL (review of b1193d08): not complete either
    got = night.run(root, NET, now_ms=MONDAY, read=None, person_path=tmp_path / "person.json", log=None,
                    insights_run=lambda r, n, a, **k: (Path(r) / n / "accounts" / a / "history-insights.json")
                    .write_text(json.dumps({"last": {"status": "partial"}})), readers_of=_readers)
    assert got["persons"]["vincent"]["waiting"] == [A, B] and got["accounts"][A]["insights"] == "pass partial"


def test_an_entry_gone_from_the_journal_but_kept_by_the_record_is_sent_and_counted(tmp_path):
    """Reviews of b1193d08: the journal keeps 64 entries, the record's `joined` every one its passes looked at; the
    session is sent, never abandoned, and the week counts its order."""
    root = _tree(tmp_path)

    def kept(root_, net, address, **kw):
        (Path(root_) / net / "accounts" / address / "history-insights.json").write_text(json.dumps(
            {"last": COMPLETE, "trades": [],
             "joined": {"c1": {"coin": "BTC", "at": T + 60_000, "long": True, "gtc": gtc, "item": None,
                               "looked_ms": T}}}))
    #: AN ENTRY KEPT BEFORE ITS KIND WAS (no `gtc`, second delta review): its session never written, not abandoned
    def old(root_, net, address, **kw):
        (Path(root_) / net / "accounts" / address / "history-insights.json").write_text(json.dumps(
            {"last": COMPLETE, "trades": [],
             "joined": {"c1": {"coin": "BTC", "at": T + 60_000, "long": True, "item": None, "looked_ms": T}}}))
    night.run(root, NET, now_ms=MONDAY, read=None, person_path=tmp_path / "person.json", insights_run=old,
              readers_of=_readers, log=None)
    assert not [x for x in outcomes.review_lines(root / NET / "accounts" / A, T - DAY, MONDAY)
                if x["kind"] == record.OUTCOME]
    #: A LIMIT SENT AS DRAWN, ITS ENTRY ONLY IN THE RECORD (delta review of c4333f3a): sent, its kind kept
    gtc = True
    limit = _drawn(T)
    limit["ticket"]["type"] = "limit"
    folder = root / NET / "accounts" / A / "preorder"
    held = json.loads((folder / "reviews-2026-12.jsonl").read_text().splitlines()[1])
    (folder / "reviews-2026-12.jsonl").write_text(json.dumps(limit) + "\n" + json.dumps(held) + "\n")
    got = night.run(root, NET, now_ms=MONDAY, read=None, person_path=tmp_path / "person.json", insights_run=kept,
                    readers_of=_readers, log=None)
    lines = outcomes.review_lines(root / NET / "accounts" / A, T - DAY, MONDAY)
    assert [x["outcome"] for x in lines if x["kind"] == record.OUTCOME] == [record.SENT], got
    doc = json.loads((root / NET / "coach" / "vincent" / "week-2026-W50.json").read_text())
    assert (doc["accounts"][A]["orders"], doc["accounts"][A]["flagged"]) == (1, 1)


def test_one_night_at_a_time_and_the_script_refuses_a_key(tmp_path):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "machine"))
    import importlib
    script = importlib.import_module("night")
    env = {"OI_NETWORK": NET, "OI_MOMENTUM_DIR": str(tmp_path)}
    assert script.main(dict(env, OI_AGENT_PRIVATE_KEY="x"), read=lambda body: None) == 2
    with night.only_one(tmp_path, NET) as mine:
        assert mine
        assert script.main(env, read=lambda body: None) == 3                    # another night runs
    assert script.main(env, read=lambda body: None) == 0                        # no account: nothing to do


def test_a_version_s_file_is_never_replaced(tmp_path):
    """Adversarial review of b1193d08: a base served again after a rollback restarts at 1; its number taken, the next
    free one."""
    from openinterests.coach import versions
    versions.write(tmp_path, {"version": "v0003.0001", "base": "v0003", "n": 1})
    doc = {"version": "v0003.0001", "base": "v0003", "n": 2}
    versions.write(tmp_path, doc)
    assert doc["version"] == "v0003.0002"
    assert json.loads((tmp_path / "catalogue" / "v0003.0001.json").read_text())["n"] == 1
    assert json.loads((tmp_path / "catalogue" / "current.json").read_text())["version"] == "v0003.0002"


def test_an_outcome_counts_in_the_month_it_ends_the_month_s_file_one_line_per_fact():
    """PO-REQ-109: an original pressed on 25 Nov and ended on 3 Dec is December's; the fact lines, most dropped first."""
    nov25, dec3 = _ms(2026, 11, 25, 12), _ms(2026, 12, 3, 9)
    reg = [{"session": "BTC@1", "account": A, "outcome": "abandoned", "original_t_ms": nov25, "end_ms": dec3,
            "shown": ["I1", "Y1"], "replayed": {"exit": "stop", "net": "-17.20", "r": "-2.40"},
            "effect": {"usd": "17.20", "r": "2.40"}},
           {"session": "ETH@2", "account": A, "outcome": "changed", "original_t_ms": dec3, "end_ms": dec3 + DAY,
            "shown": ["Y1"], "replayed": {"exit": "target", "net": "4.00", "r": "0.50"}, "real_net": "1.80",
            "effect": {"usd": "-2.20", "r": "-0.30"}}]
    assert measure.sums(reg, A, _ms(2026, 11, 1), _ms(2026, 12, 1)) == {}
    sums = measure.sums(reg, A, _ms(2026, 12, 1), _ms(2027, 1, 1))
    assert (sums["all"]["outcomes"], sums["all"]["net_usd"], sums["all"]["net_r"], sums["all"]["said"]) == (
        2, "15.00", "2.10", "avoided")
    assert (sums["I1"]["dropped"], sums["Y1"]["dropped"], sums["Y1"]["changed"]) == (1, 1, 1)
    doc = {"start_ms": _ms(2026, 12, 1), "end_ms": _ms(2027, 1, 1),
           "accounts": {A: {"orders": 17, "flagged": 8, "measure": sums,
                            "alerts": {"trades": 2, "won": 1, "usd": "6.60", "r": "0.90", "r_count": 2}}}}
    assert week.month_lines(doc, {"I1": "Stop too tight", "Y1": "4th order today"}) == [
        "  0xaaaa review, December: 17 orders, 8 flagged, avoided +$15.00 (2.10R)",
        "    4th order today: 1 dropped, would have lost, +$17.20 (2.40R); 1 changed, \u2212$2.20 (\u22120.30R)",
        "    Stop too tight: 1 dropped, would have lost, +$17.20 (2.40R)",
        "  0xaaaa from alerts, December: 2 trades, 1 won, +$6.60 (0.90R)"]


def test_learned_says_a_fact_now_first_in_its_family_with_its_dollars_and_its_sample():
    doc = {"version": "v0003.0002", "at_ms": T, "ranks": {"I1@swing": "-0.42", "I3@swing": "0.00"},
           "rows": [{"id": "I1", "family": "Stop", "horizons": ["swing"], "order": 2, "left": {"long": "Stop too tight"}},
                    {"id": "I3", "family": "Stop", "horizons": ["swing"], "order": 1, "left": {"long": "Stop at a pool"}}],
           "changes": [{"kind": "rank", "unit": "I1@swing", "before": None, "after": "-0.42", "n1": 18, "n0": 61}]}
    [x] = week.learned([doc], {"I1@swing": {"kept": "-3.07"}})
    assert week.learned_words(x) == ("Stop too tight now first in Stop, \u2212$3.07 (\u22120.42R) a trade below the "
                                     "others, 18 trades with it, 61 without")


def test_the_night_s_read_weights_are_the_budget_s():
    """The night counts its reads as `orders.budget` does, without importing it (no module of coach/ imports the
    signed trading's package, `tests/test_orders_actions.py`)."""
    from openinterests.orders import budget
    assert (night.LIGHT, night.PER_20, night.MOST) == (budget.LIGHT, budget.PER_20, budget.MOST)
    bodies = [{"type": t} for t in ("userFills", "historicalOrders", "userFunding", "allMids", "userRole", "meta")]
    bodies += [{"type": "candleSnapshot", "req": {"coin": "BTC", "interval": i, "startTime": T, "endTime": T + n}}
               for i in ("15m", "1h", "1d") for n in (0, 3 * DAY, 60 * DAY)]
    bodies += [{"type": "fundingHistory", "coin": "BTC", "startTime": T, "endTime": T + n} for n in (DAY, 30 * DAY)]
    bodies += [{"type": "candleSnapshot", "req": {"interval": "15m"}}, {"type": "fundingHistory", "startTime": "x"}]
    assert [night.cost(b) for b in bodies] == [budget.weight(b) + budget.most(b) for b in bodies]


class _Minute:
    """A FAKE CLOCK AND ITS SLEEP, ONE SECOND A STEP, WITH THE MARKETS PASS READING BESIDE THE NIGHT (Mainnet,
    2026-12-17 to 2026-12-22: the background at 186 a minute all night): « markets-facts » wants 20 every 60 × 20 / 186
    s on the same reads folder, asks again each second while refused, never more than the pacer admits. `capture`: a
    capture asking all along. Past `most` simulated seconds, a sleep raises: a night that never reads fails the test,
    never hangs it."""

    def __init__(self, folder, *, most: float = 600.0, capture: bool = False):
        from openinterests.market import candles as cd
        self.t, self.most, self.capture, self.folder = 1_800_000_000.0, most, capture, folder
        self.start = self.t
        self.facts = cd.SharedPacer(folder, "markets-facts", clock=self.clock, sleep=self.sleep)
        self.next_at = self.t

    def clock(self) -> float:
        return self.t

    def tick(self) -> None:
        from openinterests.market import candles as cd
        self.t += 1.0
        if self.capture:
            cd.touch_capturing(self.folder, self.t)
        if self.t >= self.next_at and self.facts.admit(20):
            self.next_at += 60 * 20 / 186

    def sleep(self, seconds: float) -> None:
        if self.t - self.start > self.most:
            raise TimeoutError(f"the night still waits after {self.most} simulated seconds")
        end = self.t + seconds
        while self.t < end:
            self.tick()


def _answering(body):
    return {"userFills": [], "historicalOrders": [], "userFunding": []}[body["type"]]


def test_the_night_reads_its_account_within_minutes_beside_a_background_at_186_a_minute(tmp_path, monkeypatch):
    """Mainnet, 2026-12-17 to 2026-12-22: the night's reads of 120 (20 and an answer's 100) fit the background's 192 only
    when the others spent 72 at most in the minute; the Markets pass at 186 a minute all night, one read admitted in 29
    minutes, the rest never — every account's history review unwritten. The night now has its own slice: the other
    background readers stand aside while it reads, the minute drains, its three reads are made within minutes."""
    from openinterests.account import insights
    from openinterests.execution import network
    monkeypatch.setenv("OI_NETWORK", "mainnet")
    monkeypatch.setattr(network, "reader", lambda net=None, **kw: _answering)
    root = tmp_path / "root"
    (root / "mainnet" / "accounts" / A).mkdir(parents=True)
    m = _Minute(root / "reads")
    for _ in range(120):                                # two minutes of the Markets pass before the night starts
        m.tick()
    assert sum(s[1] for s in m.facts._minute(m.t)) >= 180
    read, measures = night.paced(root, "mainnet", clock=m.clock, sleep=m.sleep)
    got = night.account_pass(root, "mainnet", A, now_ms=int(m.t * 1000), read=read)
    assert got["said"]["insights"] == "complete", (got["said"], m.t - m.start)
    from openinterests.account import files as account_files
    with account_files.account(A):
        assert insights.record(root, "mainnet")["last"]["status"] == insights.COMPLETE
    #: ITS FILLS AND ITS ORDERS 120 EACH, ITS FUNDING 45, WITHIN FOUR SIMULATED MINUTES
    assert measures()["weight"] == 120 + 120 + 45 and m.t - m.start < 120 + 4 * 60, m.t - m.start
    #: THE NIGHT DONE, THE MARKETS PASS READS AGAIN ONCE ITS MARKER IS OLD
    for _ in range(60):
        m.tick()
    assert any(s[2] == "markets-facts" for s in m.facts._minute(m.t))


def test_a_night_past_its_end_says_incomplete_what_it_did_not_read_and_exits_1(tmp_path, monkeypatch, capsys):
    """Mainnet, 2026-12-21: the unit killed at its hour (TimeoutStartSec=3600), the kill counted a success
    (SuccessExitStatus=143), nothing printed. A capture holding the background all along: the night ends at its own end,
    short of the hour, says « incomplete » and the read it did not make, and exits 1."""
    from openinterests.execution import network
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "machine"))
    import importlib
    script = importlib.import_module("night")
    monkeypatch.setenv("OI_NETWORK", "mainnet")
    monkeypatch.setattr(network, "reader", lambda net=None, **kw: _answering)
    monkeypatch.setattr(night, "END_S", 300)
    root = tmp_path / "root"
    (root / "mainnet" / "accounts" / A).mkdir(parents=True)
    (root / "mainnet" / "accounts" / A / "trading.json").write_text("{}")
    m = _Minute(root / "reads", most=900, capture=True)
    m.tick()
    code = script.main({"OI_NETWORK": "mainnet", "OI_MOMENTUM_DIR": str(root)}, clock=m.clock, sleep=m.sleep)
    err = capsys.readouterr().err
    assert code == 1, err
    assert f"incomplete, not read: userFills {A[:10]}" in err
    assert 300 <= m.t - m.start < 900


def test_reads_refused_at_the_night_s_end_leave_the_context_pending_its_profiles_and_g1_rows_kept(tmp_path):
    """Review of #1825 (e3b5fbb9): a read refused at the night's end is a refusal of its budget, never a failure: the
    context pending, never partial — no profile formed from a part, the profiles and each row's « target under a day's
    move » (G1's set) kept as the last complete pass left them."""
    from openinterests.account import context as C, files as af, history as AH, insights as I
    from tests.test_history_profiles import NOW, T0, Hyperliquid, long_trade, market
    hl = Hyperliquid()
    market(hl, "BTC")
    market(hl, "ETH")
    hl.fills[A] = long_trade(T0, oid=1, exit="90") + long_trade(T0 + DAY, oid=3)
    hl.orders[A] = []
    with af.account(A):
        first = I.run(tmp_path, NET, A, now_ms=NOW, read=hl)
        assert first["last"]["context"]["status"] == C.COMPLETE and first["profiles"]["trades"] == 2
        #: THE LAST COMPLETE PASS'S G1 ROWS, as a pass with known targets leaves them
        path = AH.folder(tmp_path, NET) / I.FILE
        rec = json.loads(path.read_text())
        rec["trades"] = [dict(r, target_near=True) for r in rec["trades"]]
        path.write_text(json.dumps(rec))
    #: A NEW TRADE ON ANOTHER MARKET; THE NIGHT'S END REACHED AT ITS FIRST MARKET READ
    hl.fills[A] += long_trade(NOW + 60_000, oid=5, coin="ETH", hold=60_000)

    def ending(body):
        if body["type"] in ("candleSnapshot", "fundingHistory"):
            raise night.Incomplete(f"past the night's end: {body['type']} not read")
        return hl(body)
    with af.account(A):
        got = I.run(tmp_path, NET, A, now_ms=NOW + 10 * 60_000, read=ending)
    assert got["last"]["context"]["status"] == C.PENDING, got["last"]["context"]
    assert got["profiles"] == first["profiles"]
    assert [r["target_near"] for r in got["trades"] if r["opened_ms"] < NOW] == [True, True]


def _complete_with_g1(tmp_path):
    """Account A after a complete pass (two BTC trades, profiles formed), its rows each « target under a day's move »
    as a pass with known targets leaves them: `(the double, the record)`."""
    from openinterests.account import context as C, files as af, history as AH, insights as I
    from tests.test_history_profiles import NOW, T0, Hyperliquid, long_trade, market
    hl = Hyperliquid()
    market(hl, "BTC")
    hl.fills[A] = long_trade(T0, oid=1, exit="90") + long_trade(T0 + DAY, oid=3)
    hl.orders[A] = []
    with af.account(A):
        first = I.run(tmp_path, NET, A, now_ms=NOW, read=hl)
        assert first["last"]["context"]["status"] == C.COMPLETE
        path = AH.folder(tmp_path, NET) / I.FILE
        rec = json.loads(path.read_text())
        rec["trades"] = [dict(r, target_near=True) for r in rec["trades"]]
        path.write_text(json.dumps(rec))
    return hl, rec


def _record(tmp_path) -> dict:
    from openinterests.account import files as af, insights as I
    with af.account(A):
        return I.record(tmp_path, NET)


def test_the_orders_refused_and_the_funding_read_the_record_stays_as_it_was(tmp_path):
    """Adversarial review of #1825 (36d84c98): the orders (120) refused, the funding (45) still read, a pass wrote every
    trade's R and stop « not read » and an empty G1 over the last complete pass's. A pass without its orders now keeps
    the record of trades as it is, its status « not read »; and the night reads nothing more for that account once it
    refused one read."""
    from openinterests.account import files as af, insights as I
    from tests.test_history_profiles import NOW, long_trade
    hl, before = _complete_with_g1(tmp_path)
    hl.fills[A] += long_trade(NOW + 60_000, oid=5, hold=60_000)          # a new fill: the orders read again

    def refusing(body):
        if body["type"] == "historicalOrders":
            raise night.Incomplete("no room before the night's end: historicalOrders not read")
        return hl(body)
    with af.account(A):
        got = I.run(tmp_path, NET, A, now_ms=NOW + 10 * 60_000, read=refusing)
    assert got["last"]["status"] == I.NOT_READ and not got["last"]["reads"]["orders"]["ok"]
    after = _record(tmp_path)
    assert {k: v for k, v in after.items() if k != "last"} == {k: v for k, v in before.items() if k != "last"}


def test_a_night_stopped_between_s1_and_its_context_then_a_pending_pass_keeps_g1_s_rows(tmp_path):
    """Adversarial review of #1825 (36d84c98): S1's rows were written without « target under a day's move »; a night
    killed before its context, then a pass whose context was pending, emptied G1's set. S1's write carries it now."""
    from openinterests.account import files as af, insights as I
    from tests.test_history_profiles import NOW
    from openinterests.account import context as C, history as AH
    hl, _rec = _complete_with_g1(tmp_path)
    with af.account(A):
        (AH.folder(tmp_path, NET) / C.FILE).unlink()   # its markets' candles kept no longer: read again

    class Killed(BaseException):
        """The unit's stop, between S1's write and the context's first read."""

    def killed(body):
        if body["type"] in ("candleSnapshot", "fundingHistory"):
            raise Killed()
        return hl(body)
    with af.account(A), pytest.raises(Killed):
        I.run(tmp_path, NET, A, now_ms=NOW + 10 * 60_000, read=killed)
    assert [r.get("target_near") for r in _record(tmp_path)["trades"]] == [True, True]

    def ending(body):
        if body["type"] in ("candleSnapshot", "fundingHistory"):
            raise night.Incomplete(f"no room before the night's end: {body['type']} not read")
        return hl(body)
    with af.account(A):
        got = I.run(tmp_path, NET, A, now_ms=NOW + 20 * 60_000, read=ending)
    assert got["last"]["context"]["status"] == "pending", got["last"]["context"]
    assert [r["target_near"] for r in got["trades"]] == [True, True]


def test_an_account_whose_context_is_pending_holds_its_person_s_part(tmp_path):
    """Adversarial review of #1825 (36d84c98): S1 complete and its context pending read « complete », and the person's
    effects, candidates and version ran on it. Complete now only when both are; else no person's part, no version."""
    root = _tree(tmp_path)

    def pending(root_, net, address, **kw):
        (Path(root_) / net / "accounts" / address / "history-insights.json").write_text(
            json.dumps({"last": {"status": "complete", "context": {"status": "pending"}}, "trades": []}))
    got = night.run(root, NET, now_ms=MONDAY, read=None, person_path=tmp_path / "person.json", insights_run=pending,
                    readers_of=_readers, log=None)
    assert got["accounts"][A]["insights"] == "pass complete, context pending"
    assert got["persons"]["vincent"] == {"ended": 0, "running": 0, "waiting": [A, B]}
    assert not (root / NET / "coach" / "vincent" / "catalogue" / "current.json").exists()
    assert night.failures(got) == []


def test_the_capture_s_funding_and_the_reads_a_person_waits_on_never_stand_aside_for_the_night(tmp_path, monkeypatch):
    """Review of #1825 (e3b5fbb9): the capture's own « series » reads (the predicted funding, AD-94, and the funding
    kept per hour), the pre-order review's map worker and the strategy editor read beside the night; the Markets pass
    and the other background readers stand aside."""
    from openinterests.market import candles as cd
    monkeypatch.setenv("OI_NETWORK", "mainnet")
    now = 1_800_000_000.0

    def admitted(who):
        """One read of `who` on its own reads folder (never smoothed behind another's), the night's marker fresh."""
        folder = tmp_path / who
        folder.mkdir()
        cd.touch_night(folder, now - 5)
        return cd.SharedPacer(folder, who, clock=lambda: now).admit(20)
    got = {who: admitted(who)
           for who in ("series", "preorder", "strategy-editor", "spotting", "markets-facts", "spotting-counters",
                       "hypotheses")}
    assert got == {"series": True, "preorder": True, "strategy-editor": True, "spotting": True, "markets-facts": False,
                   "spotting-counters": False, "hypotheses": False}


def test_the_day_counters_give_up_short_of_their_unit_s_stop_behind_the_night(tmp_path, monkeypatch):
    """Review of #1825 (e3b5fbb9): the day counters' unit is stopped at 240 s (TimeoutStartSec, its kill counted a
    success); behind a night that holds the background, a read gives up first — its line « can't be checked »."""
    from openinterests.execution import network
    from openinterests.market import candles as cd
    from openinterests.spotting import counters as ct
    monkeypatch.setenv("OI_NETWORK", "mainnet")
    monkeypatch.setattr(network, "reader", lambda net=None, **kw: lambda body: [])
    folder = tmp_path / "reads"
    folder.mkdir()
    t = [1_800_000_000.0]

    def sleep(s):
        if t[0] - start > 600:
            raise TimeoutError("the day counters still wait after 600 simulated seconds")
        t[0] += s
        cd.touch_night(folder, t[0])                    # the night reads all along
    start = t[0]
    cd.touch_night(folder, t[0])
    info, _mark_00, _measures = ct.hyperliquid(tmp_path, "mainnet", clock=lambda: t[0], sleep=sleep)
    with pytest.raises(cd.Deferred):
        info({"type": "clearinghouseState", "user": A}, 2)
    assert t[0] - start < 240


def test_on_testnet_a_night_read_heavier_than_the_ceiling_is_refused_at_once_never_holding_the_others(tmp_path,
                                                                                                       monkeypatch):
    """Review of #1825 (e3b5fbb9): a signed asset page open on Testnet, the background's ceiling 61 — a read of 120 can
    never fit. Refused at once, not read and said; the night's marker never written for it, so the others read on."""
    from openinterests.execution import network
    from openinterests.market import candles as cd
    monkeypatch.setenv("OI_NETWORK", "testnet")
    monkeypatch.setattr(network, "reader", lambda net=None, **kw: _answering)
    root = tmp_path / "root"
    folder = root / "reads"
    folder.mkdir(parents=True)
    t = [1_800_000_000.0]
    slept = []
    cd.touch_present(folder, t[0])
    assert cd.background_share(folder, t[0]) < 120
    read, _measures = night.paced(root, "testnet", clock=lambda: t[0], sleep=slept.append)
    with pytest.raises(night.Incomplete):
        read({"type": "userFills", "user": A})
    assert slept == [] and read.unread == [f"userFills {A[:10]}"]
    assert not cd.night_running(folder, t[0])
    assert cd.SharedPacer(folder, "markets-facts", clock=lambda: t[0]).admit(20)
    #: ONE READ REFUSED, NONE MORE FOR THAT PART, even one that fits (adversarial review of 36d84c98); the next part reads
    with pytest.raises(night.Incomplete):
        read({"type": "allMids"})
    read.part()
    t[0] += 60
    assert read({"type": "userFunding", "user": A, "startTime": 0}) == []


def test_the_night_imports_no_order_path(tmp_path):
    """Story S3.5, « no order path imported »: the service's script runs a real night (the real insights pass, its
    account's history read as empty) in a fresh process (its own key refusal, never `simulation.pilot`, which loads
    Machine's approval chain — reviews of b1193d08 and c4333f3a), then the modules it reaches are loaded too: never the
    relay that sends orders, its sequences and actions, the signer, the trader, the transport, or Machine's approval
    chain past its pure intention value (`execution.l4.intention`, which `orders.sizing` reads)."""
    account = tmp_path / NET / "accounts" / A
    account.mkdir(parents=True)
    (account / "trading.json").write_text("{}")
    code = ("import runpy, sys; sys.path[:0] = ['src']\n"
            "main = runpy.run_path('scripts/machine/night.py', run_name='loaded')['main']\n"
            f"assert main({{'OI_NETWORK': {NET!r}, 'OI_MOMENTUM_DIR': {str(tmp_path)!r}}}, read=lambda body: []) == 0\n"
            f"assert (__import__('pathlib').Path({str(account)!r}) / 'history-insights.json').is_file()\n"
            "import openinterests.coach.night, openinterests.account.insights, openinterests.account.context\n"
            "import openinterests.coach.candidates, openinterests.coach.versions, openinterests.coach.week\n"
            "import openinterests.coach.outcomes, openinterests.coach.join, openinterests.preorder.record\n"
            "import openinterests.preorder.catalogue, openinterests.market.candles, openinterests.orders.budget\n"
            "import openinterests.execution.network, openinterests.spotting.store, openinterests.orders.journal\n"
            "print(sorted(m for m in sys.modules if m.startswith(('openinterests.orders.relay', "
            "'openinterests.orders.signer', 'openinterests.orders.sequences', 'openinterests.execution.trader', "
            "'openinterests.orders.actions', 'openinterests.orders.manual', 'openinterests.execution.hl_transport', "
            "'openinterests.simulation.pilot', "
            "'openinterests.execution.l4.')) and m != 'openinterests.execution.l4.intention'))\n")
    root = Path(__file__).resolve().parents[1]
    got = subprocess.run([sys.executable, "-c", code], cwd=root, capture_output=True, text=True, timeout=120)
    assert got.returncode == 0, got.stderr
    assert got.stdout.strip().splitlines()[-1] == "[]", got.stdout
