"""THE LEARNED SORT AND THE MONTHLY SPOTTING REPORT (epic-spotting-notifications, S5: SP-REQ-18 to SP-REQ-20, SP-REQ-55 to
SP-REQ-59; AD-4, AD-8, AD-17, AD-18; C7), one test per row of the story's Verification table: trades marked from their
alert, the order by what the account trades, wins and opens, the month's report from the log and the history record."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from decimal import Decimal as D

import pytest

from openinterests.account import insights as I, month_ends as M
from openinterests.app import your_trades
from openinterests.coach import week
from openinterests.spotting import report as R
from openinterests.spotting import run as sr
from openinterests.spotting import send as sd
from openinterests.spotting import store
from tests.test_history_insights import A, NET, H, Hyperliquid, T, run
from tests.test_month_ends import _account_fills
from tests.test_spotting_run import BASE, CLOSE, OP, _bars, _inputs

MIN, DAY = 60_000, 24 * H


def ms(*args) -> int:
    return int(datetime(*args, tzinfo=timezone.utc).timestamp() * 1000)


D16, JAN1 = ms(2026, 12, 16), ms(2027, 1, 1)
AT_15, AT_16 = D16 + 15 * H + 2 * MIN, D16 + 16 * H + 2 * MIN
ID_15, ID_16 = "15" * 8, "16" * 8


def line(t_ms, event_id, fate="sent", *, coin="SOL", kind="reclaim", agrees=False, **more):
    return dict({"t_ms": t_ms, "event_id": event_id, "fate": fate, "reason": None, "coin": coin, "kind": kind,
                 "agrees": agrees, "msg_id": 1}, **more)


def trade(opened_ms, closed_ms=None, *, coin="SOL", r=None, net="1.00", reviews=(), review="not reviewed"):
    """A row of the history record (`insights.kept_trades`), its reviews joined."""
    closed_ms = closed_ms or opened_ms + 2 * H + 30 * MIN
    return {"k": f"{coin}@{opened_ms}-{closed_ms}", "coin": coin, "side": "Long", "opened_ms": opened_ms,
            "closed_ms": closed_ms, "net": net, "r": r, "reviews": list(reviews),
            "review": "reviewed" if reviews else review}


def log(folder, *lines):
    for x in lines:
        store.log(folder, x)


def traded(folder) -> list:
    return [(x["event_id"], x["coin"], x["kind"], x["agrees"], x["position_open_ms"])
            for x in store.log_lines(folder) if x["fate"] == "traded"]


@pytest.fixture
def folder(tmp_path):
    return tmp_path / NET / "accounts" / A


@pytest.fixture
def two(folder):
    """SOL's alerts sent at 15:02 and 16:02."""
    log(folder, line(AT_15, ID_15, kind="break_hold", agrees=True), line(AT_16, ID_16))
    return folder


def update(root, folder, trades, *, now_ms=JAN1 + H, cut=None):
    return R.update(root, folder, trades, complete_from_ms=cut, now_ms=now_ms)


# -- SP-REQ-55, AD-8, AD-18: a trade from an alert -------------------------------------------------------------------

def test_a_trade_is_marked_from_the_alert_its_opening_entry_names_whatever_the_time(tmp_path, two):
    first, late = D16 + 16 * H + 40 * MIN, D16 + 20 * H + 30 * MIN
    update(tmp_path, two, [trade(first, reviews=[{"alert_id": ID_15}]), trade(late, reviews=[{"alert_id": ID_16}])])
    assert traded(two) == [(ID_15, "SOL", "break_hold", True, first), (ID_16, "SOL", "reclaim", False, late)]


def test_an_add_s_alert_never_marks_the_trade_as_portfolio_reads_it(tmp_path, two):
    t = trade(D16 + 19 * H, reviews=[{"alert_id": None}, {"alert_id": ID_16}])
    update(tmp_path, two, [t])
    assert traded(two) == [] == your_trades.from_alerts([t], (2026, 12))


