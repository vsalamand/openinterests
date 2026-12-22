"""THE MONTHLY VALUE MEASURE (epic value measure, S1; `account.month_ends`): every month end of an account computed inside
the history insights' complete pass, from its own trades, with the last-30 selection; the standard error, the SQN, the
band and the band held; the profiles turned losing; the record kept, recomputed, never deleted. One test per row of the
story's Verification table (Vincent's kept data: `test_history_insights_kept`)."""
from __future__ import annotations

import json
import statistics
from datetime import datetime, timezone
from decimal import ROUND_CEILING, Decimal as D

import pytest

from openinterests.account import files as af, insights as I, month_ends as M
from tests.test_history_insights import (A, B2, NET, NOW, T, H, Hyperliquid, entry_order, funding_row, judged,
                                         long_trade, order, run)


def ms(*args) -> int:
    return int(datetime(*args, tzinfo=timezone.utc).timestamp() * 1000)


DEC1, JAN1, FEB1 = ms(2026, 12, 1), ms(2027, 1, 1), ms(2027, 2, 1)
DAY = 24 * H


def trade(closed_ms, net, r=None, *, stop=None, coin="BTC", opened_ms=None):
    """A trade as the pass leaves it: its close, its net after funding, its stop status and its R."""
    status = stop or (I.STOP_KNOWN if r is not None else I.NOT_KNOWN)
    return {"coin": coin, "side": "Long", "opened_ms": opened_ms or closed_ms - H, "closed_ms": closed_ms,
            "net_usd": D(str(net)), "won": D(str(net)) > 0, "stop_status": status,
            "r": None if r is None else D(str(r)), "funding_shared": False, "funding_r_bound": None}


def update(root, trades, *, rows=None, now_ms=FEB1 + H, cut=None, account=A):
    with af.account(account):
        return M.update(root, NET, trades, rows=rows, complete_from_ms=cut, now_ms=now_ms)


def months(root, account=A) -> dict:
    with af.account(account):
        return M.load(root, NET).get("months") or {}


def current(root, month, account=A) -> dict:
    return months(root, account)[month]["current"]


# -- VM-REQ-01, VM-REQ-11, VM-REQ-41: the month boundary, the first month end, each window's bounds ------------------

def test_a_trade_closed_at_23_59_59_is_in_the_month_it_ends_one_at_00_00_in_the_next(tmp_path):
    first, second = trade(DEC1 - 1000, "2", "0.5"), trade(DEC1, "-1", "-0.25")
    update(tmp_path, [first, second], now_ms=JAN1 + H)
    got = months(tmp_path)
    assert list(got) == ["2026-11", "2026-12"]                  # from the first month end after the first close
    assert got["2026-11"]["end_ms"] == DEC1 and got["2026-12"]["end_ms"] == JAN1
    nov, dec = got["2026-11"]["current"], got["2026-12"]["current"]
    assert nov["dollars"] == {"dollars": "2.00", "trades": 1, "from_ms": DEC1 - 1000, "to_ms": DEC1 - 1000,
                              "funding_shared": 0}
    assert (nov["r"]["r"], nov["r"]["trades"], nov["r"]["from_ms"], nov["r"]["to_ms"]) == ("0.50", 1, DEC1 - 1000,
                                                                                          DEC1 - 1000)
    assert (dec["dollars"]["dollars"], dec["dollars"]["trades"], dec["dollars"]["from_ms"], dec["dollars"]["to_ms"]) \
        == ("1.00", 2, DEC1 - 1000, DEC1)
    assert dec["logic"] == M.logic() and dec["logic"]["insights"] == I.VERSION
    with af.account(A):
        assert M.load(tmp_path, NET)["through_ms"] == JAN1


def test_no_month_end_before_the_first_close_and_none_still_to_come(tmp_path):
    update(tmp_path, [trade(DEC1 + DAY, "1", "1")], now_ms=JAN1 - 1)
    assert months(tmp_path) == {}
    update(tmp_path, [trade(DEC1 + DAY, "1", "1")], now_ms=JAN1)
    assert list(months(tmp_path)) == ["2026-12"]


# -- VM-REQ-48, VM-REQ-02 to VM-REQ-04: one selection, the last-30 sums ---------------------------------------------

