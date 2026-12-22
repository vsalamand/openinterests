"""THE WATCHLIST'S MONTH (epic agent-watchlist, story 8.2; AW-REQ-56 to AW-REQ-61, OKR-1): each share and sum with its
sample, the unknown left out and counted, the file the night writes and the lines the day's digest prints."""
from __future__ import annotations

import datetime as dt
import json

from openinterests.account import files as af
from openinterests.app import watchlist as wl, watchlist_report as wr
from openinterests.coach import week
from tests.test_watchlist_pass import DAY, H, NIGHT, OP, OTHER, STARS, V0, _folder, _judged, _ms, _night, _trades, scene  # noqa: F401

DEC, JAN = _ms(2026, 12, 1), _ms(2027, 1, 1)
KEPT = {"coins": ["BTC", "xyz:GOLD"], "v": V0}


def _t(coin, net, *opened, r=None, held=H):
    return _trades(coin, net, r=r, opened=_ms(*opened), closed=_ms(*opened) + held)[0]


def _line(change, coin, t_ms, by="agent", criterion="results", coins=(), **more):
    return {"id": f"{t_ms}-{coin}", "t_ms": t_ms, "v": t_ms, "change": change, "by": by, "coin": coin,
            "coins": list(coins), **({"criterion": criterion} if by == "agent" else {}), **more}


def test_the_share_opened_on_the_list_leaves_the_unknown_out_and_counts_it():
    """AW-REQ-57, AW-REQ-58: the list known since 2026-12-15 10:38 UTC."""
    trades = [_t("BTC", "1.00", 2026, 12, 16), _t("xyz:GOLD", "1.00", 2026, 12, 16), _t("ENA", "1.00", 2026, 12, 18),
              _t("BTC", "1.00", 2026, 12, 14)]
    x = wr.figures(trades, [], KEPT, DEC, JAN, None)
    assert x["on_list"] == {"share": {"n": 2, "of": 3, "pct": "67"}, "unknown": 1}
    assert x["before_agent"] == {"n": 2, "of": 3, "pct": "67"}
    #: THE AGENT'S FIRST PASS ON DEC 17: ENA's trade is after it
    first = {"id": "pass-1", "t_ms": _ms(2026, 12, 17), "v": V0, "change": "pass", "by": "agent", "coins": KEPT["coins"]}
    kept = {"id": "0", "t_ms": _ms(2026, 12, 17), "v": V0, "change": "kept", "by": "user", "since_ms": V0,
            "coins": KEPT["coins"]}
    x = wr.figures(trades, [kept, first], KEPT, DEC, JAN, None)
    assert x["before_agent"] == {"n": 2, "of": 2, "pct": "100"} and x["on_list"]["share"]["of"] == 3
    #: NOTHING TO SHARE: none, never 0 %
    assert wr.figures([], [], KEPT, DEC, JAN, None)["on_list"] == {"share": None, "unknown": 0}


def test_a_trade_opened_on_a_losing_record_is_one_past_its_sample():
    """AW-REQ-59: five closed at −$10.00, then a sixth; four at −$17.09, then a fifth."""
    five = [_t("AAVE", "-2.00", 2026, 12, d) for d in range(1, 6)]
    four = [_t("xyz:MSTR", "-4.27", 2026, 11, d) for d in range(1, 5)]
    got = wr.on_a_losing_record([_t("AAVE", "9.00", 2026, 12, 9), _t("xyz:MSTR", "9.00", 2026, 12, 9)], five + four)
    assert got == {"n": 1, "of": 2, "pct": "50"}


def test_the_changes_by_criterion_and_the_share_undone():
    """AW-REQ-56."""
    t = _ms(2026, 12, 23)
    entries = [*(_line("add", c, t) for c in ("ENA", "PUMP", "AAVE", "xyz:SOXL")),
               _line("remove", "AAVE", t + DAY, criterion="liquidity"),
               _line("remove", "xyz:SOXL", t + 2 * DAY, by="user", undoes=f"{t}-xyz:SOXL")]
    x = wr.figures([], entries, {"coins": [], "v": t + 2 * DAY}, DEC, JAN, None)
    assert (x["added"], x["removed"], x["undone"]) == ({"results": 4}, {"liquidity": 1}, {"n": 1, "of": 5, "pct": "20"})


def test_dollars_and_r_by_origin_each_with_its_sample():
    """AW-REQ-60 (OKR-1); a market kept by a star is starred from then."""
    t = _ms(2026, 12, 16)
    entries = [_line("add", "ENA", t, coins=["BTC", "ENA"]),
               _line("add", "ENA", t + 5 * DAY, by="user", coins=["BTC", "ENA"])]
    trades = [_t("ENA", "10.00", 2026, 12, 17, r="1.00"), _t("BTC", "4.00", 2026, 12, 17, r="0.50"),
              _t("ENA", "-1.50", 2026, 12, 22), _t("SOL", "99.00", 2026, 12, 22)]
    assert wr.by_origin(trades, entries, {"coins": ["BTC", "ENA"], "v": t + 5 * DAY}) == {
        "results": {"net_usd": "10.00", "trades": 1, "r": "1.00", "r_trades": 1},
        "starred": {"net_usd": "2.50", "trades": 2}}