def test_a_trade_with_no_alert_id_is_marked_from_the_latest_alert_sent_in_the_two_hours_before(tmp_path, two):
    opened = D16 + 16 * H + 40 * MIN
    update(tmp_path, two, [trade(opened, D16 + 19 * H + 10 * MIN),
                           trade(D16 + 18 * H + 10 * MIN), trade(D16 + 16 * H + 30 * MIN, coin="ETH")])
    assert traded(two) == [(ID_16, "SOL", "reclaim", False, opened)]


@pytest.mark.parametrize("fate", ["dropped", "quieted", "refused", "sending", "opened"])
def test_the_window_reads_sent_alerts_only(tmp_path, folder, fate):
    log(folder, line(D16 + 12 * H, ID_15, fate))
    update(tmp_path, folder, [trade(D16 + 12 * H + 30 * MIN)])
    assert traded(folder) == []


def test_a_trade_whose_reviews_are_not_read_waits_for_its_id_and_is_in_neither_group(tmp_path, two):
    opened = D16 + 16 * H + 40 * MIN
    update(tmp_path, two, [trade(opened, r="1.00", review="not read")])
    got = R.load(two, "2026-12")
    assert traded(two) == [] and got["not_read"] == 1 and got["others"]["trades"] == 0
    update(tmp_path, two, [trade(opened, r="1.00", reviews=[{"alert_id": ID_15}])])
    assert [x[0] for x in traded(two)] == [ID_15]


def test_the_pass_run_twice_logs_one_line_a_trade(tmp_path, two):
    trades = [trade(D16 + 16 * H + 40 * MIN), trade(D16 + 20 * H, reviews=[{"alert_id": ID_16}])]
    assert update(tmp_path, two, trades)["marked"] == 2
    again = update(tmp_path, two, trades, now_ms=JAN1 + 2 * H)
    assert again == {"marked": 0, "written": 0} and len(traded(two)) == 2


def test_an_id_the_log_does_not_hold_takes_its_kind_from_the_event_store_else_none(tmp_path, folder):
    """An alert's link opened by an account it was not sent to; an id that names no event: counted as Portfolio does."""
    store.write_events(tmp_path, [{"id": ID_15, "coin": "SOL", "kind": "break_hold", "close_ms": D16 + 15 * H,
                                   "spot": {"agrees": True}}])
    a, b = trade(D16 + 17 * H, reviews=[{"alert_id": ID_15}]), trade(D16 + 21 * H, reviews=[{"alert_id": "f" * 16}])
    update(tmp_path, folder, [a, b])
    assert [x[:4] for x in traded(folder)] == [(ID_15, "SOL", "break_hold", True), ("f" * 16, "SOL", None, None)]
    assert not list((folder / "spotting").glob("report-*"))         # no alert ever sent to it: no report


def test_an_account_with_no_alert_and_no_alert_id_is_left_as_it_is(tmp_path, folder):
    assert update(tmp_path, folder, [trade(D16)]) == {"marked": 0, "written": 0} and not folder.exists()


# -- SP-REQ-18 to SP-REQ-20, AD-4: the learned sort ------------------------------------------------------------------

def _thirteen() -> list:
    """13 lines at 03:00: ETH's « broke and held » agreeing, HYPE, BTC, then ten of rising open interest, two agreeing."""
    def x(coin, kind="reclaim", agrees=False, oi=1):
        return {"event": {"id": coin, "coin": coin, "kind": kind, "oi_usd": str(oi)}, "agrees": agrees}
    return [x(f"C{i}", agrees=i in (2, 5), oi=100 + i) for i in range(10)] + [
        x("BTC", oi=2), x("HYPE", oi=3), x("ETH", "break_hold", True)]