def test_each_month_end_s_sums_are_last_30_on_the_trades_closed_before_it(tmp_path):
    trades = []
    for i in range(90):
        closed = ms(2026, 9, 1) + i * 2 * DAY
        known = i % 3 != 0
        trades.append(trade(closed, "3" if i % 2 else "-2", ("1.5" if i % 2 else "-1") if known else None))
    update(tmp_path, trades)
    got = months(tmp_path)
    assert list(got) == ["2026-09", "2026-10", "2026-11", "2026-12", "2027-01"]
    for month, entry in got.items():
        before = [t for t in trades if t["closed_ms"] < entry["end_ms"]]
        want = I._kept(I.last_30(before))
        res = entry["current"]
        assert (res["dollars"]["dollars"], res["dollars"]["trades"]) == (want["dollars"], want["trades"]), month
        assert (res["r"]["r"], res["r"]["trades"]) == (want["r"], want["r_trades"]), month
        assert (res["r"]["from_ms"], res["r"]["to_ms"]) == (want["r_from_ms"], want["r_to_ms"]), month
        recent, known = I.window(before, 30)
        assert res["stops"] == I.counts(recent)
    assert got["2026-09"]["current"]["dollars"]["trades"] == 15                  # fewer than 30: all, with their number


# -- VM-REQ-12 to VM-REQ-15: the standard error, the SQN, the band ----------------------------------------------------

def test_thirty_r_trades_give_the_standard_error_the_sqn_and_the_band(tmp_path):
    rs = ["1.20", "-1", "-1", "2.50", "-0.40", "0.80", "-1", "3", "-1", "0.10"] * 3
    trades = [trade(DEC1 + i * H, "1", r) for i, r in enumerate(rs)]
    update(tmp_path, trades)
    res = current(tmp_path, "2026-12")
    xs = [float(r) for r in rs]
    sd = statistics.stdev(xs)
    assert abs(float(res["se"]) - sd * 30 ** 0.5) < 0.01
    assert abs(float(res["sqn"]) - statistics.mean(xs) / sd * 30 ** 0.5) < 0.01
    assert res["r"]["r"] == "9.60" and res["band"] == M.GOOD
    assert [M.band(D(x), 30) for x in ("-0.01", "0", "4.99", "5", "9.99", "10")] == [
        M.BELOW, M.PASSABLE, M.PASSABLE, M.GOOD, M.GOOD, M.EXCELLENT]


def test_under_ten_r_trades_no_standard_error_no_sqn_under_thirty_no_band(tmp_path):
    update(tmp_path, [trade(DEC1 + i * H, "1", "0.5" if i < 9 else None) for i in range(12)])
    res = current(tmp_path, "2026-12")
    assert (res["r"]["trades"], res["se"], res["sqn"], res["band"]) == (9, None, None, None)
    update(tmp_path, [trade(DEC1 + i * H, "1", "0.5" if i % 2 else "-0.5") for i in range(29)])
    res = current(tmp_path, "2026-12")
    assert res["se"] is not None and res["sqn"] is not None and res["band"] is None


# -- VM-REQ-16 to VM-REQ-18, VM-REQ-50, VM-REQ-53: band held and its strict variant ----------------------------------

def _r_trades(rs, start=DEC1):
    return [trade(start + i * H, r, r) for i, r in enumerate(rs)]


def test_band_held_on_the_last_hundred_from_fifty_within_the_band_with_its_strict_variant(tmp_path):
    #: 49 trades at Good's level: no band held
    update(tmp_path, _r_trades(["0.20"] * 49))
    assert current(tmp_path, "2026-12")["held"] == {"trades": 49, "mean_r": None, "mean_se": None, "band": None,
                                                    "strict": None}
    #: 50: held; the strict variant beside
    update(tmp_path, _r_trades(["0.70", "-0.30"] * 25))
    held = current(tmp_path, "2026-12")["held"]
    assert (held["trades"], held["mean_r"], held["band"], held["strict"]) == (50, "0.2000", M.GOOD, None)
    #: 120: the last 100 of the same selection; the 20 oldest, losing, left out
    rs = ["-2"] * 20 + ["0.70", "-0.30"] * 50
    trades = _r_trades(rs)
    update(tmp_path, trades)
    held = current(tmp_path, "2026-12")["held"]
    _recent, known = I.window(trades, 100)
    assert held["trades"] == 100 and D(held["mean_r"]) == sum(t["r"] for t in known) / 100
    assert (held["band"], held["strict"]) == (M.GOOD, None)
    #: the strict variant: mean minus its error reaches Good's level
    update(tmp_path, _r_trades(["0.40", "0.20"] * 50))
    held = current(tmp_path, "2026-12")["held"]
    assert (held["band"], held["strict"], current(tmp_path, "2026-12")["band"]) == (M.GOOD, M.GOOD, M.GOOD)