def test_alerts_a_day_beside_the_list_s_mean_size_and_no_figure_without_spotting_s_report(tmp_path):
    """AW-REQ-61: 240 alerts in a 30-day month, a list of 10."""
    nov, kept = _ms(2026, 11, 1), {"coins": [f"C{i}" for i in range(10)], "v": 5}
    folder = tmp_path / "account"
    assert wr._alerts(folder, "2026-11") is None
    x = wr.figures([], [], kept, nov, DEC, None)
    assert x["alerts_a_day"] is None and not any("alerts" in w for w in wr.words(OP, nov, x))
    (folder / "spotting").mkdir(parents=True)
    (folder / "spotting" / "report-2026-11.json").write_text(json.dumps({"alerts": {"sent": 240}}))
    x = wr.figures([], [], kept, nov, DEC, wr._alerts(folder, "2026-11"))
    assert (x["alerts_a_day"], x["mean_size"]) == ("8.0", "10.0")
    assert wr.words(OP, nov, x)[-1] == "    Markets on the list: 10.0 on average, 8.0 alerts a day"
    #: ITS SIZE WEIGHED BY TIME, ITS UNKNOWN PART LEFT OUT: 10 markets for ten days, 20 for the last ten
    entries = [{"id": "a", "t_ms": nov + 10 * DAY, "v": 5, "change": "kept", "since_ms": nov + 10 * DAY, "coins": kept["coins"]},
               {"id": "b", "t_ms": nov + 20 * DAY, "v": 9, "change": "add", "coins": kept["coins"] * 2}]
    assert wr.mean_size(entries, dict(kept, v=9), nov, DEC) == "15.0"


def test_the_alerts_a_day_come_from_the_report_spotting_itself_writes(tmp_path):
    """AW-REQ-61 against its real writer (`spotting.report.update`, story 7.5): 240 alerts sent in November, one of them
    logged twice, one more dropped, and one sent in December."""
    from openinterests.spotting import report, store
    nov, folder = _ms(2026, 11, 1), tmp_path / "account"
    kept = {"coins": [f"C{i}" for i in range(10)], "v": 5}

    def said(t_ms, i, fate="sent"):
        store.log(folder, {"t_ms": t_ms, "event_id": f"{i:016x}", "fate": fate, "reason": None, "coin": "SOL",
                           "kind": "reclaim", "agrees": False, "msg_id": 1})
    for i in range(240):
        said(nov + i * 3 * H, i)
    said(nov + 239 * 3 * H + 1, 239)
    said(nov + H, 900, "dropped")
    said(DEC + H, 901)
    assert report.update(tmp_path, folder, [], complete_from_ms=None, now_ms=DEC + 2 * H)["written"] == 1
    assert wr._alerts(folder, "2026-11") == 240
    assert wr.figures([], [], kept, nov, DEC, wr._alerts(folder, "2026-11"))["alerts_a_day"] == "8.0"
    #: DECEMBER NOT ENDED: spotting has no report of it, so no figure
    assert wr._alerts(folder, "2026-12") is None


def test_the_night_writes_the_month_ended_from_a_complete_record_only(scene):  # noqa: F811
    """AW-REQ-56 to AW-REQ-61: December's file on January 1, for each account with a list then known; none for November;
    a record not complete, the file left as it was."""
    out = _folder(scene) / "watchlist"
    assert "watchlist_month" not in _night(scene)["accounts"][OP] and not list(out.glob("report-*"))
    new_year = _ms(2027, 1, 1, 0, 20)
    _judged(scene, new_year)
    _folder(scene, OTHER)
    (_folder(scene, OTHER) / "profile.json").write_text("{}")
    trades = [_t("BTC", "4.00", 2026, 12, 16), _t("ENA", "-1.00", 2026, 12, 18)]
    _night(scene, new_year, trades=trades, status="partial")
    assert not list(out.glob("report-*"))
    assert _night(scene, new_year, trades=trades)["accounts"][OP]["watchlist_month"] == "2026-12"
    doc = json.loads((out / "report-2026-12.json").read_text())
    assert doc["name"] == f"watchlist-{OP}-2026-12" and doc["on_list"]["share"] == {"n": 1, "of": 2, "pct": "50"}
    assert doc["lines"] == [
        "  0x2e2e watchlist, December: agent's adds 0, removals 0, undone none",
        "    Trades opened on the list: 1 of 2 (50 %); before the agent: 1 of 2 (50 %)",
        "    Trades opened on a market already losing over 5 trades or more: 0 of 2 (0 %)",
        "    Starred markets: +$4.00, 1 trade",
        "    Markets on the list: 6.0 on average"]
    assert not (_folder(scene, OTHER) / "watchlist").exists()
    with af.account(OP):
        assert wl.load(scene) == {"coins": STARS, "v": V0} and wl.entries(scene) == []


def test_the_day_s_digest_prints_each_of_his_accounts_lines_once_under_the_month_ends(tmp_path):
    from tests.test_daily_digest import D, KIT
    mine = D.OPERATOR_ACCOUNTS[0]
    name = f"watchlist-{mine}-2026-12"
    asked = []

    def machine(cmd, **kw):
        asked.append(" ".join(cmd))
        doc = json.dumps({"name": name, "lines": ["  0x2e50 watchlist, December: x"]})
        return type("Got", (), {"stdout": doc, "stderr": "", "returncode": 0})()
    day = dt.date(2027, 1, 1)
    got = D.review_lines(day, run=machine, cache=tmp_path / "r.json", config=KIT)
    assert got == ("", "  0x2e50 watchlist, December: x")
    assert all(f"/accounts/{a}/watchlist/report-2026-12.json" in asked[0] for a in D.OPERATOR_ACCOUNTS)
    assert D.review_lines(day, run=machine, cache=tmp_path / "r.json", config=KIT) == ("", "")
    assert week.month_before(NIGHT)[0] == "2026-11"