def _learned_files(folder):
    log(folder, *[line(D16 + i, f"e{i}", "traded", coin="XRP", kind="break_hold", agrees=True, position_open_ms=i)
                  for i in range(3)],
        *[line(D16 + 10 + i, f"b{i}", "opened", coin="BTC") for i in range(2)])
    (folder / I.FILE).write_text(json.dumps({"trades": [trade(D16, coin="HYPE", net="700.00"),
                                                        trade(D16 + DAY, coin="HYPE", net="-60.00")]}))


THE_REST = ["C5", "C2", "C9", "C8", "C7", "C6", "C4", "C3", "C1", "C0"]


def test_the_lines_follow_what_the_account_trades_wins_and_opens_then_the_cold_keys(folder):
    _learned_files(folder)
    got = sd.learned(folder)
    assert got == {"traded": {("break_hold", True): 3}, "net_usd": {"HYPE": D("640.00")}, "opened": {"BTC": 2}}
    assert [x["event"]["coin"] for x in sd.ordered(_thirteen(), got)] == ["ETH", "HYPE", "BTC"] + THE_REST


@pytest.mark.parametrize("text", [None, "{truncated", "[]", '{"trades": [{"coin": "HYPE", "net": "x"}]}'])
def test_the_history_record_unread_every_line_has_the_same_net_and_none_is_dropped(folder, text):
    _learned_files(folder)
    (folder / I.FILE).unlink() if text is None else (folder / I.FILE).write_text(text)
    assert [x["event"]["coin"] for x in sd.ordered(_thirteen(), sd.learned(folder))] == [
        "ETH", "BTC"] + THE_REST + ["HYPE"]


def test_an_alert_counts_once_whatever_its_lines(folder):
    log(folder, *[line(D16 + i, ID_15, "traded", position_open_ms=i) for i in range(3)])
    assert sd.learned(folder)["traded"] == {("reclaim", False): 1}


def test_a_run_sends_in_the_learned_order_with_no_read_added(tmp_path):
    """Two markets sweep at the same close; the account's net on ETH puts it first. The run's reads are counted: the
    same with and without the account's files."""
    asked, sent = {}, {}
    for name in ("cold", "learned"):
        root, reads = tmp_path / name, []
        reader = lambda what, answer, reads=reads: lambda *a: (reads.append((what, *a)), answer(*a))[1]  # noqa: E731
        root.mkdir()
        x, tg, _ = _inputs(root, watch={OP: ["ETH", "SOL"]})
        x.candles, x.daily, x.funding = (reader("candles", lambda coin: _bars()), reader("daily", x.daily),
                                         reader("funding", x.funding))
        x.row = reader("row", lambda coin: ({}, {"oi": D(1 if coin == "ETH" else 9)}))
        if name == "learned":
            folder = x.account_dir(OP)
            folder.mkdir(parents=True)
            (folder / I.FILE).write_text(json.dumps({"trades": [trade(D16, coin="ETH", net="5.00")]}))
        assert sr.run(root, x, net="mainnet", base=BASE)["sent"] == 2
        asked[name], text = reads, tg.calls[0]["text"]
        sent[name] = sorted(("ETH", "SOL"), key=text.index)
    assert sent == {"cold": ["SOL", "ETH"], "learned": ["ETH", "SOL"]} and asked["cold"] == asked["learned"]


def test_the_learned_keys_failing_never_stop_an_alert(tmp_path, monkeypatch):
    monkeypatch.setattr(sd, "learned", lambda folder: 1 / 0)
    x, tg, _ = _inputs(tmp_path)
    got = sr.run(tmp_path, x, net="mainnet", base=BASE)
    assert got["sent"] == 1 and len(tg.calls) == 1 and any("learned sort not read" in n for n in got["notes"])
    assert store.events_at(tmp_path, CLOSE)


# -- SP-REQ-56 to SP-REQ-59: the monthly report ----------------------------------------------------------------------