def test_a_mean_at_good_s_level_in_a_passable_month_is_not_held(tmp_path):
    update(tmp_path, _r_trades(["0.25"] * 70 + ["0.10"] * 30))
    res = current(tmp_path, "2026-12")
    assert res["band"] == M.PASSABLE and D(res["held"]["mean_r"]) >= D(5) / 30
    assert res["held"]["band"] is None and res["held"]["strict"] is None


# -- C2: R shown -----------------------------------------------------------------------------------------------------

def test_r_shown_over_half_of_the_dollar_window_with_a_stop_and_ten_r_trades(tmp_path):
    def account(stops, with_r):
        out = []
        for i in range(30):
            if i < stops:
                out.append(dict(trade(DEC1 + i * H, "1", "0.5" if i < with_r else None, stop=I.STOP_KNOWN)))
            else:
                out.append(trade(DEC1 + i * H, "1"))
        return out
    got = []
    for stops, with_r in ((16, 10), (15, 15), (16, 9)):
        update(tmp_path, account(stops, with_r))
        got.append(current(tmp_path, "2026-12")["shows_r"])
    assert got == [True, False, False]


# -- VM-REQ-20 to VM-REQ-22, VM-REQ-51: a profile turned losing ------------------------------------------------------

def _row(market, closed_ms, net):
    values = {d: None for d in ("market", "side", "hold", "hour", "weekend", "size", "added", "daily", "h4", "prior",
                                "funding")}
    values["market"] = market
    return {"key": f"{market}@{closed_ms - H}-{closed_ms}", "values": values, "net": D(str(net)),
            "closed_ms": closed_ms, "r": None}


def _profiles_account():
    """Five markets losing $100 each in December; F, 8 trades won in November, 4 lost in December: −$5 at the month
    end, +$16 one month end before, listed under What costs after the five larger losses; G, 9 trades, turns too."""
    rows, nov = [], ms(2026, 11, 2)
    for k, market in enumerate("ABCDE"):
        rows += [_row(market, DEC1 + DAY + k * H + i * 60_000, "-8.3333") for i in range(12)]
    rows += [_row("F", nov + i * H, "2") for i in range(8)] + [_row("F", DEC1 + 2 * DAY + i * H, "-5.25") for i in range(4)]
    rows += [_row("G", nov + DAY + i * H, "1") for i in range(6)] + [_row("G", DEC1 + 3 * DAY + i * H, "-4")
                                                                       for i in range(3)]
    trades = [trade(r["closed_ms"], r["net"]) for r in rows]
    for t, r in zip(trades, rows):
        t["opened_ms"] = r["closed_ms"] - H
    return trades, rows


def test_a_profile_of_ten_trades_above_zero_one_month_end_before_listed_under_what_costs_is_flagged(tmp_path):
    from openinterests.account import profiles as P
    trades, rows = _profiles_account()
    update(tmp_path, trades, rows=rows, now_ms=JAN1 + H)
    dec = current(tmp_path, "2026-12")
    costs = P.report([r for r in rows if r["closed_ms"] < JAN1])["costs"]
    assert [p["name"] for p in costs].index("F") >= 5                         # beyond the first five rows
    assert dec["flags_status"] == M.COMPLETE
    assert dec["flags"] == [{"key": [["market", "F"]], "name": "F", "n": 12, "won": 8, "mark": costs[5]["mark"],
                             "dollars": "-5.00", "dollars_before": "16.00",
                             "trades": [r["key"] for r in rows if r["values"]["market"] == "F"]}]
    assert current(tmp_path, "2026-11")["flags"] == []                         # no month end before: nothing above zero


# -- AD-25, AD-26: pending, the fingerprint ---------------------------------------------------------------------------

def test_flags_pending_while_the_context_holds_the_profiles_back_then_filled_in_place(tmp_path):
    trades, rows = _profiles_account()
    update(tmp_path, trades, rows=None, now_ms=JAN1 + H)
    assert current(tmp_path, "2026-12")["flags_status"] == M.PENDING and current(tmp_path, "2026-12")["flags"] == []
    update(tmp_path, trades, rows=rows, now_ms=JAN1 + 2 * H)
    got = months(tmp_path)["2026-12"]
    assert got["current"]["flags_status"] == M.COMPLETE and [f["name"] for f in got["current"]["flags"]] == ["F"]
    assert got["superseded"] == [] and got["current"]["computed_at_ms"] == JAN1 + H
    #: held back again, nothing changed: the flags kept, nothing superseded
    update(tmp_path, trades, rows=None, now_ms=JAN1 + 3 * H)
    got = months(tmp_path)["2026-12"]
    assert got["current"]["flags_status"] == M.COMPLETE and got["superseded"] == []


def test_flags_computed_once_per_fingerprint_and_again_when_the_profiles_code_changes(tmp_path, monkeypatch):
    trades, rows = _profiles_account()
    assert update(tmp_path, trades, rows=rows, now_ms=JAN1 + H)["flags_computed"] == 2
    assert update(tmp_path, trades, rows=rows, now_ms=JAN1 + 2 * H)["flags_computed"] == 0
    renamed = dict(M.logic(), profiles="0" * 12)
    monkeypatch.setattr(M, "logic", lambda: renamed)
    got = update(tmp_path, trades, rows=rows, now_ms=JAN1 + 3 * H)
    assert got["flags_computed"] == 2 and got["superseded"] == 2
    assert {s["cause"] for m in months(tmp_path).values() for s in m["superseded"]} == {M.LOGIC}


# -- VM-REQ-06 to VM-REQ-08 (AD-24, AD-22): recomputed, the former kept with its cause, never deleted -----------------

def test_a_new_logic_supersedes_every_month_end_then_a_changed_net_the_month_ends_it_reaches(tmp_path, monkeypatch):
    trades = [trade(ms(2026, 10, 8) + i * 3 * DAY, "1", "0.5") for i in range(30)]
    monkeypatch.setattr(I, "VERSION", 2)
    update(tmp_path, trades, now_ms=FEB1 + H)
    v2 = {m: e["current"] for m, e in months(tmp_path).items()}
    assert all(r["logic"]["insights"] == 2 for r in v2.values()) and len(v2) == 4
    monkeypatch.setattr(I, "VERSION", 3)
    assert update(tmp_path, trades, now_ms=FEB1 + 2 * H)["superseded"] == 4
    got = months(tmp_path)
    for m, e in got.items():
        assert e["superseded"] == [dict(v2[m], superseded_at_ms=FEB1 + 2 * H, cause=M.LOGIC)]
        assert M._figures_of(e["current"]) == M._figures_of(v2[m]) and e["current"]["logic"]["insights"] == 3
    #: a fill reconciled later changes the newest trade's net: the month ends whose window holds it, cause `data`
    trades[-1] = dict(trades[-1], net_usd=D("-4"))
    assert trades[-1]["closed_ms"] >= JAN1
    update(tmp_path, trades, now_ms=FEB1 + 3 * H)
    got = months(tmp_path)
    assert [len(e["superseded"]) for e in got.values()] == [1, 1, 1, 2]
    assert got["2027-01"]["superseded"][-1]["cause"] == M.DATA and got["2027-01"]["current"]["dollars"]["dollars"] \
        == "25.00"
    assert got["2027-01"]["superseded"][-1]["superseded_at_ms"] == FEB1 + 3 * H


def test_the_same_pass_twice_changes_nothing(tmp_path):
    trades = [trade(ms(2026, 11, 5) + i * DAY, "1", "0.5") for i in range(40)]
    update(tmp_path, trades)
    with af.account(A):
        first = M.path(tmp_path, NET).read_bytes()
    update(tmp_path, trades, now_ms=FEB1 + 2 * H)
    with af.account(A):
        assert json.loads(M.path(tmp_path, NET).read_bytes()) == json.loads(first)