def _forty(folder, *, opened=True):
    """40 alerts sent from Dec 16, one an hour, half « broke and held » agreeing; 10 opened within the hour, one after it;
    an opening before them all, so that openings could be logged."""
    if opened:
        log(folder, line(D16 - DAY, "a" * 16, "opened"))
    for i in range(40):
        even = i % 2 == 0
        log(folder, line(D16 + i * H, f"{i:016x}", coin="BTC", kind="break_hold" if even else "reclaim", agrees=even))
        if opened and i <= 10:
            log(folder, line(D16 + i * H + (30 * MIN if i < 10 else 61 * MIN), f"{i:016x}", "opened", coin="BTC"))


def _by(i, r=None, at=0):
    return trade(D16 + 5 * DAY + at, coin="BTC", r=r, reviews=[{"alert_id": f"{i:016x}"}])


def test_the_month_s_alerts_the_shares_opened_within_the_hour_and_traded(tmp_path, folder):
    _forty(folder)
    update(tmp_path, folder, [_by(0, at=0), _by(1, at=3 * H), _by(2, at=6 * H)])
    got = R.load(folder, "2026-12")
    assert got["alerts"] == {"sent": 40, "opened": {"n": 10, "of": 40, "pct": "25.0"},
                             "traded": {"n": 3, "of": 40, "pct": "7.5"}}


def test_no_opening_could_be_logged_no_opened_share_never_zero(tmp_path, folder):
    _forty(folder, opened=False)
    update(tmp_path, folder, [_by(0)])
    assert R.load(folder, "2026-12")["alerts"] == {"sent": 40, "opened": None,
                                                   "traded": {"n": 1, "of": 40, "pct": "2.5"}}
    #: ANOTHER ACCOUNT'S FIRST OPENING, LOGGED AFTER THE 30TH ALERT: the ten after it are the sample; no address kept
    other = tmp_path / NET / "accounts" / ("0x" + "b7" * 20)
    log(other, line(D16 + 29 * H + 1, "a" * 16, "opened"))
    update(tmp_path, other, [])
    update(tmp_path, folder, [_by(0)])
    assert R.load(folder, "2026-12")["alerts"]["opened"] == {"n": 0, "of": 10, "pct": "0.0"}
    assert (tmp_path / "spotting" / "opened-since.jsonl").read_text() == f'{{"t_ms": {D16 + 29 * H + 1}}}\n'


def test_the_first_alert_ever_opened_counts_in_the_opened_share(tmp_path, folder):
    """Review of d39e15ca: alerts at 15:02, 16:02 and 17:02, the 15:02 one opened at 15:20, the first opening ever
    logged: sent before that line, it was left out, 0 of 2 for 1 of 3."""
    for h in (15, 16, 17):
        log(folder, line(D16 + h * H + 2 * MIN, f"{h:016x}"))
    log(folder, line(D16 + 15 * H + 20 * MIN, f"{15:016x}", "opened"))
    update(tmp_path, folder, [])
    assert R.load(folder, "2026-12")["alerts"]["opened"] == {"n": 1, "of": 3, "pct": "33.3"}


def test_the_mean_r_of_the_trades_from_alerts_beside_the_others_each_with_its_sample(tmp_path, folder):
    log(folder, line(AT_16, ID_16))
    ours = [trade(D16 + 16 * H + 40 * MIN, D16 + 17 * H + 30 * MIN, r="1.20"),                            # by the window
            trade(D16 + 20 * H, r="-0.50", reviews=[{"alert_id": ID_16}]),
            trade(D16 + 26 * H, reviews=[{"alert_id": ID_16}])]
    others = [trade(D16 + 2 * DAY + i * H, D16 + 2 * DAY + i * H + 1, r="0.10" if i % 2 else "-0.30") for i in range(20)]
    #: CLOSED IN JANUARY: not December's, though opened in it
    january = [trade(JAN1 - H, JAN1, r="9.00")]
    update(tmp_path, folder, ours + others + january)
    got = R.load(folder, "2026-12")
    assert got["from_alerts"] == {"trades": 3, "r_trades": 2, "mean_r": "0.35", "by_id": 2}
    assert got["others"] == {"trades": 20, "r_trades": 20, "mean_r": "-0.10"} and got["not_read"] == 0
    #: BY ID, PORTFOLIO'S « FROM ALERTS » OF THE MONTH AND THE WEEK'S RULE
    assert got["from_alerts"]["by_id"] == len(your_trades.from_alerts(ours + others + january, (2026, 12))) \
        == week.from_alerts(ours + others + january, ms(2026, 12, 1), JAN1)["trades"]