# -- VM-REQ-09, VM-REQ-49: the history cut ---------------------------------------------------------------------------

def test_the_history_cut_a_short_window_keeps_its_last_result_or_has_none(tmp_path, monkeypatch):
    """VM-REQ-09, VM-REQ-49 (correctness review of 13d7f1da: the month end walked, its window short of 30): December's
    10 trades, then January's 40. Whole, December's month end is recorded; cut at 10,000 fills under another logic,
    its window of 10 is not computable — its last result kept, not superseded —, January's of 30 recomputed. A root
    whose December was never recorded has none."""
    dec = [trade(DEC1 + DAY + i * H, "2", "1") for i in range(10)]
    jan = [trade(JAN1 + DAY + i * H, "-1", "-0.5") for i in range(40)]
    update(tmp_path, dec, now_ms=JAN1 + H)
    kept = current(tmp_path, "2026-12")
    monkeypatch.setattr(I, "VERSION", I.VERSION + 1)
    said = update(tmp_path, dec + jan, now_ms=FEB1 + H, cut=DEC1)
    got = months(tmp_path)
    assert said["not_computable"] == 1 and said["evaluated"] == 1
    assert got["2026-12"]["current"] == kept and got["2026-12"]["superseded"] == []
    assert got["2027-01"]["current"]["dollars"]["trades"] == 30 and got["2027-01"]["current"]["held"] is None
    fresh = tmp_path / "never"
    update(fresh, dec + jan, now_ms=FEB1 + H, cut=DEC1)
    got = months(fresh)
    assert "current" not in got["2026-12"] and got["2026-12"]["superseded"] == []
    assert got["2027-01"]["current"]["r"]["trades"] == 30


def test_the_logic_is_the_code_s_in_memory_never_read_again_at_a_pass(tmp_path, monkeypatch):
    """Correctness review of 13d7f1da: Mainnet's `current` link switches to the new release before the old process
    restarts; the digests are read at import, so a pass of the old code never stamps the new files'."""
    before = M.logic()

    def unread(_path):
        raise AssertionError("a source file read at a pass")
    monkeypatch.setattr(M, "_digest", unread)
    update(tmp_path, [trade(DEC1 + i * H, "1", "0.5") for i in range(12)], now_ms=JAN1 + H)
    assert M.logic() == before == current(tmp_path, "2026-12")["logic"]


def test_a_record_that_cannot_be_read_is_never_taken_for_an_empty_one_nor_overwritten(tmp_path):
    """AD-22, adversarial review of 13d7f1da: a record unreadable (truncated, not a record) raises, the file untouched —
    a pass that took it for empty would write over every former result and every month end no longer computable."""
    trades = [trade(ms(2026, 11, 5) + i * DAY, "1", "0.5") for i in range(10)]
    with af.account(A):
        p = M.path(tmp_path, NET)
    p.parent.mkdir(parents=True)
    for text in ('{"months": {"2026-10": {"current": {}', '[1, 2]', '{"months": [1]}'):
        p.write_text(text)
        with pytest.raises(M.Unreadable):
            update(tmp_path, trades)
        assert p.read_text() == text


def test_month_ends_not_recorded_by_a_pass_are_said_and_due_again_a_minute_on(tmp_path):
    hl = Hyperliquid()
    hl.fills[A], hl.orders[A] = _account_fills()
    first_end = M.next_end(T)
    with af.account(A):
        p = M.path(tmp_path, NET)
    p.parent.mkdir(parents=True)
    p.write_text("{truncated")
    got = run(tmp_path, hl, now_ms=first_end + DAY)
    assert got["last"]["status"] == I.COMPLETE and "Unreadable" in got["last"]["month_ends"]["error"]
    assert p.read_text() == "{truncated" and got["latest"]["last_30"]["trades"] == 6
    with af.account(A):
        assert not I.due(tmp_path, NET, first_end + DAY + 30_000)
        assert I.due(tmp_path, NET, first_end + DAY + 60_000)


# -- VM-REQ-10, VM-REQ-47, VM-REQ-45, VM-REQ-46: inside the pass ------------------------------------------------------

def _account_fills(n=6, start=T):
    fills, orders = [], order(1, start - H, otype="Limit", side="B", status="filled", at=start - H)
    for i in range(n):
        t, oid = start + i * 3 * H, 100 + 10 * i
        fills += long_trade(t, oid=oid, exit="110" if i % 2 else "95")
        orders += entry_order(oid, t) + order(oid + 5, t + 1, px="90", status="canceled", at=t + H)
    return fills, orders


def _file(root, account=A):
    with af.account(account):
        p = M.path(root, NET)
        return p.read_bytes() if p.exists() else None


def test_a_complete_pass_records_its_month_ends_a_pass_that_fails_a_read_changes_nothing(tmp_path):
    hl = Hyperliquid()
    hl.fills[A], hl.orders[A] = _account_fills()
    first_end = M.next_end(T)
    got = run(tmp_path, hl, now_ms=first_end + DAY)
    assert got["last"]["status"] == I.COMPLETE and got["last"]["month_ends"]["evaluated"] == 1
    assert set(got["last"]["month_ends"]["ms"]) == {"sums", "flags", "total"}
    before = _file(tmp_path)
    assert before is not None
    later = M.next_end(first_end) + DAY
    hl.down = {"userFunding"}
    hl.fills[A] = hl.fills[A] + long_trade(first_end + 2 * DAY, oid=900)
    failed = run(tmp_path, hl, now_ms=later)
    assert failed["last"]["status"] == I.NOT_READ and _file(tmp_path) == before
    #: the order history unread for a newer fill: the record of trades kept as it is, « not read » (adversarial review
    #: of #1825: never every R « not read » over the last pass's)
    hl.down = {"historicalOrders"}
    hl.fills[A] = hl.fills[A] + long_trade(later + 30_000, oid=910, hold=30_000)
    partial = run(tmp_path, hl, now_ms=later + 2 * 60_000)
    assert partial["last"]["status"] == I.NOT_READ and _file(tmp_path) == before
    assert partial["trades"] == got["trades"]


def test_a_month_end_passed_with_no_new_fill_makes_a_pass_due(tmp_path):
    hl = Hyperliquid()
    hl.fills[A], hl.orders[A] = _account_fills()
    first_end = M.next_end(T)
    run(tmp_path, hl, now_ms=first_end + DAY)
    with af.account(A):
        assert not I.due(tmp_path, NET, first_end + DAY + 2 * 60_000)
        assert M.load(tmp_path, NET)["through_ms"] == first_end
        assert I.due(tmp_path, NET, M.next_end(first_end) + 2 * 60_000)


def test_a_record_of_another_logic_makes_a_pass_due_the_pass_that_rewrites_it_settles_it(tmp_path):
    """Story 2.3 (C4, framing 100-monthly-report): a release that changes the logic recomputes the month ends at the
    next view, the record's top-level `logic` compared (every pass rewrites it), never each month's: a month end no
    longer computable keeps its old logic and would make a pass due at every minute."""
    hl = Hyperliquid()
    hl.fills[A], hl.orders[A] = _account_fills()
    first_end = M.next_end(T)
    run(tmp_path, hl, now_ms=first_end + DAY)
    later = first_end + DAY + 2 * 60_000
    with af.account(A):
        p = M.path(tmp_path, NET)
        assert not I.due(tmp_path, NET, later)
        rec = json.loads(p.read_text())
        rec["logic"] = dict(rec["logic"], month_ends="0" * 12)          # the record of the former release
        p.write_text(json.dumps(rec))
        assert I.due(tmp_path, NET, later)
        assert not I.due(tmp_path, NET, first_end + DAY + 30_000)      # a minute after the last pass at least
    run(tmp_path, hl, now_ms=later)
    with af.account(A):
        assert M.load(tmp_path, NET)["logic"] == M.logic()
        rec = json.loads(p.read_text())
        month = next(iter(rec["months"]))
        rec["months"][month]["current"]["logic"] = dict(M.logic(), month_ends="0" * 12)
        p.write_text(json.dumps(rec))                                   # an old month end, no longer recomputed
        assert not I.due(tmp_path, NET, later + 2 * 60_000)