def test_a_group_with_no_r_known_states_no_mean(tmp_path, folder):
    log(folder, line(AT_16, ID_16))
    update(tmp_path, folder, [trade(D16 + 20 * H, reviews=[{"alert_id": ID_16}])])
    got = R.load(folder, "2026-12")
    assert got["from_alerts"] == {"trades": 1, "r_trades": 0, "mean_r": None, "by_id": 1}
    assert got["others"] == {"trades": 0, "r_trades": 0, "mean_r": None}


def test_the_same_figures_by_event_and_by_spot_each_with_its_count(tmp_path, folder):
    _forty(folder)
    update(tmp_path, folder, [_by(0, "2.00"), _by(1, "-1.00", 3 * H), _by(2, None, 6 * H)])
    got = R.load(folder, "2026-12")
    agreeing = {"sent": 20, "opened": {"n": 5, "of": 20, "pct": "25.0"}, "traded": {"n": 2, "of": 20, "pct": "10.0"},
                "trades": {"trades": 2, "r_trades": 1, "mean_r": "2.00"}}
    other = {"sent": 20, "opened": {"n": 5, "of": 20, "pct": "25.0"}, "traded": {"n": 1, "of": 20, "pct": "5.0"},
             "trades": {"trades": 1, "r_trades": 1, "mean_r": "-1.00"}}
    assert got["by_event"] == {"break_hold": agreeing, "reclaim": other}
    assert got["by_spot"] == {"agreeing": agreeing, "not_agreeing": other}


def test_trades_a_day_and_the_share_under_an_hour_before_the_first_alert_and_each_month(tmp_path, folder):
    log(folder, line(AT_15, ID_15, coin="BTC"))
    nov16 = ms(2026, 11, 16)
    before = [trade(nov16 + i * 16 * H, nov16 + i * 16 * H + (59 * MIN if i < 9 else H)) for i in range(45)]
    assert ms(2026, 12, 15) <= before[-1]["opened_ms"] < D16
    january = [trade(JAN1 + i * 2 * DAY, JAN1 + i * 2 * DAY + 5 * H) for i in range(15)] + [
        trade(JAN1 + 30 * DAY, JAN1 + 30 * DAY + MIN)]
    update(tmp_path, folder, [trade(nov16 - 1)] + before + january, now_ms=ms(2027, 2, 1))
    dec, jan = R.load(folder, "2026-12"), R.load(folder, "2027-01")
    assert dec["before"] == jan["before"] == {"from_ms": nov16, "to_ms": D16, "trades": 45, "per_day": "1.50",
                                              "under_1h": {"n": 9, "of": 45, "pct": "20.0"}}
    assert jan["month_pace"]["per_day"] == "0.52" and jan["month_pace"]["under_1h"] == {"n": 1, "of": 16, "pct": "6.2"}
    assert dec["month_pace"]["trades"] == sum(1 for t in before if t["opened_ms"] >= ms(2026, 12, 1))
    assert not R.path(folder, "2026-11").exists() and not R.path(folder, "2027-02").exists()


def test_a_later_pass_with_other_figures_rewrites_the_month_the_same_figures_leave_it(tmp_path, folder):
    log(folder, line(AT_16, ID_16))
    update(tmp_path, folder, [trade(D16 + 20 * H, r="1.00")])
    before = R.path(folder, "2026-12").read_bytes()
    assert update(tmp_path, folder, [trade(D16 + 20 * H, r="1.00")], now_ms=JAN1 + DAY)["written"] == 0
    assert R.path(folder, "2026-12").read_bytes() == before
    assert update(tmp_path, folder, [trade(D16 + 20 * H, r="0.90")], now_ms=JAN1 + DAY)["written"] == 1
    assert R.load(folder, "2026-12")["others"]["mean_r"] == "0.90"