def test_two_accounts_in_one_root_each_record_holds_only_its_own_trades(tmp_path):
    hl = Hyperliquid()
    hl.fills[A], hl.orders[A] = _account_fills(4)
    hl.fills[B2], hl.orders[B2] = _account_fills(9, start=T + DAY)
    end = M.next_end(T + 30 * H)
    run(tmp_path, hl, account=A, now_ms=end + DAY)
    run(tmp_path, hl, account=B2, now_ms=end + DAY)
    for account, n in ((A, 4), (B2, 9)):
        with af.account(account):
            path = M.path(tmp_path, NET)
            rec = M.load(tmp_path, NET)
        assert path.parent.name == account.lower()
        res = rec["months"][M.key(end)]["current"]
        with af.account(account):
            trades = I.record(tmp_path, NET)["trades"]
        assert res["dollars"]["trades"] == n == len(trades)
        assert res["dollars"]["dollars"] == str(sum(D(t["net"]) for t in trades))
        assert all(k in {t["k"] for t in trades} for f in res["flags"] for k in f["trades"])


def test_the_month_ends_make_no_request(tmp_path, monkeypatch):
    hl = Hyperliquid()
    hl.fills[A], hl.orders[A] = _account_fills()
    seen = {}
    real = M.update

    def counted(*a, **k):
        n = len(hl.log)
        got = real(*a, **k)
        seen["asked"] = len(hl.log) - n
        return got
    monkeypatch.setattr(M, "update", counted)
    run(tmp_path, hl, now_ms=M.next_end(T) + DAY)
    assert seen == {"asked": 0}


# -- AD-29: the R bound of a shared day row -------------------------------------------------------------------------

def test_a_shared_day_row_gives_its_trades_its_absolute_amount_and_their_r_bound():
    day = T - T % DAY
    fills = long_trade(day + 3 * H + 1, oid=1, sz="1") + long_trade(day + 10 * H + 1, oid=3, sz="3")
    orders = order(9, day - H, otype="Limit", side="B", status="filled", at=day - H)
    for oid, t in ((1, day + 3 * H + 1), (3, day + 10 * H + 1)):
        orders += entry_order(oid, t) + order(oid + 5, t + 1, px="90", status="canceled", at=t + H)
    trades = judged(fills, orders=orders, funding=[funding_row("BTC", "-4", day, n=2)])
    for t in trades:
        assert t["funding_shared"] and t["funding_shared_usd"] == D(4)
        assert t["funding_r_bound"] == (D(4) / (t["in_qty"] * D(10))).quantize(D("0.0001"), ROUND_CEILING)
    alone = judged(long_trade(day + 15 * H + 1, oid=1), orders=orders, funding=[funding_row("BTC", "-2.6", day, n=1)])
    assert alone[0]["funding_shared_usd"] == 0 and alone[0]["funding_r_bound"] is None


# -- AD-26: the timings on a large account --------------------------------------------------------------------------

def test_three_thousand_trades_over_twenty_four_month_ends_then_a_pass_with_no_new_trade(tmp_path, capsys):
    import random
    rnd = random.Random(7)
    start = ms(2025, 1, 3)
    trades, rows = [], []
    markets = [f"C{i}" for i in range(12)]
    from openinterests.account import profiles as P
    vocab = {d: v for d, v in P.VOCABULARY.items() if v is not None}
    for i in range(3000):
        closed = start + i * (730 * DAY // 3000)
        net = D(rnd.randint(-500, 520)) / 100
        r = (net / 5).quantize(D("0.01")) if i % 4 else None
        trades.append(trade(closed, net, r))
        row = _row(rnd.choice(markets), closed, net)
        row["values"].update({d: rnd.choice(v) for d, v in vocab.items()})      # every dimension read
        row["r"] = r
        rows.append(row)
    now = ms(2027, 1, 2)
    first = update(tmp_path, trades, rows=rows, now_ms=now)
    again = update(tmp_path, trades, rows=rows, now_ms=now + H)
    assert first["evaluated"] == 24 and first["flags_computed"] == 24 and again["flags_computed"] == 0
    with capsys.disabled():
        print(f"\nmonth ends, 3,000 trades over 24 month ends: first pass {first['ms']}, next pass {again['ms']}")
    assert again["ms"]["total"] < 5_000