def test_a_history_cut_after_the_month_began_never_restates_it_from_a_part(tmp_path, folder):
    log(folder, line(AT_16, ID_16))
    full = [trade(ms(2026, 12, 2), r="-1.00"), trade(D16 + 20 * H, r="1.00")]
    update(tmp_path, folder, full)
    before = R.path(folder, "2026-12").read_bytes()
    update(tmp_path, folder, full[1:], now_ms=JAN1 + DAY, cut=D16)
    assert R.path(folder, "2026-12").read_bytes() == before
    #: NEVER WRITTEN BEFORE THE CUT: its alerts, no trade figure
    R.path(folder, "2026-12").unlink()
    update(tmp_path, folder, full[1:], now_ms=JAN1 + DAY, cut=D16)
    got = R.load(folder, "2026-12")
    assert got["alerts"]["sent"] == 1 and all(got[k] is None for k in ("from_alerts", "others", "month_pace", "before"))


# -- C7: inside the complete history pass ----------------------------------------------------------------------------

def _passed(tmp_path, folder):
    """An account of six trades, an alert sent on BTC an hour before the third, the month ended."""
    hl = Hyperliquid()
    hl.fills[A], hl.orders[A] = _account_fills()
    log(folder, line(T + 5 * H, ID_15, coin="BTC"))
    return hl, M.next_end(T)


def test_the_complete_pass_marks_its_trades_and_writes_the_report_beside_the_month_ends(tmp_path, folder):
    hl, end = _passed(tmp_path, folder)
    got = run(tmp_path, hl, now_ms=end + DAY)
    asked = len(hl.log)
    assert got["last"]["spotting"] == {"marked": 1, "written": 1} and (folder / M.FILE).exists()
    assert traded(folder) == [(ID_15, "BTC", "reclaim", False, T + 6 * H)]
    rep = R.load(folder, M.key(end))
    [ours] = [t for t in got["trades"] if t["opened_ms"] == T + 6 * H]
    assert rep["from_alerts"]["mean_r"] == str(D(ours["r"])) and rep["from_alerts"]["trades"] == 1
    assert rep["others"]["trades"] == 5
    #: NO REQUEST OF ITS OWN: the same pass without an alert asks the same
    other = Hyperliquid()
    other.fills[A], other.orders[A] = _account_fills()
    run(tmp_path / "other", other, now_ms=end + DAY)
    assert len(other.log) == asked


def test_a_pass_not_complete_marks_and_writes_nothing(tmp_path, folder):
    hl, end = _passed(tmp_path, folder)
    hl.down = {"historicalOrders"}
    got = run(tmp_path, hl, now_ms=end + DAY)
    assert got["last"]["status"] == I.PARTIAL and "spotting" not in got["last"]
    assert traded(folder) == [] and R.load(folder, M.key(end)) is None


def test_a_report_that_fails_is_said_and_leaves_the_pass_a_stop_passes_through(tmp_path, folder, monkeypatch):
    hl, end = _passed(tmp_path, folder)

    def fails(*a, **k):
        raise OSError("disk full")
    monkeypatch.setattr(R, "update", fails)
    got = run(tmp_path, hl, now_ms=end + DAY)
    assert got["last"]["spotting"] == {"error": "OSError: disk full"} and got["last"]["month_ends"]["evaluated"] == 1

    class Stop(BaseException):
        """The night's `Incomplete`: a read refused stops the pass."""

    def stops(*a, **k):
        raise Stop
    monkeypatch.setattr(R, "update", stops)
    with pytest.raises(Stop):
        run(tmp_path, hl, now_ms=end + 2 * DAY)
